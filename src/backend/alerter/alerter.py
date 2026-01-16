#!/usr/bin/env python3
"""
Alerter subscriber: consumes alert jobs, manages cooldown logic with database advisory locks, and sends alerts.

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
  python3 alerter.py --subscription alerter-sub

Configuration is loaded from backend/.env:
  - PUBSUB_EMULATOR_HOST
  - PUBSUB_PROJECT_ID
  - DB_* for Postgres connection
"""

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any

import requests
from google.cloud import pubsub_v1

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.db_handlers import get_db  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()

ALERTER_TOPIC = 'alerter-topic'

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


def send_alert_http(alert_endpoint: str, incident_name: str, severity: int) -> bool:
    """
    Send alert to user's endpoint via HTTP POST.
    
    Args:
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
        
        response = requests.post(alert_endpoint, json=payload, timeout=10)
        
        if 200 <= response.status_code < 300:
            print(f"✓ Alert sent to {alert_endpoint}: {incident_name} (severity {severity})")
            return True
        else:
            print(f"✗ Alert endpoint returned {response.status_code}: {alert_endpoint}")
            return False
            
    except requests.RequestException as e:
        print(f"✗ Failed to send alert to {alert_endpoint}: {e}")
        return False


def log_alert_to_event_log(user_id: str, incident_id: int, incident_round: int, severity: int):
    """
    Log alert to EventLog table for audit trail.
    
    Args:
        user_id: User ID
        incident_id: Incident ID
        incident_round: Round number
        severity: Severity level
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO event_log (user_id, incident_id, round_id, severity, timestamp)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, incident_id, incident_round, severity, datetime.now(timezone.utc)))
        conn.commit()
    except Exception as e:
        print(f"Error logging alert to EventLog: {e}")
    finally:
        cursor.close()
        conn.close()


def process_alert_job(round_id: int, user_id: str, incident_id: int):
    """
    Process a single alert job with advisory lock coordination.
    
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
        lock_conn = get_db()
        lock_cursor = lock_conn.cursor()
        
        # Set lock timeout to prevent infinite waits
        lock_cursor.execute("SET lock_timeout = '30s'")
        
        # Acquire advisory lock (blocks until available or timeout)
        try:
            lock_cursor.execute("SELECT pg_advisory_lock(%s)", (lock_id,))
            lock_conn.commit()
        except Exception as e:
            # Lock timeout or other error
            print(f"✗ Could not acquire lock for user {user_id} (incident {incident_id}): {e}")
            return
        
        print(f"🔒 Lock acquired for user {user_id}")
        
        # === CRITICAL SECTION (WHILE HOLDING LOCK) ===
        
        # Step 1: Read incident details
        lock_cursor.execute("""
            SELECT name, severity 
            FROM incidents 
            WHERE incident_id = %s AND user_id = %s
        """, (incident_id, user_id))
        
        inc_row = lock_cursor.fetchone()
        if not inc_row:
            print(f"✗ Incident {incident_id} for user {user_id} not found")
            return
        
        incident_name, incident_severity = inc_row
        
        # Step 2: Read user state and alert endpoint
        lock_cursor.execute("""
            SELECT alert_endpoint, last_alert_severity, last_alert_round, incident_cooldown_s
            FROM users 
            WHERE user_id = %s
        """, (user_id,))
        
        user_row = lock_cursor.fetchone()
        if not user_row:
            print(f"✗ User {user_id} not found")
            return
        
        alert_endpoint, last_alert_severity, last_alert_round, cooldown_s = user_row
        
        # Step 3: Check alert conditions
        should_send = False
        
        # Condition 1: Incident is strictly more severe than last alert
        if incident_severity > last_alert_severity:
            should_send = True
            print(f"  → Alert meets severity condition (new: {incident_severity} > last: {last_alert_severity})")
        
        # Condition 2: Incident round exceeds last alert round + cooldown
        elif round_id > last_alert_round + cooldown_s:
            should_send = True
            print(f"  → Alert meets cooldown condition ({round_id} > {last_alert_round} + {cooldown_s})")
        else:
            print(f"  → Alert blocked by cooldown/severity (round {round_id}, last was {last_alert_round} + cooldown {cooldown_s})")
        
        # Step 4: If conditions met, update user record WHILE still holding lock
        if should_send:
            lock_cursor.execute("""
                UPDATE users 
                SET last_alert_round = %s, last_alert_severity = %s
                WHERE user_id = %s
            """, (round_id, incident_severity, user_id))
            lock_conn.commit()
            print(f"  → Updated user last_alert_round={round_id}, last_alert_severity={incident_severity}")
        
        # Step 5: Release lock before making network calls
        try:
            lock_cursor.execute("SELECT pg_advisory_unlock(%s)", (lock_id,))
            lock_conn.commit()
            print(f"🔓 Lock released for user {user_id}")
        except Exception as e:
            print(f"✗ Error releasing lock: {e}")
        
        # === END CRITICAL SECTION ===
        
        # Step 6: Send HTTP request (outside critical section)
        if should_send:
            send_alert_http(alert_endpoint, incident_name, incident_severity)
            
            # Step 7: Log to EventLog
            log_alert_to_event_log(user_id, incident_id, round_id, incident_severity)
            
            print(f"✓ Alert processed: user={user_id}, incident={incident_name}, round={round_id}, severity={incident_severity}")
    
    except Exception as e:
        print(f"✗ Unexpected error processing alert: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Ensure connection is closed
        if lock_conn:
            try:
                lock_conn.close()
            except:
                pass


def run_alerter(subscription_name: str):
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    alerter_topic_path = ensure_topic(publisher, PROJECT_ID, ALERTER_TOPIC)

    # Subscription to alerter-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, alerter_topic_path, subscription_name)

    print(f"Alerter listening on: {subscription_path}")
    print(f"Project={PROJECT_ID}, Emulator={EMULATOR_HOST}\n")

    def callback(message: pubsub_v1.subscriber.message.Message):
        try:
            data = json.loads(message.data.decode('utf-8'))
            round_id = data['round_id']
            user_id = data['user_id']
            incident_id = data['incident_id']
            
            print(f"Processing alert: round={round_id}, user={user_id}, incident={incident_id}")
            
            # Process with advisory lock
            process_alert_job(round_id, user_id, incident_id)
            
            message.ack()
            
        except Exception as e:
            print(f"Error processing alert message: {e}")
            import traceback
            traceback.print_exc()
            message.nack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    print("Alerter started. Press Ctrl+C to stop.\n")

    try:
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        print("\nStopping alerter...")
    except Exception as e:
        streaming_pull_future.cancel()
        print("Alerter error:", e)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='Alerter subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='alerter-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_alerter(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
