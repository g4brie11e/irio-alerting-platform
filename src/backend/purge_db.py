#!/usr/bin/env python3
"""Purge script: drop all platform tables from local Postgres."""

import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "alerting_platform"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5432"),
}


def main():
    conn = psycopg2.connect(**DB_CONFIG)
    with conn:
        with conn.cursor() as cur:
            print("Dropping all platform tables...")
            cur.execute("DROP TABLE IF EXISTS event_log CASCADE")
            cur.execute("DROP TABLE IF EXISTS timeseries CASCADE")
            cur.execute("DROP TABLE IF EXISTS health_endpoints CASCADE")
            cur.execute("DROP TABLE IF EXISTS incidents CASCADE")
            cur.execute("DROP TABLE IF EXISTS users CASCADE")
            cur.execute("DROP TABLE IF EXISTS rounds CASCADE")
    conn.close()
    print("All platform tables dropped successfully.")
    print("Run init_db.py to recreate the schema.")


if __name__ == "__main__":
    main()
