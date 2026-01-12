import os
import sys
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
import uuid
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
CORS(app)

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

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/api/register', methods=['POST'])
def register():
    """Register a new user with the platform"""
    data = request.get_json()
    
    service_discovery_url = data.get('serviceDiscoveryUrl')
    alert_endpoint = data.get('alertEndpoint')
    incident_specs = data.get('incidentSpecs')
    probing_frequency = data.get('probingFrequency')
    incident_cooldown = data.get('incidentCooldown')
    timeout_threshold = data.get('timeoutThreshold', 30)
    
    try:
        # Perform service discovery
        response = requests.get(service_discovery_url, timeout=10)
        if response.status_code != 200:
            return jsonify({'error': 'Service discovery failed'}), 400
        
        health_endpoints = response.json().get('endpoints', [])
        if not health_endpoints:
            return jsonify({'error': 'No health endpoints found'}), 400
        
        # Generate user ID
        user_id = str(uuid.uuid4())
        
        # Insert into database
        conn = get_db()
        cur = conn.cursor()
        
        # Insert user
        cur.execute(
            '''INSERT INTO users (user_id, alert_endpoint, service_discovery_endpoint, 
                                  probing_frequency_s, incident_cooldown_s, timeout_threshold_s,
                                  last_alert_severity, last_alert_round)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)''',
            (user_id, alert_endpoint, service_discovery_url, probing_frequency, incident_cooldown, 
             timeout_threshold, -1, 0)
        )
        
        # Insert incident specs (validated per incident type)
        for incident in incident_specs:
            inc_type = incident.get('incidentType')
            if inc_type not in ('latency', 'bad_codes', 'timeout'):
                return jsonify({'error': f"Invalid incidentType for incident {incident.get('name')}"}), 400

            # Ensure only relevant fields are present per type
            percent = incident.get('percent')
            if percent is None:
                return jsonify({'error': f"Incident '{incident.get('name')}' missing percent field"}), 400
            
            if inc_type == 'latency':
                if incident.get('latencyThreshold') is None:
                    return jsonify({'error': f"Latency incident '{incident.get('name')}' missing latencyThreshold"}), 400
            elif inc_type == 'bad_codes':
                if not incident.get('badResponseCodes'):
                    return jsonify({'error': f"Bad codes incident '{incident.get('name')}' missing badResponseCodes"}), 400

            cur.execute(
                '''INSERT INTO incidents (user_id, name, severity, min_affected_instances,
                                         incident_type, sample_size, percent, latency_threshold_ms,
                                         bad_response_codes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)''',
                (
                    user_id,
                    incident.get('name'),
                    incident.get('severity'),
                    incident.get('minAffectedInstances'),
                    inc_type,
                    incident.get('sampleSize', 5),
                    percent,
                    incident.get('latencyThreshold'),
                    incident.get('badResponseCodes'),
                )
            )
        
        # Insert health endpoints
        for endpoint in health_endpoints:
            cur.execute(
                '''INSERT INTO health_endpoints (user_id, endpoint_url)
                   VALUES (%s, %s)''',
                (user_id, endpoint)
            )
        
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({'userId': user_id}), 201
    
    except requests.RequestException as e:
        return jsonify({'error': f'Service discovery failed: {str(e)}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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
        
        # Get incident specs
        cur.execute('SELECT * FROM incidents WHERE user_id = %s', (user_id,))
        incidents = [dict(row) for row in cur.fetchall()]
        
        if not incidents:
            return []
        
        # Get all timeseries data
        cur.execute('''
            SELECT endpoint_url, latency_ms, response_code, timeout, round_id
            FROM timeseries
            WHERE user_id = %s
            ORDER BY round_id DESC
        ''', (user_id,))
        
        timeseries = [dict(row) for row in cur.fetchall()]
        cur.close()
        
        if not timeseries:
            return []
        
        # Get all unique rounds sorted descending
        all_rounds = sorted(list(set(ts['round_id'] for ts in timeseries)), reverse=True)
        
        triggered_incidents = []
        
        # Check each incident specification
        for incident in incidents:
            triggered = False
            
            # Get the last N rounds based on sample_size
            sample_size = incident['sample_size'] or 5
            relevant_rounds = all_rounds[:sample_size]
            sample_data = [ts for ts in timeseries if ts['round_id'] in relevant_rounds]
            
            if incident['incident_type'] == 'latency':
                # Check latency percentile across sample
                latencies = sorted([d['latency_ms'] for d in sample_data if not d['timeout']])
                
                if len(latencies) >= incident['min_affected_instances']:
                    percentile_index = int((incident['percent'] / 100.0) * len(latencies)) - 1
                    percentile_index = max(0, percentile_index)
                    percentile_value = latencies[percentile_index]
                    if percentile_value > incident['latency_threshold_ms']:
                        triggered = True
            
            elif incident['incident_type'] == 'bad_codes':
                # Check bad response codes percentage across sample
                bad_codes = [int(c.strip()) for c in incident['bad_response_codes'].split(',')] if incident['bad_response_codes'] else []
                bad_count = sum(1 for d in sample_data if not d['timeout'] and d['response_code'] in bad_codes)
                total_count = sum(1 for d in sample_data if not d['timeout'])
                
                if total_count > 0:
                    bad_percent = (bad_count / total_count) * 100
                    if bad_percent >= incident['percent'] and bad_count >= incident['min_affected_instances']:
                        triggered = True
            
            elif incident['incident_type'] == 'timeout':
                # Check timeout percentage across sample
                timeout_count = sum(1 for d in sample_data if d['timeout'])
                total_count = len(sample_data)
                
                if total_count > 0:
                    timeout_percent = (timeout_count / total_count) * 100
                    if timeout_percent >= incident['percent'] and timeout_count >= incident['min_affected_instances']:
                        triggered = True
            
            if triggered:
                triggered_incidents.append(incident)
        
        return triggered_incidents
    
    finally:
        if should_close and conn:
            conn.close()

@app.route('/api/user/<user_id>/health', methods=['GET'])
def get_user_health(user_id):
    """Evaluate and return the current health status for a user"""
    try:
        triggered_incidents = evaluate_incidents(user_id)
        
        if not triggered_incidents:
            return jsonify({
                'healthy': True,
                'incidents': []
            }), 200
        
        # Find the highest severity level
        max_severity = max(inc['severity'] for inc in triggered_incidents)
        most_severe_incidents = [inc for inc in triggered_incidents if inc['severity'] == max_severity]
        
        return jsonify({
            'healthy': False,
            'incidents': most_severe_incidents
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/<user_id>', methods=['GET'])
def get_user(user_id):
    """Get user profile and current status"""
    try:
        conn = get_db()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Get user
        cur.execute('SELECT * FROM users WHERE user_id = %s', (user_id,))
        user = cur.fetchone()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get health endpoints
        cur.execute('SELECT endpoint_url FROM health_endpoints WHERE user_id = %s', (user_id,))
        endpoints = [row['endpoint_url'] for row in cur.fetchall()]
        
        # Get incident specs
        cur.execute('SELECT * FROM incidents WHERE user_id = %s', (user_id,))
        incidents = [dict(row) for row in cur.fetchall()]
        
        # Get all timeseries data
        cur.execute('''
            SELECT endpoint_url, latency_ms, response_code, timeout, round_id
            FROM timeseries
            WHERE user_id = %s
            ORDER BY round_id DESC, endpoint_url
        ''', (user_id,))
        
        timeseries_data = [dict(row) for row in cur.fetchall()]
        
        cur.close()
        conn.close()
        
        # Remove internal fields from user dict
        user_dict = dict(user)
        user_dict.pop('last_alert_severity', None)
        user_dict.pop('last_alert_round', None)
        
        return jsonify({
            'user': user_dict,
            'endpoints': endpoints,
            'incidents': incidents,
            'timeseries': timeseries_data
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/<user_id>', methods=['DELETE'])
def delete_user(user_id):
    """Remove a user from the platform"""
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Delete from all tables in correct order (respecting foreign keys)
        cur.execute('DELETE FROM timeseries WHERE user_id = %s', (user_id,))
        cur.execute('DELETE FROM incidents WHERE user_id = %s', (user_id,))
        cur.execute('DELETE FROM health_endpoints WHERE user_id = %s', (user_id,))
        cur.execute('DELETE FROM event_log WHERE user_id = %s', (user_id,))
        cur.execute('DELETE FROM users WHERE user_id = %s', (user_id,))
        
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({'message': 'User deleted successfully'}), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
