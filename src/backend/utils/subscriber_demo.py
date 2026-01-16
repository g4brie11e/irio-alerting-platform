#!/usr/bin/env python3
"""
General-purpose Pub/Sub subscriber demo: listens to any topic and prints received messages.

Usage:
  python3 subscriber_demo.py --topic selector-topic                     # basic usage
  python3 subscriber_demo.py --topic prober-topic --subscription demo   # custom subscription name
  python3 subscriber_demo.py --topic alerter-topic --recreate           # delete + recreate subscription (clear backlog)
  python3 subscriber_demo.py --topic selector-topic --timeout 30        # stop after 30s

Reads configuration from backend/.env:
  - PUBSUB_EMULATOR_HOST
  - PUBSUB_PROJECT_ID

This is a local-only verification and debugging tool.
"""

import argparse
import json
import os
import sys
import time
from typing import Optional

from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud import pubsub_v1

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config, recreate_subscription  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()


def run_subscriber(topic_name: str, subscription_name: str, recreate: bool, timeout: Optional[float]):
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    topic_path = ensure_topic(publisher, PROJECT_ID, topic_name)
    if recreate:
        subscription_path = recreate_subscription(subscriber, PROJECT_ID, topic_path, subscription_name)
    else:
        subscription_path = ensure_subscription(subscriber, PROJECT_ID, topic_path, subscription_name)

    print(f"Listening on: {subscription_path}")
    print(f"Topic: {topic_name}")
    print(f"Project={PROJECT_ID}, Emulator={EMULATOR_HOST}")

    message_count = 0

    def callback(message: pubsub_v1.subscriber.message.Message):
        nonlocal message_count
        message_count += 1
        try:
            data = json.loads(message.data.decode('utf-8'))
            print(f"[{message_count}] Message received: {json.dumps(data, indent=2)}")
        except Exception:
            data = message.data.decode('utf-8')
            print(f"[{message_count}] Message received (raw): {data}")
        message.ack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    print("Subscriber started. Press Ctrl+C to stop.\n")

    try:
        if timeout is not None:
            streaming_pull_future.result(timeout=timeout)
        else:
            streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        print(f"\nStopping subscriber... (received {message_count} messages)")
    except Exception as e:
        streaming_pull_future.cancel()
        print("Subscriber error:", e)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='General-purpose Pub/Sub subscriber demo')
    parser.add_argument('--topic', type=str, required=True, help='Topic name to subscribe to (e.g., selector-topic, prober-topic, alerter-topic)')
    parser.add_argument('--subscription', type=str, default=None, help='Subscription name to use (default: <topic>-demo)')
    parser.add_argument('--recreate', action='store_true', help='Delete and recreate subscription (clears backlog)')
    parser.add_argument('--timeout', type=float, default=None, help='Seconds to run before stopping (default: infinite)')
    args = parser.parse_args()

    # Default subscription name based on topic
    subscription_name = args.subscription or f"{args.topic}-demo"

    run_subscriber(topic_name=args.topic, subscription_name=subscription_name, recreate=args.recreate, timeout=args.timeout)


if __name__ == '__main__':
    main()
