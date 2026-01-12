#!/usr/bin/env python3
"""
Database initialization script for the Alerting Platform.
Creates all necessary tables with the correct schema.
"""

import os
import sys
import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def init_db():
    """Initialize the database with all required tables."""
    
    try:
        conn = psycopg2.connect(
            dbname=os.getenv('DB_NAME', 'alerting_platform'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'postgres'),
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432')
        )
    except psycopg2.OperationalError as e:
        print(f"Error: Could not connect to database. {str(e)}")
        print("Make sure PostgreSQL is running with the correct credentials in .env")
        sys.exit(1)
    
    cur = conn.cursor()
    
    # Create Users table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id UUID PRIMARY KEY,
            alert_endpoint TEXT NOT NULL,
            service_discovery_endpoint TEXT NOT NULL,
            probing_frequency_s INTEGER NOT NULL,
            incident_cooldown_s INTEGER NOT NULL,
            timeout_threshold_s INTEGER NOT NULL DEFAULT 30,
            last_alert_severity INTEGER DEFAULT -1,
            last_alert_round INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create Incidents table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS incidents (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(user_id),
            name TEXT NOT NULL,
            severity INTEGER NOT NULL,
            min_affected_instances INTEGER NOT NULL,
            incident_type TEXT NOT NULL CHECK (incident_type IN ('latency','bad_codes','timeout')),
            sample_size INTEGER NOT NULL DEFAULT 5,
            percent INTEGER NOT NULL,
            latency_threshold_ms INTEGER,
            bad_response_codes TEXT
        )
    ''')
    
    # Create HealthEndpoints table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS health_endpoints (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(user_id),
            endpoint_url TEXT NOT NULL
        )
    ''')
    
    # Create Rounds table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS rounds (
            id SERIAL PRIMARY KEY,
            round_id INTEGER NOT NULL UNIQUE
        )
    ''')
    
    # Initialize rounds with round_id = 0
    cur.execute('SELECT COUNT(*) FROM rounds')
    if cur.fetchone()[0] == 0:
        cur.execute('INSERT INTO rounds (round_id) VALUES (0)')
    
    # Create TimeSeries table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS timeseries (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(user_id),
            endpoint_url TEXT NOT NULL,
            round_id INTEGER NOT NULL,
            timeout BOOLEAN NOT NULL,
            latency_ms INTEGER NOT NULL,
            response_code INTEGER,
            FOREIGN KEY (round_id) REFERENCES rounds(id)
        )
    ''')
    
    # Create EventLog table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS event_log (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(user_id),
            incident_name TEXT NOT NULL,
            severity INTEGER NOT NULL,
            round_id INTEGER NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (round_id) REFERENCES rounds(id)
        )
    ''')
    
    conn.commit()
    cur.close()
    conn.close()
    
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_db()
