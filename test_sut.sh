#!/bin/bash
# Test helper script for SUT server
# Usage: ./test_sut.sh [command]

#cehck the function "usage" to know the routs and what are the key words to use

set -e

BASE_URL="http://localhost:5001"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No 

function usage() {
    cat << EOF
${BLUE}SUT Test Helper Script${NC}

Usage: ./test_sut.sh [command]

Commands:
  check              Check if SUT server is running
  list               List all endpoints and their config
  discovery          Get service discovery response
  high-latency       Trigger 2s delay on all endpoints
  errors             Trigger 503 errors on all endpoints
  timeouts           Trigger timeouts on all endpoints
  reset              Reset all endpoints to healthy state ONLY after an timeout
  test-endpoint ID   Test a specific endpoint (e.g., test-endpoint 0)
  help               Show this help message

Examples:
  ./test_sut.sh check
  ./test_sut.sh high-latency
  ./test_sut.sh test-endpoint 0

EOF
}

function print_header() {
    echo -e "${BLUE}=== $1 ===${NC}"
}

function print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

function print_error() {
    echo -e "${RED}✗ $1${NC}"
}


function check_server() {
    if ! curl -s "$BASE_URL/health" > /dev/null 2>&1; then
        print_error "SUT server not running. Start it with: python3 sut_server.py"
        exit 1
    fi
    print_success "SUT server is running"
}

function list_endpoints() {
    print_header "Listing all endpoints"
    curl -s "$BASE_URL/admin/endpoints" | python3 -m json.tool
}


function get_discovery() {
    print_header "Service Discovery"
    curl -s "$BASE_URL/service-discovery" | python3 -m json.tool
}

function high_latency() {
    print_header "Triggering high latency (2 second delay) on all endpoints"
    
    # Get all endpoint IDs
    endpoints=$(curl -s "$BASE_URL/admin/endpoints" | python3 -c "import sys, json; data = json.load(sys.stdin); print(' '.join(str(k) for k in data['endpoints'].keys()))")
    
    for id in $endpoints; do
        curl -s -X PUT "$BASE_URL/admin/endpoints/$id" \
            -H "Content-Type: application/json" \
            -d '{"delay": 2.0}' > /dev/null
        print_success "Endpoint $id: 2 second delay"
    done
}

function trigger_errors() {
    print_header "Triggering 503 Service Unavailable on all endpoints"
    
    endpoints=$(curl -s "$BASE_URL/admin/endpoints" | python3 -c "import sys, json; data = json.load(sys.stdin); print(' '.join(str(k) for k in data['endpoints'].keys()))")
    
    for id in $endpoints; do
        curl -s -X PUT "$BASE_URL/admin/endpoints/$id" \
            -H "Content-Type: application/json" \
            -d '{"error_code": 503}' > /dev/null
        print_success "Endpoint $id: 503 error"
    done
}

function trigger_timeouts() {
    print_header "Triggering timeouts on all endpoints"
    
    endpoints=$(curl -s "$BASE_URL/admin/endpoints" | python3 -c "import sys, json; data = json.load(sys.stdin); print(' '.join(str(k) for k in data['endpoints'].keys()))")
    
    for id in $endpoints; do
        curl -s -X PUT "$BASE_URL/admin/endpoints/$id" \
            -H "Content-Type: application/json" \
            -d '{"timeout": true}' > /dev/null
        print_success "Endpoint $id: timeout"
    done
}

function reset() {
    print_header "Resetting all endpoints to healthy state"
    curl -s -X POST "$BASE_URL/admin/reset" | python3 -m json.tool
}

function test_endpoint() {
    local id=$1
    if [ -z "$id" ]; then
        print_error "Usage: $0 test-endpoint <endpoint_id>"
        exit 1
    fi
    
    print_header "Testing endpoint $id"
    curl -s "$BASE_URL/health/$id" | python3 -m json.tool
}

# Main
case "${1:-help}" in
    check)
        check_server
        ;;
    list)
        check_server
        list_endpoints
        ;;
    discovery)
        check_server
        get_discovery
        ;;
    high-latency)
        check_server
        high_latency
        ;;
    errors)
        check_server
        trigger_errors
        ;;
    timeouts)
        check_server
        trigger_timeouts
        ;;
    reset)
        check_server
        reset
        ;;
    test-endpoint)
        check_server
        test_endpoint "$2"
        ;;
    help)
        usage
        ;;
    *)
        usage
        exit 1
        ;;
esac
