#!/bin/bash
set -e

echo "🚀 Starting Alerting Platform (Docker)"

# Change to src directory
cd "$(dirname "$0")"

# Check if --clean flag is provided
CLEAN_MODE=false
if [[ "$1" == "--clean" ]]; then
    CLEAN_MODE=true
    echo "⚠️  Clean mode enabled - will drop tables and recreate topics"
fi

# Step 1: Start Pub/Sub emulator if not already running
echo "📡 Checking Pub/Sub emulator..."
if ! pgrep -f "pubsub-emulator" > /dev/null; then
    echo "  Starting Pub/Sub emulator..."
    cd backend/utils
    python3 manage_pubsub.py start
    cd ../..
    sleep 2
else
    echo "  ✓ Pub/Sub emulator already running"
fi

# Step 2: Recreate topics if clean mode, otherwise just ensure they exist
if [[ "$CLEAN_MODE" == true ]]; then
    echo "🔄 Recreating Pub/Sub topics..."
    cd backend/utils
    python3 manage_pubsub.py recreate
    cd ../..
else
    echo "✓ Using existing Pub/Sub topics"
fi

# Step 3: Initialize/clean database
if [[ "$CLEAN_MODE" == true ]]; then
    echo "🗑️  Purging database..."
    cd backend/utils
    python3 purge_db.py
    cd ../..
fi

echo "🗄️  Initializing database tables..."
cd backend/utils
python3 init_db.py
cd ../..

# Step 4: Start scheduler (publishes tick messages)
echo "⏱️  Starting scheduler..."
mkdir -p logs
cd backend/utils
PYTHONUNBUFFERED=1 nohup python3 scheduler_local.py --interval 1 > ../../logs/scheduler.log 2>&1 &
echo $! > ../../.scheduler.pid
cd ../..

# Step 5: Start Docker containers
echo "🐳 Starting Docker containers..."
docker-compose up -d --scale prober=3 --scale alerter=2

# Wait for services to be healthy
echo "⏳ Waiting for services to become healthy..."
sleep 5

# Show status
echo ""
echo "📊 Container status:"
docker-compose ps

echo ""
echo "✅ Alerting Platform is running!"
echo ""
echo "🌐 Web UI: http://localhost:5000"
echo "📋 View logs: docker-compose logs -f"
echo "🛑 Stop system: ./stop_system_docker.sh"

# Step 6: Start Frontend (React dev server)
echo "🖥️  Starting frontend (React dev server)..."

# Avoid duplicate starts if already running
if [[ -f .frontend.pid ]]; then
    FE_PID=$(cat .frontend.pid)
    if kill -0 "$FE_PID" 2>/dev/null; then
        echo "   ✓ Frontend already running (pid $FE_PID)"
    else
        rm -f .frontend.pid
    fi
fi

if [[ ! -f .frontend.pid ]]; then
    mkdir -p logs
    pushd frontend >/dev/null
    # Prevent auto-opening browser
    # Start in its own session so we can kill the entire process group later
    BROWSER=none nohup setsid npm start > ../logs/frontend.log 2>&1 &
    FE_PID=$!
    echo $FE_PID > ../.frontend.pid
    # Store the process group id (pgid) to terminate all children cleanly on stop
    FE_PGID=$(ps -o pgid= "$FE_PID" | tr -d ' ')
    echo $FE_PGID > ../.frontend.pgid
    popd >/dev/null
    echo "   ✓ Frontend started on http://localhost:3000 (logs: logs/frontend.log)"
fi
