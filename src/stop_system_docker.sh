#!/bin/bash
set -e

echo "🛑 Stopping Alerting Platform (Docker)"

# Change to src directory
cd "$(dirname "$0")"

# Flags: by default stop emulator, keep frontend running
STOP_EMULATOR=true
STOP_FRONTEND=false

# Parse flags
for arg in "$@"; do
    case "$arg" in
        --keep-emulator)
            STOP_EMULATOR=false
            echo "ℹ️  Keeping Pub/Sub emulator running (requested)"
            ;;
        --full)
            STOP_FRONTEND=true
            echo "ℹ️  Full stop: will also stop frontend dev server"
            ;;
    esac
done

# Stop and remove containers
echo "🐳 Stopping Docker containers..."
docker-compose down

# Stop local scheduler if running
if [[ -f .scheduler.pid ]]; then
    SCHED_PID=$(cat .scheduler.pid)
    if kill -0 "$SCHED_PID" 2>/dev/null; then
        echo "⏱️  Stopping scheduler (pid $SCHED_PID)..."
        kill "$SCHED_PID" || true
    fi
    rm -f .scheduler.pid
fi

# Stop frontend dev server only if requested
if [[ "$STOP_FRONTEND" == true ]]; then
    FE_DESC="frontend"
    FE_PID_FILE=.frontend.pid
    FE_PGID_FILE=.frontend.pgid
    if [[ -f "$FE_PID_FILE" ]] || [[ -f "$FE_PGID_FILE" ]]; then
        FE_PID=""
        FE_PGID=""
        [[ -f "$FE_PID_FILE" ]] && FE_PID=$(cat "$FE_PID_FILE")
        if [[ -f "$FE_PGID_FILE" ]]; then
            FE_PGID=$(cat "$FE_PGID_FILE")
        elif [[ -n "$FE_PID" ]]; then
            FE_PGID=$(ps -o pgid= "$FE_PID" | tr -d ' ')
        fi

        if [[ -n "$FE_PGID" ]]; then
            echo "🖥️  Stopping $FE_DESC process group (pgid $FE_PGID)..."
            # Terminate the entire process group
            kill -TERM -"$FE_PGID" 2>/dev/null || true
            # Wait briefly, then force kill if needed
            for i in {1..10}; do
                if ps -o pid= -g "$FE_PGID" | grep -q "[0-9]"; then sleep 0.5; else break; fi
            done
            if ps -o pid= -g "$FE_PGID" | grep -q "[0-9]"; then
                kill -KILL -"$FE_PGID" 2>/dev/null || true
            fi
        elif [[ -n "$FE_PID" ]]; then
            echo "🖥️  Stopping $FE_DESC (pid $FE_PID)..."
            kill "$FE_PID" 2>/dev/null || true
        else
            echo "🖥️  No PID/PGID found for $FE_DESC; nothing to stop"
        fi

        rm -f "$FE_PID_FILE" "$FE_PGID_FILE"
    else
        echo "🖥️  Frontend PID/PGID files not found; nothing to stop"
    fi
else
    echo "🖥️  Frontend left running (use --stop-frontend to stop it)"
fi

# Clean up volumes (optional - commented out by default)
# Uncomment if you want to remove volumes as well
# echo "🗑️  Removing volumes..."
# docker-compose down -v

# Stop emulator if requested
if [[ "$STOP_EMULATOR" == true ]]; then
    echo "📡 Stopping Pub/Sub emulator..."
    cd backend/utils
    python3 manage_pubsub.py stop || echo "  (Emulator may not have been running)"
    cd ../..
else
    echo "📡 Pub/Sub emulator left running (use without --keep-emulator to stop)"
fi

echo ""
echo "✅ Alerting Platform stopped!"
