"""
SUT (System Under Test) - Mock service for testing the alerting platform

This server simulates a user's service with:
- Service discovery endpoint: Returns list of health endpoints
- N configurable health endpoints: Can be modified to simulate failures
- Control endpoints: Modify behavior of health endpoints
"""

from flask import Flask, jsonify, request
import time
import threading
from datetime import datetime

app = Flask(__name__)

# Configuration for each health endpoint
# Key: endpoint_id, Value: {delay, error_code, timeout, enabled}
ENDPOINTS = {}
NEXT_ENDPOINT_ID = 0
LOCK = threading.Lock()


def create_endpoint(endpoint_id=None, delay=0, error_code=200, timeout=False, enabled=True):
    """Create or update an endpoint configuration"""
    global NEXT_ENDPOINT_ID
    
    if endpoint_id is None:
        endpoint_id = NEXT_ENDPOINT_ID
        NEXT_ENDPOINT_ID += 1
    
    ENDPOINTS[endpoint_id] = {
        'id': endpoint_id,
        'delay': delay,
        'error_code': error_code,
        'timeout': timeout,
        'enabled': enabled,
        'created_at': datetime.now().isoformat()
    }
    return endpoint_id


# Initialize with N health endpoints
NUM_ENDPOINTS = 5
for i in range(NUM_ENDPOINTS):
    create_endpoint()


@app.route('/service-discovery', methods=['GET'])
def service_discovery():
    """
    Service discovery endpoint - returns list of health endpoint URLs
    This is what the alerting platform calls to discover endpoints to monitor
    """
    endpoints = []
    for endpoint_id in ENDPOINTS.keys():
        endpoints.append(f"http://localhost:5001/health/{endpoint_id}")
    
    return jsonify({
        'endpoints': endpoints,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/health/<int:endpoint_id>', methods=['GET'])
def health_check(endpoint_id):
    """
    Health endpoint - simulates a service health check
    Can be configured to have delays, return errors, or timeout
    """
    if endpoint_id not in ENDPOINTS:
        return jsonify({'error': 'Endpoint not found'}), 404
    
    config = ENDPOINTS[endpoint_id]
    
    # Simulate timeout
    if config['timeout']:
        # Don't respond (client will timeout after 30s)
        time.sleep(31)
        return jsonify({'error': 'Timeout'}), 500
    
    # Simulate delay
    if config['delay'] > 0:
        time.sleep(config['delay'])
    
    # Return configured error code or 200
    if config['error_code'] != 200:
        return jsonify({
            'status': 'unhealthy',
            'message': f'Service error: {config["error_code"]}'
        }), config['error_code']
    
    # Healthy response
    return jsonify({
        'status': 'healthy',
        'endpoint_id': endpoint_id,
        'timestamp': datetime.now().isoformat()
    }), 200


@app.route('/alert', methods=['POST'])
def receive_alert():
    """
    Alert endpoint - receives alerts from the alerting platform
    This is where the platform sends alerts
    """
    alert_data = request.get_json()
    print(f"\n[ALERT RECEIVED] {datetime.now().isoformat()}")
    print(f"  Incident: {alert_data.get('incident_name')}")
    print(f"  Severity: {alert_data.get('severity')}")
    print(f"  Timestamp: {alert_data.get('timestamp')}")
    
    return jsonify({
        'status': 'alert_received',
        'timestamp': datetime.now().isoformat()
    }), 200


# === CONTROL ENDPOINTS - for modifying behavior ===

@app.route('/admin/endpoints', methods=['GET'])
def list_endpoints():
    """List all endpoints and their configurations"""
    return jsonify({
        'endpoints': ENDPOINTS,
        'count': len(ENDPOINTS)
    })


@app.route('/admin/endpoints', methods=['POST'])
def create_new_endpoint():
    """Create a new health endpoint"""
    data = request.get_json() or {}
    
    endpoint_id = create_endpoint(
        delay=data.get('delay', 0),
        error_code=data.get('error_code', 200),
        timeout=data.get('timeout', False),
        enabled=data.get('enabled', True)
    )
    
    return jsonify({
        'message': 'Endpoint created',
        'endpoint_id': endpoint_id,
        'endpoint_url': f"http://localhost:5001/health/{endpoint_id}"
    }), 201


@app.route('/admin/endpoints/<int:endpoint_id>', methods=['PUT'])
def update_endpoint(endpoint_id):
    """Update an endpoint's configuration"""
    if endpoint_id not in ENDPOINTS:
        return jsonify({'error': 'Endpoint not found'}), 404
    
    data = request.get_json()
    
    # Update configuration
    if 'delay' in data:
        ENDPOINTS[endpoint_id]['delay'] = float(data['delay'])
    if 'error_code' in data:
        ENDPOINTS[endpoint_id]['error_code'] = int(data['error_code'])
    if 'timeout' in data:
        ENDPOINTS[endpoint_id]['timeout'] = bool(data['timeout'])
    if 'enabled' in data:
        ENDPOINTS[endpoint_id]['enabled'] = bool(data['enabled'])
    
    return jsonify({
        'message': 'Endpoint updated',
        'endpoint': ENDPOINTS[endpoint_id]
    })


@app.route('/admin/endpoints/<int:endpoint_id>', methods=['DELETE'])
def delete_endpoint(endpoint_id):
    """Delete an endpoint"""
    if endpoint_id not in ENDPOINTS:
        return jsonify({'error': 'Endpoint not found'}), 404
    
    del ENDPOINTS[endpoint_id]
    return jsonify({'message': 'Endpoint deleted'})


@app.route('/admin/reset', methods=['POST'])
def reset_all():
    """Reset all endpoints to healthy state"""
    global NEXT_ENDPOINT_ID
    
    ENDPOINTS.clear()
    NEXT_ENDPOINT_ID = 0
    for i in range(NUM_ENDPOINTS):
        create_endpoint()
    
    return jsonify({
        'message': 'All endpoints reset',
        'count': len(ENDPOINTS)
    })


@app.route('/health', methods=['GET'])
def sut_health():
    """SUT server health check"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat()
    })


if __name__ == '__main__':
    print("\n" + "="*60)
    print("SUT SERVER STARTED - System Under Test")
    print("="*60)
    print(f"\nService Discovery: http://localhost:5001/service-discovery")
    print(f"Health Endpoints: http://localhost:5001/health/0 ... /health/{NUM_ENDPOINTS-1}")
    print(f"Alert Endpoint: http://localhost:5001/alert")
    print("\nAdmin Endpoints:")
    print(f"  GET    http://localhost:5001/admin/endpoints - List all endpoints")
    print(f"  POST   http://localhost:5001/admin/endpoints - Create new endpoint")
    print(f"  PUT    http://localhost:5001/admin/endpoints/<id> - Update endpoint")
    print(f"  DELETE http://localhost:5001/admin/endpoints/<id> - Delete endpoint")
    print(f"  POST   http://localhost:5001/admin/reset - Reset all endpoints")
    print("\n" + "="*60 + "\n")
    
    app.run(host='localhost', port=5001, debug=False)
