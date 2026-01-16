import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from os.path import join, dirname

dotenv_path = join(dirname(__file__), '../.env')
load_dotenv(dotenv_path)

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
        print(f"Error: Could not connect to database. {str(e)}")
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
        cur.execute('SELECT probing_frequency_s, timeout_threshold_s FROM users WHERE user_id = %s', (user_id,))
        (r1, r2) = cur.fetchone()
        probing_freq_ms = int(r1) * 1000
        timeout_threshold_ms = int(r2) * 1000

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
        last_round = int(cur.fetchone())

        # Calculate the first needed round
        max_lookback = max([incident['sample_size'] for incident in incidents])
        first_round = last_round - max_lookback + 1

        # Get all required timeseries data
        cur.execute('''
            SELECT endpoint_url, latency_ms, response_code, timeout, round_id
            FROM timeseries
            WHERE user_id = %s AND round_id >= %d
            ORDER BY round_id DESC
        ''', (user_id,first_round,))
        
        timeseries = [dict(row) for row in cur.fetchall()]
        cur.close()
        
        if not timeseries:
            return []
        
        # Get all unique rounds sorted descending
        all_rounds = reversed(range(first_round, last_round + 1))
        
        triggered_incidents = []
        
        # Check each incident specification
        for incident in incidents:
            triggered = False
            
            # Get the last N rounds based on sample_size
            sample_size = incident['sample_size']
            relevant_rounds = all_rounds[:sample_size]

            # Get data on each monitored endpoint
            triggered_endpoints = 0
            for endpoint in endpoints:
                sample_data = [ts for ts in timeseries if ts['round_id'] in relevant_rounds and ts['endpoint_url'] == endpoint]
                
                if incident['incident_type'] == 'latency':
                    # Collect latency data
                    latencies = []
                    for d in sample_data:
                        if d['timeout']:
                            # Timeouts count towards high-latency incidents
                            latencies.append(timeout_threshold_ms)
                        else:
                            latencies.append(d['latency_ms'])
                    # Add missing data points as in-progress
                    for r in relevant_rounds:
                        if r not in [d['round_id'] for d in sample_data]:
                            # Calculate so-far latency
                            so_far_latency_ms = (last_round - r) * probing_freq_ms
                            latencies.append(so_far_latency_ms)

                    # Check latency percentile across sample
                    latencies = sorted(latencies)
                    
                    percentile_index = int((incident['percent'] / 100.0) * len(latencies)) - 1
                    percentile_index = max(0, percentile_index)
                    percentile_value = latencies[percentile_index]
                    if percentile_value > incident['latency_threshold_ms']:
                        triggered = True
                
                elif incident['incident_type'] == 'bad_codes':
                    # Check bad response codes percentage across sample
                    # Note: -1 is always treated as a bad code (connection/DNS errors)
                    bad_codes = [int(c.strip()) for c in incident['bad_response_codes'].split(',')] if incident['bad_response_codes'] else []
                    bad_count = sum(1 for d in sample_data if not d['timeout'] and (d['response_code'] in bad_codes or d['response_code'] == -1))
                    total_count = len(relevant_rounds)
                    
                    if total_count > 0:
                        bad_percent = (bad_count / total_count) * 100
                        if bad_percent >= incident['percent']:
                            triggered = True
                
                elif incident['incident_type'] == 'timeout':
                    # Check timeout percentage across sample
                    timeout_count = sum(1 for d in sample_data if d['timeout'])
                    total_count = len(relevant_rounds)
                    
                    if total_count > 0:
                        timeout_percent = (timeout_count / total_count) * 100
                        if timeout_percent >= incident['percent']:
                            triggered = True
            
                if triggered:
                    triggered_endpoints += 1
            
            if triggered_endpoints >= incident['min_affected_instances']:
                triggered_incidents.append(incident)
        
        return triggered_incidents
    
    finally:
        if should_close and conn:
            conn.close()
