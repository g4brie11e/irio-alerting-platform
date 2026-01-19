#!/usr/bin/env python3
"""
Alerter subscriber (ASYNC): consumes alert jobs, manages cooldown logic with database advisory locks, and sends alerts.

Logic per README:
1. Acquire a database advisory lock to ensure only one alerter processes per user at a time.
2. Query user config and check:
   - incident is strictly more severe than last alert, OR
   - incident round > last_alert_round + cooldown
3. If conditions met:
   a. Generate alert
   b. Update Users entry
   c. Release lock
   d. Send alert to user's endpoint (HTTP POST)
   e. Log to EventLog
4. Otherwise, just release lock.

Usage:
  python3 alerter_async.py --subscription alerter-sub

Configuration is loaded from backend/.env:
  - PUBSUB_EMULATOR_HOST
  - PUBSUB_PROJECT_ID
  - DB_* for Postgres connection
"""

import argparse
import asyncio
import hashlib
import json
import structlog
import os
import sys
from datetime import datetime, timezone
from typing import Optional, Tuple

import aiohttp
import asyncpg
from google.cloud import pubsub_v1
from concurrent.futures import TimeoutError

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.db_handlers_async import get_db_connection  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402
from share.logging import configure_logging  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()
logger = configure_logging("alerter")

ALERTER_TOPIC = 'alerter-topic'
MAX_CONCURRENT_ALERTS = 100  # Max concurrent aiohttp connections for alert delivery


def get_stable_lock_id(user_id: str) -> int:
    """
    Generate a stable lock ID from user_id using MD5 hash.
    
    Uses MD5 to ensure the same user_id always produces the same lock ID
    across different alerter instances and Python versions.
    
    Args:
        user_id: User ID string
    
    Returns:
        Integer lock ID (64-bit)
    """
    hash_bytes = hashlib.md5(user_id.encode()).digest()
    # Convert first 8 bytes to 64-bit integer
    lock_id = int.from_bytes(hash_bytes[:8], byteorder='big')
    # Ensure it's positive
    return abs(lock_id) % (2**63)


async def send_alert_http_async(session: aiohttp.ClientSession, alert_endpoint: str, 
                                incident_name: str, severity: int) -> bool:
    """
    Send alert to user's endpoint via async HTTP POST.
    
    Args:
        session: aiohttp ClientSession
        alert_endpoint: URL to POST alert to
        incident_name: Name of incident
        severity: Severity level
    
    Returns:
        True if successful (2xx response), False otherwise
    """
    try:
        payload = {
            'incident_name': incident_name,
            'severity': severity,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        timeout = aiohttp.ClientTimeout(total=10)
        async with session.post(alert_endpoint, json=payload, timeout=timeout) as response:
            if 200 <= response.status < 300:
                logger.info("alert_sent", endpoint=alert_endpoint, incident_name=incident_name, severity=severity)
                return True
            else:
                logger.warning("alert_request_failed", endpoint=alert_endpoint, status=response.status)
                return False
            
    except Exception as e:
        logger.error("alert_delivery_error", endpoint=alert_endpoint, error=str(e))
        return False


async def log_alert_to_event_log_async(user_id: str, incident_name: str, incident_round: int, severity: int):
    """
    Log alert to EventLog table for audit trail.
    
    Args:
        user_id: User ID
        incident_name: Incident name
        incident_round: Round number
        severity: Severity level
    """
    conn = await get_db_connection()
    try:
        await conn.execute("""
            INSERT INTO event_log (user_id, incident_name, round_id, severity)
            VALUES ($1, $2, $3, $4)
        """, user_id, incident_name, incident_round, severity)
    except Exception as e:
        logger.error("event_log_error", error=str(e), user_id=str(user_id), incident_name=incident_name)
    finally:
        await conn.close()


async def process_alert_job_async(session: aiohttp.ClientSession, round_id: int, user_id: str, incident_id: int):
    """
    Process a single alert job asynchronously with advisory lock coordination.
    
    Critical section (while holding lock):
    1. Read incident details
    2. Read user state (last alert round, severity, cooldown)
    3. Check if alert should be sent
    4. If yes, update user record
    5. Release lock
    
    Non-critical section (after releasing lock):
    6. Send HTTP request to alert endpoint
    7. Log to EventLog
    
    This ensures minimal lock hold time and prevents deadlocks from network I/O.
    """
    
    # Generate stable lock ID from user_id
    lock_id = get_stable_lock_id(user_id)
    
    # Acquire lock connection
    lock_conn = None
    try:
        lock_conn = await get_db_connection()
        
        # Set lock timeout to prevent infinite waits
        await lock_conn.execute("SET lock_timeout = '30s'")
        
        # Acquire advisory lock (blocks until available or timeout)
        try:
            await lock_conn.execute("SELECT pg_advisory_lock($1)", lock_id)
        except Exception as e:
            # Lock timeout or other error
            logger.warning("lock_acquisition_failed", user_id=str(user_id), incident_id=incident_id, error=str(e))
            return
        
        logger.info("lock_acquired", user_id=str(user_id))
        
        # === CRITICAL SECTION (WHILE HOLDING LOCK) ===
        
        # Step 1: Read incident details
        inc_row = await lock_conn.fetchrow("""
            SELECT name, severity 
            FROM incidents 
            WHERE id = $1 AND user_id = $2
        """, incident_id, user_id)
        
        if not inc_row:
            logger.error("incident_not_found", incident_id=incident_id, user_id=str(user_id))
            return
        
        incident_name = inc_row['name']
        incident_severity = inc_row['severity']
        
        # Step 2: Read user state and alert endpoint
        user_row = await lock_conn.fetchrow("""
            SELECT alert_endpoint, last_alert_severity, last_alert_round, incident_cooldown_s
            FROM users 
            WHERE user_id = $1
        """, user_id)
        
        if not user_row:
            logger.error("user_not_found", user_id=str(user_id))
            return
        
        alert_endpoint = user_row['alert_endpoint']
        last_alert_severity = user_row['last_alert_severity']
        last_alert_round = user_row['last_alert_round']
        cooldown_s = user_row['incident_cooldown_s']
        
        # Step 3: Check alert conditions
        should_send = False
        
        # Condition 1: Incident is strictly more severe than last alert
        if incident_severity > last_alert_severity:
            should_send = True
            logger.info("alert_severity_condition_met", new_severity=incident_severity, last_severity=last_alert_severity, user_id=str(user_id))
        
        # Condition 2: Incident round exceeds last alert round + cooldown
        elif round_id > last_alert_round + cooldown_s:
            should_send = True
            logger.info("alert_cooldown_condition_met", round_id=round_id, last_round=last_alert_round, cooldown=cooldown_s, user_id=str(user_id))
        else:
            logger.info("alert_blocked", round_id=round_id, last_round=last_alert_round, cooldown=cooldown_s, user_id=str(user_id))
        
        # Step 4: If conditions met, update user record WHILE still holding lock
        if should_send:
            await lock_conn.execute("""
                UPDATE users 
                SET last_alert_round = $1, last_alert_severity = $2
                WHERE user_id = $3
            """, round_id, incident_severity, user_id)
            logger.info("user_state_updated", last_alert_round=round_id, last_alert_severity=incident_severity, user_id=str(user_id))
        
        # Step 5: Release lock before making network calls
        try:
            await lock_conn.execute("SELECT pg_advisory_unlock($1)", lock_id)
            logger.info("lock_released", user_id=str(user_id))
        except Exception as e:
            logger.error("lock_release_error", error=str(e), user_id=str(user_id))
        
        # === END CRITICAL SECTION ===
        
        # Step 6: Send HTTP request (outside critical section)
        if should_send:
            await send_alert_http_async(session, alert_endpoint, incident_name, incident_severity)
            
            # Step 7: Log to EventLog
            await log_alert_to_event_log_async(user_id, incident_name, round_id, incident_severity)
            
            logger.info("alert_processed", user_id=str(user_id), incident_name=incident_name, round_id=round_id, severity=incident_severity)
    
    except Exception as e:
        logger.error("alert_processing_error", error=str(e), user_id=str(user_id))
    
    finally:
        # Ensure connection is closed
        if lock_conn:
            try:
                await lock_conn.close()
            except:
                pass


def run_alerter(subscription_name: str):
    """
    Run the alerter with async message processing.
    """
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    alerter_topic_path = ensure_topic(publisher, PROJECT_ID, ALERTER_TOPIC)

    # Subscription to alerter-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, alerter_topic_path, subscription_name)

    logger.info("alerter_initialized", subscription=subscription_path, project_id=PROJECT_ID, emulator_host=EMULATOR_HOST)

    # Create event loop for async operations
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Initialize async resources
    async def init_resources():
        connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_ALERTS)
        session = aiohttp.ClientSession(connector=connector)
        return session
    
    session = loop.run_until_complete(init_resources())

    def callback(message: pubsub_v1.subscriber.message.Message):
        """
        Callback that schedules async work (fire-and-forget).
        Acknowledges immediately without waiting for completion.
        """
        try:
            data = json.loads(message.data.decode('utf-8'))
            round_id = data['round_id']
            user_id = data['user_id']
            incident_id = data['incident_id']
            
            # Schedule async processing (don't wait)
            asyncio.run_coroutine_threadsafe(
                process_alert_job_async(session, round_id, user_id, incident_id),
                loop
            )
            
            # Acknowledge immediately
            message.ack()
            
        except Exception as e:
            logger.error("alert_scheduling_error", error=str(e))
            message.nack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    logger.info("alerter_started")

    try:
        # Run event loop in separate thread (non-daemon so it survives main thread)
        import threading
        loop_thread = threading.Thread(target=loop.run_forever, daemon=False)
        loop_thread.start()
        
        # Wait for subscriber
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        logger.info("alerter_stopping")
    except Exception as e:
        streaming_pull_future.cancel()
        logger.error("alerter_error", error=str(e))
        sys.exit(1)
    finally:
        # Cleanup: stop the loop gracefully
        loop.call_soon_threadsafe(loop.stop)
        loop_thread.join(timeout=5)
        loop.run_until_complete(session.close())
        loop.close()
        loop.close()


def main():
    parser = argparse.ArgumentParser(description='Alerter subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='alerter-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_alerter(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
