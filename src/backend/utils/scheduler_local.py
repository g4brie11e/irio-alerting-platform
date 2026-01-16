#!/usr/bin/env python3
"""
Local scheduler that publishes tick messages to the Selector topic every N seconds.

Usage:
  python3 scheduler_local.py            # publish a tick every 1s until Ctrl+C
  python3 scheduler_local.py --interval 2.5
  python3 scheduler_local.py --duration 60  # run for 60s then exit

Reads configuration from backend/.env:
  - PUBSUB_EMULATOR_HOST (e.g., localhost:8085)
  - PUBSUB_PROJECT_ID (e.g., alerting-platform-local)

This is for local development only. In cloud, use Google Cloud Scheduler.
"""

import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone

from google.api_core.exceptions import AlreadyExists
from google.cloud import pubsub_v1

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402
from share.pubsub_handlers import ensure_topic  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()
TOPIC_NAME = 'selector-topic'

_stop = False


def _handle_sigint(signum, frame):
    global _stop
    _stop = True


def publish_ticks(interval: float, duration: float | None):
    publisher = pubsub_v1.PublisherClient()
    topic_path = ensure_topic(publisher, PROJECT_ID, TOPIC_NAME)

    print(f"Scheduler started: interval={interval}s, project={PROJECT_ID}, emulator={EMULATOR_HOST}")
    print("Publishing ticks to:", topic_path)
    start_time = time.time()

    while not _stop:
        now = datetime.now(timezone.utc).isoformat()
        payload = {
            'type': 'tick',
            'emitted_at': now
        }
        data = json.dumps(payload).encode('utf-8')
        publisher.publish(topic_path, data)
        # Optional: no need to wait for future().result() here; fire-and-forget is fine locally
        print(f"Tick @ {now}")

        # Sleep until next interval
        end = time.time()
        sleep_for = max(0.0, interval - (end - start_time) % interval)
        time.sleep(sleep_for)

        if duration is not None and (time.time() - start_time) >= duration:
            break

    print("Scheduler stopped.")


def main():
    parser = argparse.ArgumentParser(description='Local tick scheduler for Pub/Sub emulator')
    parser.add_argument('--interval', type=float, default=1.0, help='Seconds between ticks (default: 1.0)')
    parser.add_argument('--duration', type=float, default=None, help='Total seconds to run before exiting (default: unlimited)')
    args = parser.parse_args()

    # Handle Ctrl+C cleanly
    signal.signal(signal.SIGINT, _handle_sigint)
    signal.signal(signal.SIGTERM, _handle_sigint)

    try:
        publish_ticks(interval=args.interval, duration=args.duration)
    except Exception as e:
        print('Error running scheduler:', e)
        sys.exit(1)


if __name__ == '__main__':
    main()
