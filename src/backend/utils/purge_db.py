#!/usr/bin/env python3
"""Purge script: drop all platform tables from local Postgres."""

import os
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
