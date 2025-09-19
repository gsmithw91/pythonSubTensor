#!/bin/bash

# Backend-Only Startup Script
# Starts the enhanced Flask backend API server

set -e  # Exit on any error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Project paths
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER_PATH="$PROJECT_ROOT/server"

echo -e "${BLUE}🔧 STARTING BITTENSOR BACKEND API SERVER${NC}"
echo "=============================================================="
echo -e "${BLUE}Project Root: ${PROJECT_ROOT}${NC}"
echo -e "${BLUE}Backend Path: ${SERVER_PATH}${NC}"
echo "=============================================================="

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if port is in use
check_port() {
    local port=$1
    if lsof -ti:$port > /dev/null 2>&1; then
        echo -e "${YELLOW}⚠️  Port $port is already in use. Killing existing processes...${NC}"
        lsof -ti:$port | xargs kill -9 2>/dev/null || true
        sleep 2
    fi
}

# Function to cleanup on exit
cleanup() {
    echo -e "\n${YELLOW}🛑 Shutting down backend server...${NC}"
    if [[ -n $BACKEND_PID ]]; then
        echo -e "${YELLOW}Stopping backend server (PID: $BACKEND_PID)${NC}"
        kill $BACKEND_PID 2>/dev/null || true
    fi
    echo -e "${GREEN}✅ Backend server stopped${NC}"
    exit 0
}

# Mode flags / subcommands
MODE="${1:-start}"
DETACH=0
if [[ "$MODE" == "--detach" || "$MODE" == "detach" ]]; then
  DETACH=1
  MODE="start"
fi

# Quick log viewer subcommand (tails structured app log)
if [[ "$MODE" == "logs" ]]; then
  LOG_FILE="$PROJECT_ROOT/logs/app.json"
  echo -e "${YELLOW}Tailing ${LOG_FILE} (press Ctrl+C to exit)${NC}"
  mkdir -p "$(dirname "$LOG_FILE")"
  touch "$LOG_FILE"
  tail -n 200 -f "$LOG_FILE"
  exit 0
fi

# Set up signal handlers (avoid EXIT trap when detaching)
if [[ "$DETACH" == "1" ]]; then
  trap cleanup SIGINT SIGTERM
else
  trap cleanup SIGINT SIGTERM EXIT
fi

# Check prerequisites
echo -e "${BLUE}🔍 Checking prerequisites...${NC}"

if ! command_exists python3; then
    echo -e "${RED}❌ Python 3 is required but not installed${NC}"
    exit 1
fi

if [[ ! -d "$SERVER_PATH" ]]; then
    echo -e "${RED}❌ Server directory not found: $SERVER_PATH${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Python 3 available${NC}"

# Set up Python environment
echo -e "\n${BLUE}🐍 Setting up Python environment...${NC}"
cd "$PROJECT_ROOT"

# Check if virtual environment exists
if [[ ! -d ".venv" ]]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    if command_exists uv; then
        echo -e "${YELLOW}Using uv to create venv...${NC}"
        uv venv .venv
    else
        python3 -m venv .venv
    fi
fi

echo -e "${YELLOW}Activating virtual environment...${NC}"
source .venv/bin/activate

# Fail-fast guard: ensure we are really inside the project venv
if [[ -z "$VIRTUAL_ENV" || "$VIRTUAL_ENV" != "$PROJECT_ROOT/.venv" ]]; then
    echo -e "${RED}❌ Virtual environment is not active or mismatched.${NC}"
    echo -e "${YELLOW}Expected: $PROJECT_ROOT/.venv${NC}"
    echo -e "${YELLOW}Activate with:${NC} source .venv/bin/activate"
    exit 1
fi

echo -e "${YELLOW}Installing/updating project dependencies (centralized)...${NC}"

# Ensure pip is available in the venv for fallbacks (offline-safe)
$PROJECT_ROOT/.venv/bin/python -m ensurepip --upgrade >/dev/null 2>&1 || true

# Prefer uv for fast, reproducible installs. Fallback to pip if uv not available.
USE_UV=false
if command_exists uv; then
    USE_UV=true
    UV_CMD="uv"
elif [[ -x ".venv/bin/uv" ]]; then
    USE_UV=true
    UV_CMD=".venv/bin/uv"
else
    # Try to install uv into the venv quietly; ignore failure
    $PROJECT_ROOT/.venv/bin/python -m pip install -q uv && UV_CMD=".venv/bin/uv" && USE_UV=true || true
fi

if $USE_UV; then
    echo -e "${YELLOW}Using uv sync (pyproject/uv.lock)...${NC}"
    # Use a local cache to avoid permission issues and disable hardlinks
    export UV_CACHE_DIR="$PROJECT_ROOT/.uv_cache"
    export UV_LINK_MODE=copy
    mkdir -p "$UV_CACHE_DIR"
    # Sync full project per pyproject.toml/uv.lock; if it fails, continue without reinstall
    if ! $UV_CMD sync; then
        echo -e "${YELLOW}uv sync failed. Proceeding without reinstall (using existing environment).${NC}"
    fi
else
    echo -e "${YELLOW}Using pip to install project (editable)...${NC}"
    # Fallback only if pip is available and network is allowed
    $PROJECT_ROOT/.venv/bin/python -m pip install -q -e . || echo -e "${YELLOW}pip editable install failed; continuing with existing environment.${NC}"
fi

echo -e "${GREEN}✅ Python environment ready${NC}"

# Clean up port
echo -e "\n${BLUE}🧹 Cleaning up existing processes...${NC}"
check_port 5001

# Load environment variables
echo -e "\n${BLUE}🔧 Loading environment configuration...${NC}"
if [[ -f "$PROJECT_ROOT/.env" ]]; then
    echo -e "${GREEN}✅ Loading .env file${NC}"
    set -a  # Export all variables
    source "$PROJECT_ROOT/.env"
    set +a  # Stop exporting
else
    echo -e "${YELLOW}⚠️  No .env file found. Using defaults.${NC}"
    echo -e "${YELLOW}💡 Copy .env.example to .env and configure Discord token${NC}"
fi

# Optional local overrides and secrets
if [[ -f "$PROJECT_ROOT/.env.local" ]]; then
    echo -e "${GREEN}✅ Loading .env.local overrides${NC}"
    set -a
    source "$PROJECT_ROOT/.env.local"
    set +a
fi

# Check Discord configuration
if [[ -n "$DISCORD_TOKEN" ]]; then
    echo -e "${GREEN}✅ Discord bot token configured${NC}"
    export ENABLE_DISCORD_BOT=1
else
    echo -e "${YELLOW}⚠️  No DISCORD_TOKEN found - Discord bot will be disabled${NC}"
    export ENABLE_DISCORD_BOT=0
fi

# Start backend API server
echo -e "\n${BLUE}🔧 Starting Enhanced Backend API...${NC}"
# Force non-debug mode for stable startup in restricted environments
export FLASK_DEBUG=0
export FLASK_ENV=production

echo -e "${YELLOW}Backend URL: http://localhost:5001${NC}"
echo -e "${YELLOW}API Endpoints: http://localhost:5001/api/*${NC}"
echo -e "${YELLOW}WebSocket: ws://localhost:5001${NC}"
echo -e "${YELLOW}Discord Bot: $([ "$ENABLE_DISCORD_BOT" = "1" ] && echo "Enabled" || echo "Disabled")${NC}"

# Start backend from repo root (avoid cwd=server to prevent server/data re-creation)
if [[ ! -f "$SERVER_PATH/app_enhanced.py" ]]; then
    echo -e "${RED}❌ Enhanced backend not found: $SERVER_PATH/app_enhanced.py${NC}"
    exit 1
fi
$PROJECT_ROOT/.venv/bin/python3 "$SERVER_PATH/app_enhanced.py" &
BACKEND_PID=$!

# Save PID for external management
echo $BACKEND_PID > "$PROJECT_ROOT/.backend.pid"

# If detaching, return promptly after basic pid + health check
echo -e "${YELLOW}Waiting for backend to initialize...${NC}"
sleep 5

# Check if backend process is running
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo -e "${RED}❌ Backend process died during startup. Check logs for errors${NC}"
    exit 1
fi

# Health check: try to connect to the API
echo -e "${YELLOW}Performing health check...${NC}"
for i in {1..10}; do
    if curl -s -f http://localhost:5001/api/status >/dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend API is responding${NC}"
        break
    fi
    if [ $i -eq 10 ]; then
        echo -e "${YELLOW}⚠️  Backend started but API may not be fully ready${NC}"
        echo -e "${YELLOW}💡 This is normal - some services may still be initializing${NC}"
        break
    fi
    sleep 1
done

echo -e "${GREEN}✅ Enhanced Flask backend started (PID: $BACKEND_PID)${NC}"

# In detach mode, exit now and leave the backend running.
if [[ "$DETACH" == "1" ]]; then
  echo -e "${YELLOW}Detaching. Manage with:${NC}"
  echo -e "  - Tail logs:   ./start_backend.sh logs"
  echo -e "  - Stop:        kill \"$(cat "$PROJECT_ROOT/.backend.pid")\""
  exit 0
fi

# Optional: apply logging preset if provided in the environment
if [[ -n "$LOG_PRESET" ]]; then
    echo -e "${YELLOW}Applying logging preset: ${LOG_PRESET}${NC}"
    curl -s -f -X POST "http://localhost:5001/api/admin/logging/preset" \
         -H 'Content-Type: application/json' \
         -d "{\"preset\": \"${LOG_PRESET}\"}" >/dev/null 2>&1 \
         || echo -e "${YELLOW}⚠️  Failed to apply logging preset '${LOG_PRESET}' (API not ready yet?). You can set it later via /api/admin/logging/preset.${NC}"
fi

# Backend ready
echo ""
echo "=============================================================="
echo -e "${GREEN}🎉 BACKEND API SERVER READY!${NC}"
echo "=============================================================="
echo -e "${BLUE}🔌 Backend API:${NC} http://localhost:5001"
echo -e "${BLUE}📚 API Status:${NC} http://localhost:5001/api/status"
echo -e "${BLUE}🔄 WebSocket:${NC} ws://localhost:5001"
echo ""
echo -e "${YELLOW}AVAILABLE ENDPOINTS:${NC}"
echo -e "${GREEN}✅ /api/status${NC} - System status and health"
echo -e "${GREEN}✅ /api/orchestrator/templates${NC} - Available workflow templates"
echo -e "${GREEN}✅ /api/orchestrator/agents${NC} - Agent registry information"
echo -e "${GREEN}✅ /api/orchestrator/workflow/*${NC} - Workflow management"
echo -e "${GREEN}✅ /api/orchestrator/agent/execute${NC} - Direct agent commands"
echo -e "${GREEN}✅ /api/chat${NC} - AI assistant interface"
echo ""
echo -e "${YELLOW}ORCHESTRATOR INTEGRATION:${NC}"
echo -e "${GREEN}✅ Enhanced Orchestrator API${NC} - JSON output & real-time streaming"
echo -e "${GREEN}✅ Multi-Agent Coordination${NC} - Cross-agent state management"
echo -e "${GREEN}✅ WebSocket Streaming${NC} - Live workflow progress updates"
echo -e "${GREEN}✅ Frontend JSON Format${NC} - React-compatible data structures"
echo ""
echo -e "${YELLOW}DISCORD BOT SERVICE:${NC}"
if [[ "$ENABLE_DISCORD_BOT" = "1" ]]; then
    echo -e "${GREEN}✅ Discord Bot Service${NC} - Enabled and starting"
    echo -e "${GREEN}✅ Thread Management${NC} - Enhanced session handling"
    echo -e "${GREEN}✅ Slash Commands${NC} - Portfolio, alerts, and stake commands"
    echo -e "${GREEN}✅ Orchestrator Integration${NC} - Multi-agent workflow support"
else
    echo -e "${YELLOW}⚠️  Discord Bot Service${NC} - Disabled (no DISCORD_TOKEN)"
    echo -e "${YELLOW}💡 Configure DISCORD_TOKEN in .env to enable${NC}"
fi
echo ""
echo "=============================================================="
echo -e "${BLUE}💡 TIP: Test the API with: curl http://localhost:5001/api/status${NC}"
echo -e "${YELLOW}📝 PID saved to: .backend.pid${NC}"
echo -e "${RED}🛑 Press Ctrl+C to stop the backend server${NC}"
echo "=============================================================="

# Monitor the backend process
echo -e "${BLUE}📊 Monitoring backend server...${NC}"
while kill -0 $BACKEND_PID 2>/dev/null; do
    sleep 5
done

echo -e "${RED}❌ Backend process ended unexpectedly${NC}"
