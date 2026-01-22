#!/usr/bin/env python3
"""
Prober subscriber (ASYNC): consumes probe jobs, sends HTTP requests, records timeseries, and publishes alert jobs.

Logic per README:
1. Consume probe jobs from `prober-topic` (round_id, user_id, endpoint_url).
2. Send async HTTP GET to endpoint with timeout.
3. Record latency, response code, or timeout in `timeseries` table.
4. Evaluate incidents for the user.
5. If incidents exist, publish alert jobs to `alerter-topic`.

Usage:
  python3 prober.py --subscription prober-sub

Configuration is loaded from backend/.env:
  - PUBSUB_EMULATOR_HOST
  - PUBSUB_PROJECT_ID
  - DB_* for Postgres connection
"""

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Dict, Any

import aiohttp
import asyncpg
import structlog
from google.cloud import pubsub_v1
from concurrent.futures import TimeoutError

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.db_handlers_async import get_db_pool, evaluate_incidents_async  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402
from share.logging import configure_logging  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()
logger = configure_logging("prober")

PROBER_TOPIC = 'prober-topic'
ALERTER_TOPIC = 'alerter-topic'
MAX_CONCURRENT_PROBES = 1000  # Max concurrent aiohttp connections for HTTP probes


async def get_user_timeout_threshold(pool: asyncpg.Pool, user_id: str) -> float:
    """
    Get user's timeout_threshold_s from database.
    
    Returns timeout in seconds.
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT timeout_threshold_s FROM users WHERE user_id = $1",
            user_id
        )
        if row:
            return float(row['timeout_threshold_s'])
        return 5.0


async def probe_endpoint_async(session: aiohttp.ClientSession, endpoint_url: str, timeout_sec: float) -> Dict[str, Any]:
    """
    Send async HTTP GET request to endpoint and measure response.
    
    Args:
        session: aiohttp ClientSession
        endpoint_url: URL to probe
        timeout_sec: Timeout in seconds
    
    Returns dict with:
        - latency_ms: int
        - response_code: int or None (if timeout/connection error)
        - timeout: bool
    """
    start = time.time()
    
    try:
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        async with session.get(endpoint_url, timeout=timeout) as response:
            elapsed_ms = int((time.time() - start) * 1000)
            return {
                'latency_ms': elapsed_ms,
                'response_code': response.status,
                'timeout': False
            }
    except asyncio.TimeoutError:
        elapsed_ms = int((time.time() - start) * 1000)
        return {
            'latency_ms': elapsed_ms,
            'response_code': None,
            'timeout': True
        }
    except Exception as e:
        # Connection errors, DNS failures, etc.
        elapsed_ms = int((time.time() - start) * 1000)
        logger.error("request_error", endpoint=endpoint_url, error=str(e))
        return {
            'latency_ms': elapsed_ms,
            'response_code': -1,
            'timeout': False
        }


async def record_timeseries(pool: asyncpg.Pool, round_id: int, user_id: str, 
                           endpoint_url: str, probe_result: Dict[str, Any]):
    """
    Insert probe result into timeseries table.
    """
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO timeseries (round_id, user_id, endpoint_url, latency_ms, response_code, timeout)
            VALUES ($1, $2, $3, $4, $5, $6)
        """, 
            round_id,
            user_id,
            endpoint_url,
            probe_result['latency_ms'],
            probe_result['response_code'],
            probe_result['timeout']
        )


def filter_highest_severity_incidents(incidents: list) -> list:
    """
    Filter incidents to only those with the highest severity level.
    """
    if not incidents:
        return []
    
    max_severity = max(inc['severity'] for inc in incidents)
    return [inc for inc in incidents if inc['severity'] == max_severity]


def publish_alert_job(publisher: pubsub_v1.PublisherClient, alerter_topic_path: str, 
                      round_id: int, user_id: str, incident_id: int):
    """
    Publish alert job to alerter-topic.
    
    Payload: {round_id, user_id, incident_id}
    """
    payload = {
        'round_id': round_id,
        'user_id': str(user_id),
        'incident_id': incident_id
    }
    message = json.dumps(payload).encode('utf-8')
    publisher.publish(alerter_topic_path, data=message)
    logger.info("alert_job_published", round_id=round_id, user_id=str(user_id), incident_id=incident_id)


async def process_probe_job(pool: asyncpg.Pool, session: aiohttp.ClientSession, 
                           publisher: pubsub_v1.PublisherClient, alerter_topic_path: str,
                           round_id: int, user_id: str, endpoint_url: str):
    """
    Process a single probe job asynchronously.
    """
    logger.info("probe_started", round_id=round_id, user_id=str(user_id), endpoint=endpoint_url)
    
    # Get user's timeout threshold
    timeout_sec = await get_user_timeout_threshold(pool, user_id)
    
    # Probe the endpoint (async HTTP request)
    probe_result = await probe_endpoint_async(session, endpoint_url, timeout_sec)

    # Record in timeseries
    try:
        await record_timeseries(pool, round_id, user_id, endpoint_url, probe_result)
    except Exception as e:
        logger.error("timeseries_record_failed", error=str(e), round_id=round_id, user_id=str(user_id))
        return

    # Log result
    if probe_result['timeout']:
        logger.info("probe_result", result="timeout", round_id=round_id, user_id=str(user_id), endpoint=endpoint_url)
    elif probe_result['response_code'] == -1:
        logger.info("probe_result", result="error", latency_ms=probe_result['latency_ms'], round_id=round_id, user_id=str(user_id), endpoint=endpoint_url)
    else:
        logger.info("probe_result", result="success", status_code=probe_result['response_code'], latency_ms=probe_result['latency_ms'], round_id=round_id, user_id=str(user_id), endpoint=endpoint_url)
    
    # Evaluate incidents for this user
    try:
        incidents = await evaluate_incidents_async(pool, user_id)
    except Exception as e:
        logger.error("evaluate_incidents_failed", error=str(e), round_id=round_id, user_id=str(user_id))
        return
    
    # Publish alert jobs only for highest-severity incidents
    if incidents:
        try:
            highest_severity_incidents = filter_highest_severity_incidents(incidents)
            logger.info("incidents_detected", total=len(incidents), highest_severity=len(highest_severity_incidents), round_id=round_id, user_id=str(user_id), endpoint=endpoint_url)
            for inc in highest_severity_incidents:
                publish_alert_job(publisher, alerter_topic_path, round_id, user_id, inc['id'])
        except Exception as e:
            logger.error("posting_incidents_failed", error=str(e), round_id=round_id, user_id=str(user_id))

def run_prober(subscription_name: str):
    """
    Run the prober with async message processing.
    """
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    prober_topic_path = ensure_topic(publisher, PROJECT_ID, PROBER_TOPIC)
    alerter_topic_path = ensure_topic(publisher, PROJECT_ID, ALERTER_TOPIC)

    # Subscription to prober-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, prober_topic_path, subscription_name)

    logger.info("prober_initialized", subscription=subscription_path, project_id=PROJECT_ID, emulator_host=EMULATOR_HOST)

    # Create event loop for async operations
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Initialize async resources
    async def init_resources():
        pool = await get_db_pool()
        connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_PROBES)
        session = aiohttp.ClientSession(connector=connector)
        return pool, session
    
    pool, session = loop.run_until_complete(init_resources())

    def callback(message: pubsub_v1.subscriber.message.Message):
        """
        Callback that schedules async work (fire-and-forget).
        Acknowledges immediately without waiting for completion.
        """
        try:
            data = json.loads(message.data.decode('utf-8'))
            round_id = data['round_id']
            user_id = data['user_id']
            endpoint_url = data['endpoint_url']
            
            # Schedule async processing (don't wait)
            asyncio.run_coroutine_threadsafe(
                process_probe_job(pool, session, publisher, alerter_topic_path, 
                                round_id, user_id, endpoint_url),
                loop
            )
            
            # Acknowledge immediately
            message.ack()
            
        except Exception as e:
            logger.error("probe_scheduling_error", error=str(e))
            message.nack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    logger.info("prober_started")

    try:
        # Run event loop in separate thread (non-daemon so it survives main thread)
        import threading
        loop_thread = threading.Thread(target=loop.run_forever, daemon=False)
        loop_thread.start()
        
        # Wait for subscriber
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        logger.info("prober_stopping")
    except Exception as e:
        streaming_pull_future.cancel()
        logger.error("prober_error", error=str(e))
        sys.exit(1)
    finally:
        # Cleanup: stop the loop gracefully
        loop.call_soon_threadsafe(loop.stop)
        loop_thread.join(timeout=5)
        loop.run_until_complete(session.close())
        loop.run_until_complete(pool.close())
        loop.close()


def main():
    parser = argparse.ArgumentParser(description='Prober subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='prober-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_prober(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
