#!/usr/bin/env python3
"""
Selector subscriber (ASYNC): consumes tick messages and, for selected users, publishes probe jobs to the Prober topic.

Logic per README:
1. On tick, increment round in `Rounds`.
2. Choose users to probe based on `probing_frequency_s` (round % probing_frequency_s == 0).
3. For each chosen user's endpoints, publish `(round, user_id, endpoint)` to `prober-topic`.

Usage:
  python3 selector_async.py --subscription selector-sub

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
from typing import List, Tuple
from concurrent.futures import TimeoutError

import asyncpg
from google.cloud import pubsub_v1

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.db_handlers_async import get_db_pool  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402
from share.logging import configure_logging  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()
logger = configure_logging("selector")
SELECTOR_TOPIC = 'selector-topic'
PROBER_TOPIC = 'prober-topic'


async def get_last_round_and_increment(pool: asyncpg.Pool) -> int:
    """Read last round_id, insert a new one, and return the new round_id."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT MAX(round_id) as max_round FROM rounds')
        last_round = row['max_round'] if row and row['max_round'] is not None else -1
        new_round = last_round + 1
        await conn.execute('INSERT INTO rounds (round_id) VALUES ($1)', new_round)
        return new_round


async def get_users_to_probe(pool: asyncpg.Pool, round_id: int) -> List[Tuple[str, int]]:
    """
    Return list of (user_id, probing_frequency_s) to probe this round.
    
    Simple policy: probe when round_id % probing_frequency_s == 0.
    """
    async with pool.acquire() as conn:
        users = await conn.fetch('SELECT user_id, probing_frequency_s FROM users')
        selected = []
        for u in users:
            freq = int(u['probing_frequency_s'])
            if freq > 0 and (round_id % freq == 0):
                selected.append((u['user_id'], freq))
        return selected


async def get_endpoints_for_user(pool: asyncpg.Pool, user_id: str) -> List[str]:
    """Get all health endpoints for a user."""
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT endpoint_url FROM health_endpoints WHERE user_id = $1', user_id)
        return [row['endpoint_url'] for row in rows]


def publish_prober_jobs(publisher: pubsub_v1.PublisherClient, topic_path: str, 
                        round_id: int, user_id: str, endpoints: List[str]):
    """Publish prober jobs for all endpoints of a user."""
    for ep in endpoints:
        payload = {
            'type': 'probe',
            'round_id': round_id,
            'user_id': str(user_id),
            'endpoint_url': ep,
        }
        data = json.dumps(payload).encode('utf-8')
        publisher.publish(topic_path, data)


async def process_tick(pool: asyncpg.Pool, publisher: pubsub_v1.PublisherClient, 
                      prober_topic_path: str):
    """
    Process a single tick message asynchronously.
    """
    try:
        # Increment round
        new_round = await get_last_round_and_increment(pool)
        
        # Get users to probe
        users = await get_users_to_probe(pool, new_round)
        
        # Publish prober jobs for each user's endpoints
        total_jobs = 0
        for user_id, _freq in users:
            endpoints = await get_endpoints_for_user(pool, user_id)
            publish_prober_jobs(publisher, prober_topic_path, new_round, user_id, endpoints)
            total_jobs += len(endpoints)
        
        logger.info("round_completed", round_id=new_round, total_jobs=total_jobs, users_count=len(users))
    
    except Exception as e:
        logger.error("process_tick_error", error=str(e))

def run_selector(subscription_name: str):
    """
    Run the selector with async message processing.
    """
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    selector_topic_path = ensure_topic(publisher, PROJECT_ID, SELECTOR_TOPIC)
    prober_topic_path = ensure_topic(publisher, PROJECT_ID, PROBER_TOPIC)

    # Subscription to selector-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, selector_topic_path, subscription_name)

    logger.info("selector_initialized", subscription=subscription_path, project_id=PROJECT_ID, emulator_host=EMULATOR_HOST)

    # Create event loop for async operations
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Initialize async database pool
    pool = loop.run_until_complete(get_db_pool())

    def callback(message: pubsub_v1.subscriber.message.Message):
        """
        Callback that schedules async work (fire-and-forget).
        Acknowledges immediately without waiting for completion.
        """
        try:
            # Schedule async processing (don't wait)
            asyncio.run_coroutine_threadsafe(
                process_tick(pool, publisher, prober_topic_path),
                loop
            )
            
            # Acknowledge immediately
            message.ack()
                
        except Exception as e:
            logger.error("selector_scheduling_error", error=str(e))
            message.nack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    logger.info("selector_started")

    try:
        # Run event loop in separate thread (non-daemon so it survives main thread)
        import threading
        loop_thread = threading.Thread(target=loop.run_forever, daemon=False)
        loop_thread.start()
        
        # Wait for subscriber
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        logger.info("selector_stopping")
    finally:
        # Cleanup: stop the loop gracefully
        loop.call_soon_threadsafe(loop.stop)
        loop_thread.join(timeout=5)
        loop.run_until_complete(pool.close())
        loop.close()


def main():
    parser = argparse.ArgumentParser(description='Selector subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='selector-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_selector(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
