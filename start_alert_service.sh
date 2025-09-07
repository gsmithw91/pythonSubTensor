#!/bin/bash
"""
Startup script for the real-time alert service

This script starts the alert service as a background service and manages
its process ID for easy stopping and monitoring.

Usage:
    ./start_alert_service.sh [start|stop|restart|status]
"""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/.alert_service.pid"
LOG_FILE="$SCRIPT_DIR/logs/alert_service.log"
PYTHON_SCRIPT="$SCRIPT_DIR/services/alerts/alert_service.py"

# Ensure logs and data directories exist
mkdir -p "$SCRIPT_DIR/logs"
mkdir -p "$SCRIPT_DIR/data/alerts"

start_service() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
        echo "Alert service is already running (PID: $(cat "$PID_FILE"))"
        return 1
    fi
    
    echo "Starting alert service..."
    cd "$SCRIPT_DIR"
    
    # Start the service in background
    python3 "$PYTHON_SCRIPT" --interval 30 > "$LOG_FILE" 2>&1 &
    PID=$!
    
    # Save PID
    echo $PID > "$PID_FILE"
    
    # Wait a moment to check if it started successfully
    sleep 2
    if kill -0 $PID 2>/dev/null; then
        echo "Alert service started successfully (PID: $PID)"
        echo "Logs: $LOG_FILE"
        echo "Database: data/alerts/alerts.db"
        return 0
    else
        echo "Failed to start alert service"
        rm -f "$PID_FILE"
        return 1
    fi
}

stop_service() {
    if [ ! -f "$PID_FILE" ]; then
        echo "Alert service is not running (no PID file)"
        return 1
    fi
    
    PID=$(cat "$PID_FILE")
    if ! kill -0 "$PID" 2>/dev/null; then
        echo "Alert service is not running (stale PID file)"
        rm -f "$PID_FILE"
        return 1
    fi
    
    echo "Stopping alert service (PID: $PID)..."
    kill "$PID"
    
    # Wait for graceful shutdown
    for i in {1..10}; do
        if ! kill -0 "$PID" 2>/dev/null; then
            echo "Alert service stopped successfully"
            rm -f "$PID_FILE"
            return 0
        fi
        sleep 1
    done
    
    # Force kill if still running
    echo "Force killing alert service..."
    kill -9 "$PID" 2>/dev/null
    rm -f "$PID_FILE"
    echo "Alert service force stopped"
}

status_service() {
    if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
        PID=$(cat "$PID_FILE")
        echo "Alert service is running (PID: $PID)"
        
        # Show detailed status
        python3 "$PYTHON_SCRIPT" --status 2>/dev/null || echo "Could not retrieve detailed status"
        
        # Show recent log entries
        echo ""
        echo "Recent log entries:"
        tail -10 "$LOG_FILE" 2>/dev/null || echo "No log file found"
        
        return 0
    else
        echo "Alert service is not running"
        return 1
    fi
}

restart_service() {
    echo "Restarting alert service..."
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
        echo "  start   - Start the alert service"
        echo "  stop    - Stop the alert service"
        echo "  restart - Restart the alert service"
        echo "  status  - Show service status and recent logs"
        echo ""
        echo "Environment Variables (optional):"
        echo "  DISCORD_WEBHOOK_URL  - Discord webhook for notifications"
        echo "  TELEGRAM_BOT_TOKEN   - Telegram bot token"
        echo "  TELEGRAM_CHAT_ID     - Telegram chat ID"
        exit 1
        ;;
esac
