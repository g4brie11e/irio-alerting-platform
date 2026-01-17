#!/usr/bin/env python3
"""
Selector subscriber: consumes tick messages and, for selected users, publishes probe jobs to the Prober topic.

Logic per README:
1. On tick, increment round in `Rounds`.
2. Choose users to probe based on `probing_frequency_s` (round % probing_frequency_s == 0).
3. For each chosen user's endpoints, publish `(round, user_id, endpoint)` to `prober-topic`.

Usage:
  python3 selector.py --subscription selector-sub

Configuration is loaded from backend/.env:
  - PUBSUB_EMULATOR_HOST
  - PUBSUB_PROJECT_ID
  - DB_* for Postgres connection
"""

import json
import os
import sys
from typing import List, Tuple

from google.cloud import pubsub_v1
from psycopg2.extras import RealDictCursor

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.db_handlers import get_db  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()
SELECTOR_TOPIC = 'selector-topic'
PROBER_TOPIC = 'prober-topic'


def get_last_round_and_increment() -> int:
    """Read last round_id, insert a new one, and return the new round_id."""
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute('SELECT MAX(round_id) FROM rounds')
        row = cur.fetchone()
        last_round = row[0] if row and row[0] is not None else -1
        new_round = (last_round + 1)
        cur.execute('INSERT INTO rounds (round_id) VALUES (%s)', (new_round,))
        conn.commit()
        return new_round
    finally:
        conn.close()


def get_users_to_probe(round_id: int) -> List[Tuple[str, int]]:
    """Return list of (user_id, probing_frequency_s) to probe this round.
    Simple policy: probe when round_id % probing_frequency_s == 0.
    """
    conn = get_db()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT user_id, probing_frequency_s FROM users')
        users = cur.fetchall()
        selected = []
        for u in users:
            freq = int(u['probing_frequency_s'])
            if freq > 0 and (round_id % freq == 0):
                selected.append((u['user_id'], freq))
        return selected
    finally:
        conn.close()


def get_endpoints_for_user(user_id: str) -> List[str]:
    conn = get_db()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT endpoint_url FROM health_endpoints WHERE user_id = %s', (user_id,))
        return [row['endpoint_url'] for row in cur.fetchall()]
    finally:
        conn.close()


def publish_prober_jobs(publisher: pubsub_v1.PublisherClient, topic_path: str, round_id: int, user_id: str, endpoints: List[str]):
    for ep in endpoints:
        payload = {
            'type': 'probe',
            'round_id': round_id,
            'user_id': str(user_id),
            'endpoint_url': ep,
        }
        data = json.dumps(payload).encode('utf-8')
        publisher.publish(topic_path, data)


def run_selector(subscription_name: str):
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    selector_topic_path = ensure_topic(publisher, PROJECT_ID, SELECTOR_TOPIC)
    prober_topic_path = ensure_topic(publisher, PROJECT_ID, PROBER_TOPIC)

    # Subscription to selector-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, selector_topic_path, subscription_name)

    print(f"Selector listening on: {subscription_path}")
    print(f"Project={PROJECT_ID}, Emulator={EMULATOR_HOST}")

    def callback(message: pubsub_v1.subscriber.message.Message):
        try:
            # We don't rely on tick payload; any message triggers a new round
            new_round = get_last_round_and_increment()
            users = get_users_to_probe(new_round)
            total_jobs = 0
            for user_id, _freq in users:
                endpoints = get_endpoints_for_user(user_id)
                publish_prober_jobs(publisher, prober_topic_path, new_round, user_id, endpoints)
                total_jobs += len(endpoints)
            print(f"Round {new_round}: published {total_jobs} prober jobs for {len(users)} users")
        except Exception as e:
            print('Selector error in callback:', e)
        finally:
            message.ack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    print("Selector started. Press Ctrl+C to stop.")

    try:
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        print("Stopping selector...")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Selector subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='selector-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_selector(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
