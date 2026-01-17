#!/bin/bash

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Parse command-line options
CLEAN_RUN=false
GENERATE_DATA=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --clean)
            CLEAN_RUN=true
            shift
            ;;
        --gen)
            GENERATE_DATA=true
            shift
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            echo "Usage: $0 [OPTIONS]"
            echo "  --clean      Clear database and reinitialize (skip data generation)"
            echo "  --gen        Generate sample data"
            exit 1
            ;;
    esac
done

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  IRIO Alerting Platform - Raw Local Setup${NC}"
if [ "$CLEAN_RUN" = true ]; then
    echo -e "${BLUE}  (Clean Run - Database will be purged)${NC}"
fi
echo -e "${BLUE}========================================${NC}\n"

# Check if .env exists
if [ ! -f "backend/.env" ]; then
    echo -e "${RED}✗ Error: backend/.env file not found${NC}"
    echo -e "${YELLOW}  Please create backend/.env from backend/.env.example${NC}"
    exit 1
fi

# Don't buffer log output
export PYTHONUNBUFFERED=1

# Step 1: Start Pub/Sub Emulator
echo -e "${GREEN}[1/7]${NC} Starting Pub/Sub emulator..."
cd backend/utils
python3 manage_pubsub.py start
if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Failed to start Pub/Sub emulator${NC}"
    exit 1
fi
cd ../..

# Step 2: Initialize/Clear Database
if [ "$CLEAN_RUN" = true ]; then
    echo -e "\n${GREEN}[2/7]${NC} Clearing database (clean run)..."
    cd backend/utils
    python3 purge_db.py
    if [ $? -ne 0 ]; then
        echo -e "${RED}✗ Failed to purge database${NC}"
        exit 1
    fi
    python3 init_db.py
    if [ $? -ne 0 ]; then
        echo -e "${RED}✗ Failed to initialize database${NC}"
        exit 1
    fi
    cd ../..
else
    echo -e "\n${GREEN}[2/7]${NC} Initializing database..."
    cd backend/utils
    python3 init_db.py
    if [ $? -ne 0 ]; then
        echo -e "${RED}✗ Failed to initialize database${NC}"
        exit 1
    fi
    cd ../..
fi

# Step 3: Generate Sample Data (only if --gen flag is used)
if [ "$GENERATE_DATA" = true ]; then
    read -p "$(echo -e ${YELLOW}Generate sample data? [y/N]: ${NC})" -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${GREEN}[3/7]${NC} Generating sample data..."
        cd backend/utils
        python3 generate_sample_data.py
        cd ../..
    else
        echo -e "${YELLOW}[3/7]${NC} Skipping sample data generation"
    fi
else
    echo -e "${YELLOW}[3/7]${NC} Skipping sample data generation${NC}"
fi

# Create logs directory
mkdir -p logs

# Step 4: Start Web Server
echo -e "\n${GREEN}[4/7]${NC} Starting Web Server (Flask)..."
cd backend/web-server
python3 app.py > ../../logs/web-server.log 2>&1 &
WEB_PID=$!
echo -e "  ${BLUE}→${NC} Web Server PID: $WEB_PID (http://localhost:5000)"
cd ../..

sleep 2

# Step 5: Start Scheduler
echo -e "\n${GREEN}[5/7]${NC} Starting Local Scheduler..."
cd backend/utils
python3 scheduler_local.py --interval 1 > ../../logs/scheduler.log 2>&1 &
SCHEDULER_PID=$!
echo -e "  ${BLUE}→${NC} Scheduler PID: $SCHEDULER_PID"
cd ../..

sleep 2

# Step 6: Start Selector
echo -e "\n${GREEN}[6/7]${NC} Starting Selector (Async)..."
cd backend/selector
python3 selector_async.py --subscription selector-sub > ../../logs/selector.log 2>&1 &
SELECTOR_PID=$!
echo -e "  ${BLUE}→${NC} Selector PID: $SELECTOR_PID"
cd ../..

sleep 2

# Step 7: Start Prober
echo -e "\n${GREEN}[7/7]${NC} Starting Prober (Async)..."
cd backend/prober
python3 prober_async.py --subscription prober-sub > ../../logs/prober.log 2>&1 &
PROBER_PID=$!
echo -e "  ${BLUE}→${NC} Prober PID: $PROBER_PID"
cd ../..

sleep 2

# Step 8: Start Alerter
echo -e "\n${GREEN}[8/8]${NC} Starting Alerter (Async)..."
cd backend/alerter
python3 alerter_async.py --subscription alerter-sub > ../../logs/alerter.log 2>&1 &
ALERTER_PID=$!
echo -e "  ${BLUE}→${NC} Alerter PID: $ALERTER_PID"
cd ../..

sleep 2

# Summary
echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}✓ System Started Successfully!${NC}"
echo -e "${BLUE}========================================${NC}\n"

echo -e "${YELLOW}Running Components:${NC}"
echo -e "  • Web Server:  http://localhost:5000 (PID: $WEB_PID)"
echo -e "  • Scheduler:   Publishing ticks every 1s (PID: $SCHEDULER_PID)"
echo -e "  • Selector:    Scheduling probes (PID: $SELECTOR_PID)"
echo -e "  • Prober:      Executing probes (PID: $PROBER_PID)"
echo -e "  • Alerter:     Processing alerts (PID: $ALERTER_PID)"

echo -e "\n${YELLOW}Logs:${NC}"
echo -e "  • Web Server:  logs/web-server.log"
echo -e "  • Scheduler:   logs/scheduler.log"
echo -e "  • Selector:    logs/selector.log"
echo -e "  • Prober:      logs/prober.log"
echo -e "  • Alerter:     logs/alerter.log"

echo -e "\n${YELLOW}Useful Commands:${NC}"
echo -e "  • View logs:   tail -f logs/*.log"
echo -e "  • Stop all:    ./stop_system_raw.sh"
echo -e "  • Frontend:    cd frontend && npm start"

# Save PIDs for cleanup
echo "$WEB_PID" > logs/web-server.pid
echo "$SCHEDULER_PID" > logs/scheduler.pid
echo "$SELECTOR_PID" > logs/selector.pid
echo "$PROBER_PID" > logs/prober.pid
echo "$ALERTER_PID" > logs/alerter.pid

echo -e "\n${GREEN}Press Ctrl+C to stop all services${NC}\n"

# Wait for interrupt
trap "echo -e '\n${YELLOW}Stopping all services...${NC}'; ./stop_system_raw.sh; exit 0" INT
wait