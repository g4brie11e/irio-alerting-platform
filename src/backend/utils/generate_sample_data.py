#!/usr/bin/env python3
"""Populate the local Postgres with coherent sample data for the alerting platform."""

import os
import random
import uuid
from datetime import timedelta

import psycopg2
from dotenv import load_dotenv
from os.path import join, dirname

dotenv_path = join(dirname(__file__), '../.env')
load_dotenv(dotenv_path)

DB_CONFIG = {
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
}


def connect():
    return psycopg2.connect(**DB_CONFIG)


def ensure_rounds(conn, total_rounds: int):
    """Ensure rounds table has round_id from 0..total_rounds inclusive."""
    with conn.cursor() as cur:
        cur.execute("SELECT round_id FROM rounds ORDER BY round_id")
        existing = {row[0] for row in cur.fetchall()}
        max_existing = max(existing) if existing else -1
        needed = [r for r in range(0, total_rounds + 1) if r not in existing]
        for r in needed:
            cur.execute("INSERT INTO rounds (round_id) VALUES (%s)", (r,))
        conn.commit()
        cur.execute("SELECT id, round_id FROM rounds ORDER BY round_id")
        return cur.fetchall()


def generate_users(conn, num_users: int = 8, endpoints_per_user: int = 3):
    users = []
    with conn.cursor() as cur:
        for i in range(num_users):
            user_id = str(uuid.uuid4())
            probing_frequency_s = random.choice([15, 30, 60])
            incident_cooldown_s = random.choice([60, 120, 300])
            timeout_threshold_s = random.choice([15, 20, 30, 40])
            alert_endpoint = f"https://alerts{i}.example.com/webhook"
            discovery_endpoint = f"https://svc{i}.example.com/discover"

            cur.execute(
                """
                INSERT INTO users (
                    user_id, alert_endpoint, service_discovery_endpoint,
                    probing_frequency_s, incident_cooldown_s, timeout_threshold_s,
                    last_alert_severity, last_alert_round
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    alert_endpoint,
                    discovery_endpoint,
                    probing_frequency_s,
                    incident_cooldown_s,
                    timeout_threshold_s,
                    -1,
                    0,
                ),
            )

            # incidents per user (two flavors)
            incident_rows = [
                {
                    "name": "High latency",
                    "severity": 2,
                    "min_affected": random.choice([1, 2]),
                    "type": "latency",
                    "sample_size": random.choice([5, 10, 15]),
                    "percent": 95,
                    "lat_ms": random.choice([800, 1200, 1800]),
                },
                {
                    "name": "Error spike",
                    "severity": 2,
                    "min_affected": random.choice([1, 2]),
                    "type": "bad_codes",
                    "sample_size": random.choice([5, 10, 15]),
                    "bad_codes": "500,502,503",
                    "percent": random.choice([5, 10, 15]),
                },
                {
                    "name": "Timeout storm",
                    "severity": 3,
                    "min_affected": 1,
                    "type": "timeout",
                    "sample_size": random.choice([5, 10, 15]),
                    "percent": random.choice([5, 10, 20]),
                },
            ]

            for inc in incident_rows:
                cur.execute(
                    """
                    INSERT INTO incidents (
                        user_id, name, severity, min_affected_instances,
                        incident_type, sample_size, percent, latency_threshold_ms,
                        bad_response_codes
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        inc["name"],
                        inc["severity"],
                        inc["min_affected"],
                        inc["type"],
                        inc["sample_size"],
                        inc["percent"],
                        inc.get("lat_ms"),
                        inc.get("bad_codes"),
                    ),
                )

            # health endpoints
            endpoints = [f"https://svc{i}.example.com/health/{j}" for j in range(1, endpoints_per_user + 1)]
            for ep in endpoints:
                cur.execute(
                    "INSERT INTO health_endpoints (user_id, endpoint_url) VALUES (%s, %s)",
                    (user_id, ep),
                )

            users.append({"user_id": user_id, "endpoints": endpoints})

        conn.commit()
    return users


def generate_timeseries(conn, rounds_rows, users, timeout_rate=0.08, error_rate=0.07, skip_rate=0.03):
    """Generate timeseries data for every endpoint across rounds.
    
    Args:
        skip_rate: Probability of skipping a datapoint to simulate lost/delayed data
    """
    total_records = 0
    skipped_records = 0
    
    with conn.cursor() as cur:
        for round_pk, round_number in rounds_rows:
            for user in users:
                for endpoint in user["endpoints"]:
                    # Simulate lost or not-yet-delivered datapoints
                    if random.random() < skip_rate:
                        skipped_records += 1
                        continue
                    
                    is_timeout = random.random() < timeout_rate
                    if is_timeout:
                        latency_ms = random.randint(3000, 5000)
                        response_code = None
                    else:
                        bad = random.random() < error_rate
                        response_code = random.choice([500, 502, 503]) if bad else random.choice([200, 201, 204])
                        base = random.choice([120, 180, 250, 400, 700])
                        jitter = random.randint(0, 200)
                        latency_ms = base + jitter if not bad else base + jitter + 600

                    cur.execute(
                        """
                        INSERT INTO timeseries (user_id, endpoint_url, round_id, timeout, latency_ms, response_code)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (user["user_id"], endpoint, round_pk, is_timeout, latency_ms, response_code),
                    )
                    total_records += 1
        conn.commit()
    
    return total_records, skipped_records


def generate_event_log(conn, rounds_rows, users):
    """Add a few alerts into event_log for realism."""
    with conn.cursor() as cur:
        for user in users:
            # pick a late round for a severe alert
            if len(rounds_rows) < 5:
                continue
            round_pk, _ = random.choice(rounds_rows[-5:])
            incident_name = random.choice(["Outage", "High latency"])
            severity = 3 if incident_name == "Outage" else 2
            cur.execute(
                """
                INSERT INTO event_log (user_id, incident_name, severity, round_id)
                VALUES (%s, %s, %s, %s)
                """,
                (user["user_id"], incident_name, severity, round_pk),
            )
        conn.commit()


def main():
    random.seed(42)
    conn = connect()
    try:
        rounds_rows = ensure_rounds(conn, total_rounds=60)  # 0..60
        users = generate_users(conn, num_users=10, endpoints_per_user=3)
        total_records, skipped_records = generate_timeseries(conn, rounds_rows, users)
        generate_event_log(conn, rounds_rows, users)
        
        print("\n" + "="*60)
        print("Sample data generated successfully!")
        print("="*60)
        print(f"\nGenerated {len(rounds_rows)} rounds (0-{len(rounds_rows)-1})")
        print(f"Generated {total_records} timeseries records ({skipped_records} skipped to simulate lost data)")
        print(f"\nCreated {len(users)} users:")
        for i, user in enumerate(users, 1):
            print(f"  {i}. {user['user_id']}")
        print("\n" + "="*60 + "\n")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
