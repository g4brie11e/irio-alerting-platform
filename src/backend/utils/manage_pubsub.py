#!/usr/bin/env python3
"""
Manage the Pub/Sub emulator: start/stop and create/delete topics.

Usage:
    python3 manage_pubsub.py start       # Start emulator and create topics
    python3 manage_pubsub.py stop        # Stop the emulator
    python3 manage_pubsub.py recreate    # Delete and recreate all topics (clears queued messages)
"""

import argparse
import os
import subprocess
import sys
import time
from google.cloud import pubsub_v1
from google.api_core.exceptions import AlreadyExists, NotFound

# Add share module to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from share.config import load_config  # noqa: E402

# Load configuration
EMULATOR_HOST, PROJECT_ID = load_config()

# Define all topics used by the platform
TOPICS = [
    "selector-topic",  # Receives scheduler ticks
    "prober-topic",    # Receives probe requests from Selector
    "alerter-topic",   # Receives alert requests from Prober
]


def start_emulator():
    """Start the Pub/Sub emulator in the background."""
    print(f"Starting Pub/Sub emulator on {EMULATOR_HOST}...")
    
    # Check if emulator is already running
    try:
        result = subprocess.run(
            ["pgrep", "-f", "cloud-pubsub-emulator"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("Pub/Sub emulator is already running.")
            return
    except Exception:
        pass
    
    # Start the emulator in the background
    try:
        subprocess.Popen(
            ["gcloud", "beta", "emulators", "pubsub", "start", f"--host-port={EMULATOR_HOST}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True
        )
        print("Waiting for emulator to start...")
        time.sleep(3)  # Give it time to start
        print(f"✓ Pub/Sub emulator started on {EMULATOR_HOST}")
    except Exception as e:
        print(f"✗ Failed to start emulator: {e}")
        sys.exit(1)


def stop_emulator():
    """Stop the Pub/Sub emulator."""
    print("Stopping Pub/Sub emulator...")
    try:
        result = subprocess.run(
            ["pkill", "-f", "cloud-pubsub-emulator"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("✓ Pub/Sub emulator stopped")
        else:
            print("Pub/Sub emulator was not running")
    except Exception as e:
        print(f"✗ Failed to stop emulator: {e}")
        sys.exit(1)


def delete_topic(publisher, topic_path):
    """Delete a topic if it exists."""
    try:
        publisher.delete_topic(request={"topic": topic_path})
        return True
    except NotFound:
        return False
    except Exception as e:
        print(f"✗ Error deleting topic {topic_path}: {e}")
        return False


def create_topic(publisher, topic_path):
    """Create a topic if it doesn't exist."""
    try:
        publisher.create_topic(request={"name": topic_path})
        return True
    except AlreadyExists:
        return False
    except Exception as e:
        print(f"✗ Error creating topic {topic_path}: {e}")
        return False


def recreate_topics():
    """Delete and recreate all topics to clear queued messages."""
    print("\nRecreating all topics (clearing queued messages)...")
    
    publisher = pubsub_v1.PublisherClient()
    
    for topic_name in TOPICS:
        topic_path = publisher.topic_path(PROJECT_ID, topic_name)
        
        # Delete existing topic
        deleted = delete_topic(publisher, topic_path)
        if deleted:
            print(f"  - Deleted topic: {topic_name}")
        
        # Create topic
        created = create_topic(publisher, topic_path)
        if created:
            print(f"  ✓ Created topic: {topic_name}")
        else:
            print(f"  ~ Topic already exists: {topic_name}")
    
    print("✓ All topics ready\n")


def create_topics_if_needed():
    """Create topics only if they don't exist."""
    print("\nEnsuring all topics exist...")
    
    publisher = pubsub_v1.PublisherClient()
    
    for topic_name in TOPICS:
        topic_path = publisher.topic_path(PROJECT_ID, topic_name)
        
        created = create_topic(publisher, topic_path)
        if created:
            print(f"  ✓ Created topic: {topic_name}")
        else:
            print(f"  ~ Topic already exists: {topic_name}")
    
    print("✓ All topics ready\n")


def main():
    parser = argparse.ArgumentParser(
        description="Manage the Pub/Sub emulator and topics for the alerting platform"
    )
    parser.add_argument(
        "action",
        choices=["start", "stop", "recreate"],
        help="Action to perform: start (start emulator and create topics), "
             "stop (stop emulator), recreate (delete and recreate all topics)"
    )
    
    args = parser.parse_args()
    
    if args.action == "start":
        start_emulator()
        create_topics_if_needed()
        print(f"Pub/Sub emulator is ready at {EMULATOR_HOST}")
        print(f"Set PUBSUB_EMULATOR_HOST={EMULATOR_HOST} in your environment to use it")
    
    elif args.action == "stop":
        stop_emulator()
    
    elif args.action == "recreate":
        # Ensure emulator is running first
        try:
            publisher = pubsub_v1.PublisherClient()
            # Test connection
            publisher.list_topics(request={"project": f"projects/{PROJECT_ID}"})
        except Exception:
            print("✗ Pub/Sub emulator is not running. Start it first with: python3 manage_pubsub.py start")
            sys.exit(1)
        
        recreate_topics()


if __name__ == "__main__":
    main()
