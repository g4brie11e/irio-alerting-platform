"""
Prober - Health endpoint monitoring component

This component:
1. Periodically probes health endpoints for all registered users
2. Collects latency and response code data
3. Stores data in the TimeSeries table
4. Detects incidents based on user-specified criteria
5. Sends alerts when incidents are detected
"""

import os
import sys
import time
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime
import threading
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database connection
def get_db():
    try:
        conn = psycopg2.connect(
            dbname=os.getenv('DB_NAME', 'alerting_platform'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'postgres'),
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432')
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"Error: Could not connect to database. {str(e)}")
        raise


def get_current_round(conn):
    """Get the current round ID from the database"""
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT id, round_id FROM rounds ORDER BY round_id DESC LIMIT 1')
    result = cur.fetchone()
    cur.close()
    
    if result:
        return result['id'], result['round_id']
    else:
        return None, 0


def probe_endpoint(endpoint_url, timeout=30):
    """
    Probe a single health endpoint
    Returns: (latency_ms, response_code, timeout_occurred)
    """
    try:
        start_time = time.time()
        response = requests.get(endpoint_url, timeout=timeout)
        latency_ms = int((time.time() - start_time) * 1000)
        response_code = response.status_code
        return latency_ms, response_code, False
    except requests.Timeout:
        # Timeout occurred after 30 seconds
        latency_ms = timeout * 1000
        return latency_ms, None, True
    except Exception as e:
        # Connection error or other exception
        latency_ms = timeout * 1000
        return latency_ms, None, True


def store_probe_data(user_id, endpoint_url, round_pk_id, latency_ms, response_code, timeout, conn):
    """Store probe data in TimeSeries table"""
    cur = conn.cursor()
    try:
        cur.execute(
            '''INSERT INTO timeseries (user_id, endpoint_url, round_id, timeout, latency_ms, response_code)
               VALUES (%s, %s, %s, %s, %s, %s)''',
            (user_id, endpoint_url, round_pk_id, timeout, latency_ms, response_code)
        )
        conn.commit()
    except Exception as e:
        print(f"Error storing probe data: {e}")
        conn.rollback()
    finally:
        cur.close()


def evaluate_incidents(user_id, conn):
    """
    Evaluate all incidents for a user based on recent timeseries data.
    Returns list of triggered incidents.
    """
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        # Get user info
        cur.execute('SELECT * FROM users WHERE user_id = %s', (user_id,))
        user = cur.fetchone()
        if not user:
            return []
        
        # Get incident specs
        cur.execute('SELECT * FROM incidents WHERE user_id = %s ORDER BY severity DESC', (user_id,))
        incidents = [dict(row) for row in cur.fetchall()]
        
        if not incidents:
            return []
        
        # Get current round
        _, current_round_id = get_current_round(conn)
        
        triggered_incidents = []
        
        for incident in incidents:
            incident_id = incident['id']
            incident_type = incident['incident_type']
            sample_size = incident['sample_size']
            percent_threshold = incident['percent']
            min_affected = incident['min_affected_instances']
            severity = incident['severity']
            
            # Get recent timeseries data
            cur.execute(
                '''SELECT endpoint_url, latency_ms, response_code, timeout
                   FROM timeseries
                   WHERE user_id = %s
                   ORDER BY round_id DESC
                   LIMIT %s''',
                (user_id, sample_size)
            )
            recent_data = [dict(row) for row in cur.fetchall()]
            
            if len(recent_data) < sample_size:
                # Not enough data yet
                continue
            
            # Evaluate based on incident type
            if incident_type == 'latency':
                threshold = incident['latency_threshold_ms']
                affected_count = sum(1 for row in recent_data if row['latency_ms'] > threshold)
                percent_affected = (affected_count / len(recent_data)) * 100
                
                if percent_affected >= percent_threshold and affected_count >= min_affected:
                    triggered_incidents.append({
                        'incident_id': incident_id,
                        'incident_name': incident['name'],
                        'severity': severity,
                        'type': 'latency',
                        'message': f"{percent_affected:.1f}% of endpoints have latency > {threshold}ms"
                    })
                    break  # Only one incident per evaluation (highest severity first)
            
            elif incident_type == 'bad_codes':
                bad_codes = incident['bad_response_codes']
                if bad_codes:
                    bad_codes_list = [int(code.strip()) for code in str(bad_codes).strip('{}').split(',')]
                    affected_count = sum(1 for row in recent_data if row['response_code'] in bad_codes_list)
                    percent_affected = (affected_count / len(recent_data)) * 100
                    
                    if percent_affected >= percent_threshold and affected_count >= min_affected:
                        triggered_incidents.append({
                            'incident_id': incident_id,
                            'incident_name': incident['name'],
                            'severity': severity,
                            'type': 'bad_codes',
                            'message': f"{percent_affected:.1f}% of endpoints returned bad response codes"
                        })
                        break
            
            elif incident_type == 'timeout':
                affected_count = sum(1 for row in recent_data if row['timeout'])
                percent_affected = (affected_count / len(recent_data)) * 100
                
                if percent_affected >= percent_threshold and affected_count >= min_affected:
                    triggered_incidents.append({
                        'incident_id': incident_id,
                        'incident_name': incident['name'],
                        'severity': severity,
                        'type': 'timeout',
                        'message': f"{percent_affected:.1f}% of probes timed out"
                    })
                    break
        
        return triggered_incidents
    
    except Exception as e:
        print(f"Error evaluating incidents: {e}")
        return []
    finally:
        cur.close()


def send_alert(user_id, incident, conn):
    """Send alert to user's alert endpoint and log to event_log"""
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        # Get user's alert endpoint
        cur.execute('SELECT alert_endpoint, incident_cooldown_s, last_alert_severity, last_alert_round FROM users WHERE user_id = %s', (user_id,))
        user = cur.fetchone()
        
        if not user:
            return
        
        alert_endpoint = user['alert_endpoint']
        cooldown = user['incident_cooldown_s']
        last_alert_severity = user['last_alert_severity']
        last_alert_round = user['last_alert_round']
        _, current_round_id = get_current_round(conn)
        
        # Check if we're in cooldown (only if same or lower severity)
        if last_alert_severity != -1 and incident['severity'] <= last_alert_severity:
            rounds_since_alert = current_round_id - last_alert_round
            seconds_since_alert = rounds_since_alert * 5  # Assuming 5 second probing frequency
            if seconds_since_alert < cooldown:
                print(f"  [COOLDOWN] Incident {incident['incident_name']} still in cooldown")
                return
        
        # Send alert to user's endpoint
        alert_payload = {
            'user_id': user_id,
            'incident_name': incident['incident_name'],
            'incident_id': incident['incident_id'],
            'severity_level': incident['severity'],
            'message': incident['message'],
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            response = requests.post(alert_endpoint, json=alert_payload, timeout=10)
            status = "sent" if response.status_code == 200 else "failed"
        except:
            status = "failed"
        
        # Log to event_log
        cur.execute(
            '''INSERT INTO event_log (user_id, incident_name, severity, round_id)
               VALUES (%s, %s, %s, %s)''',
            (user_id, incident['incident_name'], incident['severity'], current_round_id)
        )
        
        # Update last alert info
        cur.execute(
            '''UPDATE users SET last_alert_severity = %s, last_alert_round = %s
               WHERE user_id = %s''',
            (incident['severity'], current_round_id, user_id)
        )
        
        conn.commit()
        
        print(f"\n[ALERT SENT] {datetime.now().isoformat()}")
        print(f"  Incident: {incident['incident_name']}")
        print(f"  Severity: {incident['severity']}")
        print(f"  User: {user_id}")
        print(f"  Message: {incident['message']}")
        print(f"  Endpoint: {alert_endpoint}")
        
    except Exception as e:
        print(f"Error sending alert: {e}")
        conn.rollback()
    finally:
        cur.close()


def run_probing_cycle():
    """Run a single probing cycle for all users"""
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    try:
        # Get all users
        cur.execute('SELECT user_id, probing_frequency_s FROM users')
        users = [dict(row) for row in cur.fetchall()]
        
        if not users:
            print(f"[{datetime.now().isoformat()}] No users registered yet")
            return
        
        # Get or create current round
        round_pk_id, current_round_id = get_current_round(conn)
        next_round_id = current_round_id + 1
        
        cur.execute('INSERT INTO rounds (round_id) VALUES (%s) RETURNING id', (next_round_id,))
        result = cur.fetchone()
        new_round_pk_id = result['id'] if result else round_pk_id
        conn.commit()
        
        print(f"\n[{datetime.now().isoformat()}] === ROUND {next_round_id} ===")
        
        for user in users:
            user_id = user['user_id']
            probing_freq = user['probing_frequency_s']
            
            # Get health endpoints for this user
            cur.execute('SELECT endpoint_url FROM health_endpoints WHERE user_id = %s', (user_id,))
            endpoints = [dict(row) for row in cur.fetchall()]
            
            if not endpoints:
                continue
            
            print(f"\nProbing user {user_id[:8]}... ({len(endpoints)} endpoints)")
            
            # Probe each endpoint
            for endpoint in endpoints:
                endpoint_url = endpoint['endpoint_url']
                latency_ms, response_code, timeout = probe_endpoint(endpoint_url)
                
                # Store data
                store_probe_data(user_id, endpoint_url, new_round_pk_id, latency_ms, response_code, timeout, conn)
                
                status = "TIMEOUT" if timeout else f"{response_code}"
                print(f"  {endpoint_url}: {latency_ms}ms [{status}]")
            
            # Evaluate incidents
            triggered = evaluate_incidents(user_id, conn)
            
            if triggered:
                for incident in triggered:
                    send_alert(user_id, incident, conn)
        
        print(f"\n[{datetime.now().isoformat()}] Round {next_round_id} complete")
        
    except Exception as e:
        print(f"Error in probing cycle: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()


def start_prober(interval=5):
    """
    Start the prober in a loop
    interval: seconds between probing cycles
    """
    print("\n" + "="*60)
    print("PROBER STARTED - Health Endpoint Monitoring")
    print("="*60)
    print(f"Probing interval: {interval} seconds")
    print("="*60 + "\n")
    
    try:
        while True:
            run_probing_cycle()
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[PROBER] Shutting down...")
    except Exception as e:
        print(f"[PROBER] Fatal error: {e}")


if __name__ == '__main__':
    # Default probing interval is 5 seconds
    interval = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    start_prober(interval)
