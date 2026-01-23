#!/bin/bash
# End-to-End Test Script for Alerting Platform
# Steps:
# Start platform with --clean flag
# Add users with incidents
# Introduce incidents
# Shut down platform

set -e

# Assumption: the script is called from its location.
if [[ "$PWD" != *"/irio-alerting-platform" ]]; then
    echo "Error: the script must be called from the */irio-alerting-platform directory" 
    exit 1
fi

# Configuration
SUT_URL="http://localhost:5001"
API_URL="http://localhost:5000"
WEB_URL="http://localhost:3000"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test data
USER_CONFIG='{
  "serviceDiscoveryUrl": "http://localhost:5001/service-discovery",
  "alertEndpoint": "http://localhost:5001/alert",
  "probingFrequency": 3,
  "incidentCooldown": 12,
  "timeoutThreshold": 10,
  "incidentSpecs": [
    {
      "name": "High Latency",
      "severity": 2,
      "incidentType": "latency",
      "minAffectedInstances": 1,
      "sampleSize": 3,
      "percent": 50,
      "latencyThreshold": 1000
    },
    {
      "name": "Service Errors",
      "severity": 3,
      "incidentType": "bad_codes",
      "minAffectedInstances": 1,
      "sampleSize": 3,
      "percent": 50,
      "badResponseCodes": "500,503"
    }
  ]
}'

function log() {
    echo -e "${BLUE}[$(date +'%H:%M:%S')] $1${NC}"
}

function success() {
    echo -e "${GREEN}✓ $1${NC}"
}

function error() {
    echo -e "${RED}✗ $1${NC}"
}

function warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

function wait_for_service() {
    local url=$1
    local service_name=$2
    local max_attempts=30
    local attempt=1

    log "Waiting for $service_name to be ready..."

    while [ $attempt -le $max_attempts ]; do
        if curl -s "$url" > /dev/null 2>&1; then
            success "$service_name is ready"
            return 0
        fi
        echo -n "."
        sleep 2
        ((attempt++))
    done

    error "$service_name failed to start after $max_attempts attempts"
    return 1
}

function step_a_start_platform() {
    log " STEP : Starting platform with --clean flag "

    cd src

    # Start platform with clean flag
    log "Starting platform with --clean flag"
    ./run_system_docker.sh --clean

    # Wait for services to be ready
    wait_for_service "$API_URL/health" "Backend API"
    wait_for_service "$WEB_URL" "Frontend"

    success "Platform started successfully"

    cd ..
}

function step_b_add_users() {
    log " STEP : Adding users with incidents "

    # Start SUT server first
    log "Starting SUT server"
    
    cd src/backend

    PYTHONUNBUFFERED=1 nohup python3 ../sut/sut_server.py > ../logs/sut.log 2>&1 &
    SUT_PID=$!
    echo $SUT_PID > ../.sut.pid
    
    wait_for_service "$SUT_URL/health" "SUT Server"

    # Register user via API
    log "Registering user with incident specifications"
    RESPONSE=$(curl -s -X POST "$API_URL/api/register" \
        -H "Content-Type: application/json" \
        -d "$USER_CONFIG")

    USER_ID=$(echo $RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['userId'])")

    if [ -z "$USER_ID" ]; then
        error "Failed to register user"
        echo "Response: $RESPONSE"
        return 1
    fi

    success "User registered successfully with ID: $USER_ID"
    echo "$USER_ID" > .test_user_id

    log "User config:"
    log "$USER_CONFIG"

    cd ../..
}

function step_introduce_incidents() {
    log " STEP : Introducing incidents"

    # Wait for some probing rounds to establish baseline
    log "Waiting for baseline probing data (15 seconds)"
    sleep 15

    # Introduce high latency on endpoint 0
    log "Introducing high latency (2 seconds) on endpoint 0"
    curl -s -X PUT "$SUT_URL/admin/endpoints/0" \
        -H "Content-Type: application/json" \
        -d '{"delay": 2.0}' > /dev/null

    success "High latency introduced"

    log "Waiting for incident to take place..."
    sleep 12

    # Check if latency incident occured
    alert_no=$(cat src/logs/sut.log | grep "\[ALERT RECEIVED\]" | wc -l)
    latency_no=$(cat src/logs/sut.log | grep "Incident: High Latency" | wc -l)
    if [[ $alert_no != 1 ]]; then
        error "Incorrect number of total received alerts. Expected: 1, Received: $alert_no"
    elif [[ $latency_no != 1 ]]; then
        error "Expected to receive latency alert but received another"
    else
        success "Successfully received alert"
    fi

    # Wait a bit then introduce service errors
    log "Introducing service errors (503) on endpoint 1"
    curl -s -X PUT "$SUT_URL/admin/endpoints/1" \
        -H "Content-Type: application/json" \
        -d '{"error_code": 503}' > /dev/null

    success "Service error introduced"

    log "Waiting for incident to take place..."
    sleep 10

    # Check if bad-codes incident occured
    alert_no=$(cat src/logs/sut.log | grep "\[ALERT RECEIVED\]" | wc -l)
    bad_codes_no=$(cat src/logs/sut.log | grep "Incident: Service Errors" | wc -l)
    if [[ $alert_no != 2 ]]; then
        error "Incorrect number of total received alerts. Expected: 2, Received: $alert_no"
    elif [[ $bad_codes_no != 1 ]]; then
        error "Expected to receive bad codes alert but received another"
    else
        success "Successfully received alert"
    fi

    # Phase out service error and wait for cooldown
    log "Phasing out service errors on endpoint 1"
    curl -s -X PUT "$SUT_URL/admin/endpoints/1" \
        -H "Content-Type: application/json" \
        -d '{"error_code": 200}' > /dev/null
    
    success "Service errors phased out"

    log "Waiting for cooldown..."
    sleep 16

    # Check if previous incident came back
    alert_no=$(cat src/logs/sut.log | grep "\[ALERT RECEIVED\]" | wc -l)
    latency_no=$(cat src/logs/sut.log | grep "Incident: High Latency" | wc -l)
    if [[ $alert_no != 3 ]]; then
        error "Incorrect number of total received alerts. Expected: 3, Received: $alert_no"
    elif [[ $latency_no != 2 ]]; then
        error "Expected to receive latency alert but received another"
    else
        success "Successfully received alert"
    fi

    success "Previous incident received after cooldown"
}

function step_shutdown_platform() {
    log "STEP : Shutting down platform"

    cd src

    # Stop SUT server
    if [ -f .sut.pid ]; then
        SUT_PID=$(cat .sut.pid)
        if kill -0 "$SUT_PID" 2>/dev/null; then
            log "Stopping SUT server"
            kill "$SUT_PID" || true
        fi
        rm -f .sut.pid
    fi

    # Stop platform
    log "Stopping alerting platform"
    ./stop_system_docker.sh --full

    success "Platform shut down successfully"

    cd ..
}

function cleanup() {
    log "Dumping platform logs to src/logs/docker-logs.log"
    cd src
    docker-compose logs >logs/docker-logs.log
    cd ..

    step_shutdown_platform
    echo

    log "Cleaning up test artifacts"
    cd src/backend
    rm -f .test_user_id
    cd ../..
    success "Cleanup completed"
}

function main() {
    log "Starting End-to-End Test Suite for Alerting Platform"
    echo

    # Trap to ensure cleanup on exit
    trap cleanup EXIT

    # Run all steps
    step_a_start_platform
    echo

    step_b_add_users
    echo

    step_introduce_incidents
    echo

    log "End-to-End Test Suite completed!"
}

# Run main function
main "$@"