#!/bin/bash

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}Stopping IRIO Alerting Platform (from Raw Local Setup)...${NC}\n"

# Function to kill process if PID file exists
kill_service() {
    local service_name=$1
    local pid_file="logs/${service_name}.pid"
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if ps -p $pid > /dev/null 2>&1; then
            echo -e "${YELLOW}Stopping ${service_name} (PID: $pid)...${NC}"
            kill $pid
            sleep 1
            # Force kill if still running
            if ps -p $pid > /dev/null 2>&1; then
                kill -9 $pid
            fi
            echo -e "${GREEN}✓ ${service_name} stopped${NC}"
        else
            echo -e "${YELLOW}${service_name} not running${NC}"
        fi
        rm "$pid_file"
    fi
}

# Stop all services
kill_service "web-server"
kill_service "scheduler"
kill_service "selector"
kill_service "prober"
kill_service "alerter"

# Stop Pub/Sub emulator
echo -e "\n${YELLOW}Stopping Pub/Sub emulator...${NC}"
cd backend/utils
python3 manage_pubsub.py stop
cd ../..

echo -e "\n${GREEN}✓ All services stopped${NC}\n"