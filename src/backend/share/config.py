"""
Shared utilities for backend scripts: environment loading and Pub/Sub configuration.

Used by admin/utility scripts in backend/utils and distributed services.
"""

import os
from dotenv import load_dotenv
from os.path import join, dirname


def load_config() -> tuple[str, str]:
    """
    Load Pub/Sub configuration from backend/.env file.
    
    Returns:
        (EMULATOR_HOST, PROJECT_ID) tuple
    
    Raises:
        RuntimeError if required environment variables are not set
    """
    # Load from .env in parent directory of caller
    # For scripts in backend/utils or backend/{service}, go up to backend/.env
    dotenv_path = join(dirname(__file__), '../.env')
    load_dotenv(dotenv_path)
    
    emulator_host = os.getenv('PUBSUB_EMULATOR_HOST')
    project_id = os.getenv('PUBSUB_PROJECT_ID')
    
    if not emulator_host:
        raise RuntimeError("PUBSUB_EMULATOR_HOST not set in .env")
    if not project_id:
        raise RuntimeError("PUBSUB_PROJECT_ID not set in .env")
    
    # Set for Pub/Sub client library
    os.environ['PUBSUB_EMULATOR_HOST'] = emulator_host
    
    return emulator_host, project_id


def recreate_subscription(subscriber, project_id: str, topic_path: str, subscription_name: str) -> str:
    """
    Delete and recreate a subscription (clears backlog).
    
    Useful for admin/testing scripts that need a fresh start.
    
    Args:
        subscriber: Pub/Sub SubscriberClient instance
        project_id: GCP project ID
        topic_path: Full path to the topic
        subscription_name: Name of the subscription
    
    Returns:
        Full subscription path
    """
    from google.api_core.exceptions import NotFound
    
    subscription_path = subscriber.subscription_path(project_id, subscription_name)
    
    # Delete existing
    try:
        subscriber.delete_subscription(request={'subscription': subscription_path})
        print(f"Deleted subscription: {subscription_name}")
    except NotFound:
        pass
    
    # Create new
    subscriber.create_subscription(request={'name': subscription_path, 'topic': topic_path})
    print(f"Created subscription: {subscription_name}")
    
    return subscription_path
