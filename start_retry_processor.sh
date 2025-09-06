#!/bin/bash
"""
Startup script for the background retry processor service

This script starts the retry processor as a background service and manages
its process ID for easy stopping and monitoring.

Usage:
    ./start_retry_processor.sh [start|stop|restart|status]
"""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/.retry_processor.pid"
LOG_FILE="$SCRIPT_DIR/logs/retry_processor.log"
PYTHON_SCRIPT="$SCRIPT_DIR/services/retry_processor.py"

# Ensure logs directory exists
mkdir -p "$SCRIPT_DIR/logs"

start_service() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
        echo "Retry processor is already running (PID: $(cat "$PID_FILE"))"
        return 1
    fi
    
    echo "Starting retry processor..."
    cd "$SCRIPT_DIR"
    
    # Start the service in background
    python3 "$PYTHON_SCRIPT" --interval 30 --max-retries 5 > "$LOG_FILE" 2>&1 &
    PID=$!
    
    # Save PID
    echo $PID > "$PID_FILE"
    
    # Wait a moment to check if it started successfully
    sleep 2
    if kill -0 $PID 2>/dev/null; then
        echo "Retry processor started successfully (PID: $PID)"
        echo "Logs: $LOG_FILE"
        return 0
    else
        echo "Failed to start retry processor"
        rm -f "$PID_FILE"
        return 1
    fi
}

stop_service() {
    if [ ! -f "$PID_FILE" ]; then
        echo "Retry processor is not running (no PID file)"
        return 1
    fi
    
    PID=$(cat "$PID_FILE")
    if ! kill -0 "$PID" 2>/dev/null; then
        echo "Retry processor is not running (stale PID file)"
        rm -f "$PID_FILE"
        return 1
    fi
    
    echo "Stopping retry processor (PID: $PID)..."
    kill "$PID"
    
    # Wait for graceful shutdown
    for i in {1..10}; do
        if ! kill -0 "$PID" 2>/dev/null; then
            echo "Retry processor stopped successfully"
            rm -f "$PID_FILE"
            return 0
        fi
        sleep 1
    done
    
    # Force kill if still running
    echo "Force killing retry processor..."
    kill -9 "$PID" 2>/dev/null
    rm -f "$PID_FILE"
    echo "Retry processor force stopped"
}

status_service() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
        PID=$(cat "$PID_FILE")
        echo "Retry processor is running (PID: $PID)"
        
        # Show detailed status
        python3 "$PYTHON_SCRIPT" --status 2>/dev/null || echo "Could not retrieve detailed status"
        
        # Show recent log entries
        echo ""
        echo "Recent log entries:"
        tail -10 "$LOG_FILE" 2>/dev/null || echo "No log file found"
        
        return 0
    else
        echo "Retry processor is not running"
        return 1
    fi
}

restart_service() {
    echo "Restarting retry processor..."
    stop_service
    sleep 2
    start_service
}

case "${1:-start}" in
    start)
        start_service
        ;;
    stop)
        stop_service
        ;;
    restart)
        restart_service
        ;;
    status)
        status_service
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status}"
        echo ""
        echo "Commands:"
        echo "  start   - Start the retry processor service"
        echo "  stop    - Stop the retry processor service"
        echo "  restart - Restart the retry processor service"
        echo "  status  - Show service status and recent logs"
        exit 1
        ;;
esac
