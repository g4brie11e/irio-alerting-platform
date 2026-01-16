"""
Shared Pub/Sub utilities for all distributed services (selector, prober, alerter).

Handles topic and subscription management for Google Cloud Pub/Sub Emulator.
"""

import os
from google.api_core.exceptions import AlreadyExists
from google.cloud import pubsub_v1


def ensure_topic(publisher: pubsub_v1.PublisherClient, project_id: str, topic_name: str) -> str:
    """
    Ensure a topic exists. Creates it if it doesn't.
    
    Args:
        publisher: Pub/Sub PublisherClient instance
        project_id: GCP project ID
        topic_name: Name of the topic
    
    Returns:
        Full topic path
    """
    topic_path = publisher.topic_path(project_id, topic_name)
    try:
        publisher.create_topic(request={'name': topic_path})
    except AlreadyExists:
        pass
    return topic_path


def ensure_subscription(subscriber: pubsub_v1.SubscriberClient, project_id: str, 
                        topic_path: str, subscription_name: str) -> str:
    """
    Ensure a subscription exists. Creates it if it doesn't.
    
    Args:
        subscriber: Pub/Sub SubscriberClient instance
        project_id: GCP project ID
        topic_path: Full path to the topic
        subscription_name: Name of the subscription
    
    Returns:
        Full subscription path
    """
    subscription_path = subscriber.subscription_path(project_id, subscription_name)
    try:
        subscriber.create_subscription(request={'name': subscription_path, 'topic': topic_path})
        print(f"Created subscription: {subscription_name}")
    except AlreadyExists:
        pass
    return subscription_path
