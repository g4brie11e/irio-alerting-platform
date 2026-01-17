import os
import sys

# Add parent directory to path so we can import from sibling 'share' module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
import uuid
import requests
from dotenv import load_dotenv
from os.path import join, dirname
from share.db_handlers import get_db, evaluate_incidents

dotenv_path = join(dirname(__file__), '../.env')
load_dotenv(dotenv_path)

app = Flask(__name__)
CORS(app)

# Configuration constants
MAX_TIMEOUT_S = 60  # Maximum timeout threshold allowed (in seconds)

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
    
    # Validate timeout threshold
    if timeout_threshold > MAX_TIMEOUT_S:
        return jsonify({'error': f'Timeout threshold cannot exceed {MAX_TIMEOUT_S} seconds'}), 400
    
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

@app.route('/api/user/<user_id>/health', methods=['GET'])
def get_user_health(user_id):
    """Evaluate and return the current health status for a user"""
    try:
        print('evaluating incidents...')
        try:
            triggered_incidents = evaluate_incidents(user_id)
        except Exception as e:
            print(f'errorrrrr! {e}')
        print('evaluated!')
        if not triggered_incidents:
            return jsonify({
                'healthy': True,
                'incidents': []
            }), 200
        
        # Find the highest severity level
        max_severity = max(inc['severity'] for inc in triggered_incidents)
        most_severe_incidents = [inc for inc in triggered_incidents if inc['severity'] == max_severity]
        print('unhealthy...')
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
