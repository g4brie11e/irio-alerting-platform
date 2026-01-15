# SUT (System Under Test) Documentation

## Overview

The SUT server simulates a user's service infrastructure for testing the alerting platform. It provides:

1. **Service Discovery Endpoint** - Returns a list of health endpoints
2. **Health Endpoints** - N configurable endpoints that can simulate various behaviors
3. **Alert Endpoint** - Receives alerts from the alerting platform
4. **Admin Controls** - Modify endpoint behavior for testing

## Quick Start

### 1. Start the SUT server

```bash
cd /home/ciesla/Documents/Erasmus/EDI/irio-alerting-platform/src
python3 sut_server.py
```

The server will start on `http://localhost:5001`

### 2. Register the service in the alerting platform

Go to http://localhost:3000 and register a new user with:
- **Service Discovery URL**: `http://localhost:5001/service-discovery`
- **Alert Endpoint**: `http://localhost:5001/alert`
- **Probing Frequency**: 10 seconds
- **Incident Cooldown**: 60 seconds
- **Add some incident specifications** (e.g., high latency, error codes, timeouts)

### 3. Manage endpoints via Admin API

Once registered, you can modify the behavior of health endpoints to trigger incidents.

## API Endpoints

### Service Discovery

**GET** `/service-discovery`
- Returns list of all health endpoint URLs
- Called by alerting platform during user registration

```bash
curl http://localhost:5001/service-discovery
```

Response:
```json
{
  "endpoints": [
    "http://localhost:5001/health/0",
    "http://localhost:5001/health/1",
    "http://localhost:5001/health/2",
    "http://localhost:5001/health/3",
    "http://localhost:5001/health/4"
  ],
  "timestamp": "2026-01-14T12:00:00.123456"
}
```

### Health Endpoints

**GET** `/health/<endpoint_id>`
- Simulates a health check on a specific endpoint
- Can be configured to have delays, return errors, or timeout
- Called continuously by the alerting platform's prober

```bash
curl http://localhost:5001/health/0
```

Response (healthy):
```json
{
  "status": "healthy",
  "endpoint_id": 0,
  "timestamp": "2026-01-14T12:00:00.123456"
}
```

### Alert Endpoint

**POST** `/alert`
- Receives alerts from the alerting platform
- The alerting platform calls this when incidents are detected

```bash
curl -X POST http://localhost:5001/alert \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "abc123",
    "incident_name": "high_latency",
    "severity_level": 2
  }'
```

## Admin Control API

### List all endpoints

**GET** `/admin/endpoints`

```bash
curl http://localhost:5001/admin/endpoints
```

Response:
```json
{
  "endpoints": {
    "0": {
      "id": 0,
      "delay": 0,
      "error_code": 200,
      "timeout": false,
      "enabled": true,
      "created_at": "2026-01-14T12:00:00.123456"
    },
    ...
  },
  "count": 5
}
```

### Create a new endpoint

**POST** `/admin/endpoints`

```bash
curl -X POST http://localhost:5001/admin/endpoints \
  -H "Content-Type: application/json" \
  -d '{
    "delay": 0.5,
    "error_code": 200,
    "timeout": false,
    "enabled": true
  }'
```

### Update endpoint configuration

**PUT** `/admin/endpoints/<endpoint_id>`

Modify an endpoint's behavior:

```bash
# Add a 2-second delay
curl -X PUT http://localhost:5001/admin/endpoints/0 \
  -H "Content-Type: application/json" \
  -d '{"delay": 2.0}'

# Make it return 500 error
curl -X PUT http://localhost:5001/admin/endpoints/0 \
  -H "Content-Type: application/json" \
  -d '{"error_code": 500}'

# Make it timeout
curl -X PUT http://localhost:5001/admin/endpoints/0 \
  -H "Content-Type: application/json" \
  -d '{"timeout": true}'

# Disable the endpoint
curl -X PUT http://localhost:5001/admin/endpoints/0 \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'
```

### Delete an endpoint

**DELETE** `/admin/endpoints/<endpoint_id>`

```bash
curl -X DELETE http://localhost:5001/admin/endpoints/0
```

### Reset all endpoints to healthy state

**POST** `/admin/reset`

```bash
curl -X POST http://localhost:5001/admin/reset
```

## Testing Scenarios

### Scenario 1: Test High Latency Detection

1. Register a user in the alerting platform with:
   - Incident: "high_latency" with latency threshold 1000ms, sample 10, percentile 90
   - Probing frequency: 5 seconds

2. Add delay to endpoints:
```bash
curl -X PUT http://localhost:5001/admin/endpoints/0 -H "Content-Type: application/json" -d '{"delay": 1.5}'
curl -X PUT http://localhost:5001/admin/endpoints/1 -H "Content-Type: application/json" -d '{"delay": 1.5}'
curl -X PUT http://localhost:5001/admin/endpoints/2 -H "Content-Type: application/json" -d '{"delay": 1.5}'
```

3. Wait for the alerting platform to detect the incident and send an alert
4. Watch the logs in both the alerting platform and SUT server

### Scenario 2: Test Error Code Detection

1. Register with an incident that triggers on 5xx errors

2. Make endpoints return errors:
```bash
curl -X PUT http://localhost:5001/admin/endpoints/0 -H "Content-Type: application/json" -d '{"error_code": 503}'
curl -X PUT http://localhost:5001/admin/endpoints/1 -H "Content-Type: application/json" -d '{"error_code": 503}'
```

3. Watch for alerts

### Scenario 3: Test Timeout Detection

1. Register with a timeout incident

2. Trigger timeouts:
```bash
curl -X PUT http://localhost:5001/admin/endpoints/0 -H "Content-Type: application/json" -d '{"timeout": true}'
```

3. The endpoint will not respond (simulating a timeout)

## Configuration

By default, the SUT starts with 5 healthy health endpoints. You can change this by editing the `NUM_ENDPOINTS` variable in `sut_server.py`:

```python
NUM_ENDPOINTS = 5  # Change this number
```

## Notes

- The SUT server runs on port 5001 to avoid conflicts with the alerting platform (port 5000)
- Health check requests timeout after 30 seconds (hardcoded in alerting platform)
- Alerts are logged to stdout with timestamps
- All endpoint configurations are in-memory; they reset when the server restarts
