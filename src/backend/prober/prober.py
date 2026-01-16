#!/usr/bin/env python3
"""
Prober subscriber: consumes probe jobs, sends HTTP requests, records timeseries, and publishes alert jobs.

Logic per README:
1. Consume probe jobs from `prober-topic` (round_id, user_id, endpoint_url).
2. Send HTTP GET to endpoint with timeout.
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
from share.db_handlers import get_db, evaluate_incidents  # noqa: E402
from share.pubsub_handlers import ensure_topic, ensure_subscription  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()

PROBER_TOPIC = 'prober-topic'
ALERTER_TOPIC = 'alerter-topic'


def get_user_timeout_threshold(user_id: int) -> float:
    """
    Get user's timeout_threshold_s from database.
    
    Returns timeout in seconds.
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT timeout_threshold_s FROM users WHERE user_id = %s", (user_id,))
        row = cursor.fetchone()
        if row:
            return row[0]
        return 5.0
    finally:
        cursor.close()
        conn.close()


def probe_endpoint(endpoint_url: str, timeout_sec: float) -> Dict[str, Any]:
    """
    Send HTTP GET request to endpoint and measure response.
    
    Args:
        endpoint_url: URL to probe
        timeout_sec: Timeout in seconds
    
    Returns dict with:
        - latency_ms: int or None (if timeout/error)
        - response_code: int or None (if timeout/connection error)
        - is_timeout: bool
    """
    start = time.time()
    
    try:
        response = requests.get(endpoint_url, timeout=timeout_sec)
        elapsed_ms = int((time.time() - start) * 1000)
        return {
            'latency_ms': elapsed_ms,
            'response_code': response.status_code,
            'is_timeout': False
        }
    except requests.Timeout:
        return {
            'latency_ms': None,
            'response_code': None,
            'is_timeout': True
        }
    except requests.RequestException as e:
        # Connection errors, DNS failures, etc.
        elapsed_ms = int((time.time() - start) * 1000)
        print(f"Request error for {endpoint_url}: {e}")
        return {
            'latency_ms': elapsed_ms,
            'response_code': -1,
            'is_timeout': False
        }


def record_timeseries(round_id: int, user_id: int, endpoint_url: str, probe_result: Dict[str, Any]):
    """
    Insert probe result into timeseries table.
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO timeseries (round_id, user_id, endpoint_url, latency_ms, response_code, is_timeout, timestamp)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            round_id,
            user_id,
            endpoint_url,
            probe_result['latency_ms'],
            probe_result['response_code'],
            probe_result['is_timeout'],
            datetime.now(timezone.utc)
        ))
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def filter_highest_severity_incidents(incidents: list) -> list:
    """
    Filter incidents to only those with the highest severity level.
    """
    if not incidents:
        return []
    
    max_severity = max(inc['severity'] for inc in incidents)
    return [inc for inc in incidents if inc['severity'] == max_severity]


def publish_alert_job(publisher: pubsub_v1.PublisherClient, alerter_topic_path: str, 
                      round_id: int, user_id: int, incident_id: int):
    """
    Publish alert job to alerter-topic.
    
    Payload: {round_id, user_id, incident_id}
    """
    payload = {
        'round_id': round_id,
        'user_id': user_id,
        'incident_id': incident_id
    }
    message = json.dumps(payload).encode('utf-8')
    publisher.publish(alerter_topic_path, data=message)
    print(f"Published alert job: round={round_id}, user={user_id}, incident={incident_id}")


def run_prober(subscription_name: str):
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()

    # Ensure topics
    prober_topic_path = ensure_topic(publisher, PROJECT_ID, PROBER_TOPIC)
    alerter_topic_path = ensure_topic(publisher, PROJECT_ID, ALERTER_TOPIC)

    # Subscription to prober-topic
    subscription_path = ensure_subscription(subscriber, PROJECT_ID, prober_topic_path, subscription_name)

    print(f"Prober listening on: {subscription_path}")
    print(f"Project={PROJECT_ID}, Emulator={EMULATOR_HOST}\n")

    def callback(message: pubsub_v1.subscriber.message.Message):
        try:
            data = json.loads(message.data.decode('utf-8'))
            round_id = data['round_id']
            user_id = data['user_id']
            endpoint_url = data['endpoint_url']
            
            print(f"[Round {round_id}] Probing user {user_id}: {endpoint_url}")
            
            # Get user's timeout threshold
            timeout_sec = get_user_timeout_threshold(user_id)
            
            # Probe the endpoint
            probe_result = probe_endpoint(endpoint_url, timeout_sec)
            
            # Record in timeseries
            record_timeseries(round_id, user_id, endpoint_url, probe_result)
            
            # Log result
            if probe_result['is_timeout']:
                print(f"  → TIMEOUT")
            elif probe_result['response_code'] is None:
                print(f"  → ERROR (latency: {probe_result['latency_ms']}ms)")
            else:
                print(f"  → {probe_result['response_code']} ({probe_result['latency_ms']}ms)")
            
            # Evaluate incidents for this user
            incidents = evaluate_incidents(user_id)
            
            # Publish alert jobs only for highest-severity incidents
            if incidents:
                highest_severity_incidents = filter_highest_severity_incidents(incidents)
                print(f"  → Found {len(incidents)} incident(s), {len(highest_severity_incidents)} highest-severity")
                for inc in highest_severity_incidents:
                    publish_alert_job(publisher, alerter_topic_path, round_id, user_id, inc['incident_id'])
            
            message.ack()
            
        except Exception as e:
            print(f"Error processing message: {e}")
            import traceback
            traceback.print_exc()
            message.nack()

    streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
    print("Prober started. Press Ctrl+C to stop.\n")

    try:
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        print("\nStopping prober...")
    except Exception as e:
        streaming_pull_future.cancel()
        print("Prober error:", e)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='Prober subscriber for Pub/Sub emulator')
    parser.add_argument('--subscription', type=str, default='prober-sub', help='Subscription name to use')
    args = parser.parse_args()

    run_prober(subscription_name=args.subscription)


if __name__ == '__main__':
    main()
