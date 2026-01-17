import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from os.path import join, dirname
from share.logic import gen_relevant_rounds, detect_incidents
from share.logging import configure_logging

dotenv_path = join(dirname(__file__), '../.env')
load_dotenv(dotenv_path)

logger = configure_logging("db_handlers")

# Database connection
def get_db():
    try:
        conn = psycopg2.connect(
            dbname=os.getenv('DB_NAME'),
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD'),
            host=os.getenv('DB_HOST'),
            port=os.getenv('DB_PORT')
        )
        return conn
    except psycopg2.OperationalError as e:
        logger.error("db_connection_failed", error=str(e))
        raise


def evaluate_incidents(user_id, conn=None):
    """
    Evaluate all incidents for a user based on recent timeseries data.
    Returns a list of triggered incidents.
    """
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True
    
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)

        # Get user data
        cur.execute('SELECT probing_frequency_s FROM users WHERE user_id = %s', (user_id,))
        probing_freq_s = int(cur.fetchone()['probing_frequency_s'])

        # Get monitored endpoints
        cur.execute('SELECT endpoint_url FROM health_endpoints WHERE user_id = %s', (user_id,))
        endpoints = [row for row in cur.fetchall()]
        
        # Get incident specs
        cur.execute('SELECT * FROM incidents WHERE user_id = %s', (user_id,))
        incidents = [dict(row) for row in cur.fetchall()]
        
        if not incidents:
            return []
        
        # Get the current round
        cur.execute('SELECT max(round_id) FROM rounds')
        last_round = int(cur.fetchone()['max'])

        all_rounds = gen_relevant_rounds(incidents, last_round, probing_freq_s)

        # Get all required timeseries data
        cur.execute('''
            SELECT endpoint_url, latency_ms, response_code, timeout, round_id
            FROM timeseries
            WHERE user_id = %s AND round_id >= %s
            ORDER BY round_id DESC
        ''', (user_id, all_rounds[-1],))
        
        timeseries = [dict(row) for row in cur.fetchall()]
        cur.close()
        
        return detect_incidents(endpoints, incidents, timeseries, all_rounds, last_round)
    finally:
        if should_close and conn:
            conn.close()
