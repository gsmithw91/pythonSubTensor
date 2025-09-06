#!/bin/bash

# Frontend-Only Startup Script
# Starts the React frontend development server

set -e  # Exit on any error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Project paths
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REACT_UI_PATH="$PROJECT_ROOT/react_ui"

echo -e "${BLUE}⚛️  STARTING BITTENSOR REACT FRONTEND${NC}"
echo "=============================================================="
echo -e "${BLUE}Project Root: ${PROJECT_ROOT}${NC}"
echo -e "${BLUE}React UI Path: ${REACT_UI_PATH}${NC}"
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
    echo -e "\n${YELLOW}🛑 Shutting down frontend server...${NC}"
    if [[ -n $FRONTEND_PID ]]; then
        echo -e "${YELLOW}Stopping frontend server (PID: $FRONTEND_PID)${NC}"
        kill $FRONTEND_PID 2>/dev/null || true
    fi
    echo -e "${GREEN}✅ Frontend server stopped${NC}"
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM EXIT

# Check prerequisites
echo -e "${BLUE}🔍 Checking prerequisites...${NC}"

if ! command_exists node; then
    echo -e "${RED}❌ Node.js is required but not installed${NC}"
    exit 1
fi

if ! command_exists npm; then
    echo -e "${RED}❌ npm is required but not installed${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Node.js and npm available${NC}"

# Set up React frontend
echo -e "\n${BLUE}📦 Setting up React frontend...${NC}"
cd "$REACT_UI_PATH"

if [[ ! -d "node_modules" ]]; then
    echo -e "${YELLOW}Installing npm dependencies...${NC}"
    npm install
else
    echo -e "${YELLOW}Checking npm dependencies...${NC}"
    npm install --silent
fi

echo -e "${GREEN}✅ React frontend dependencies ready${NC}"

# Clean up port
echo -e "\n${BLUE}🧹 Cleaning up existing processes...${NC}"
check_port 3000

# Start React frontend
echo -e "\n${BLUE}🚀 Starting React Frontend Development Server...${NC}"

echo -e "${YELLOW}Frontend URL: http://localhost:3000${NC}"
echo -e "${YELLOW}Development server with hot reload enabled${NC}"
echo -e "${YELLOW}Backend API expected at: http://localhost:5001${NC}"

# Start frontend
BROWSER=none npm start &
FRONTEND_PID=$!

# Save PID for external management
echo $FRONTEND_PID > "$PROJECT_ROOT/.frontend.pid"

# Wait for frontend to start
echo -e "${YELLOW}Waiting for frontend to initialize...${NC}"
sleep 8

# Check if frontend is running
if ! kill -0 $FRONTEND_PID 2>/dev/null; then
    echo -e "${RED}❌ Frontend failed to start. Check logs for errors${NC}"
    exit 1
fi

echo -e "${GREEN}✅ React frontend started (PID: $FRONTEND_PID)${NC}"

# Frontend ready
echo ""
echo "=============================================================="
echo -e "${GREEN}🎉 REACT FRONTEND READY!${NC}"
echo "=============================================================="
echo -e "${BLUE}🌐 Frontend URL:${NC} http://localhost:3000"
echo -e "${BLUE}🔄 Hot Reload:${NC} Enabled for development"
echo -e "${BLUE}🔌 Backend API:${NC} http://localhost:5001 (must be running separately)"
echo ""
echo -e "${YELLOW}FRONTEND FEATURES:${NC}"
echo -e "${GREEN}✅ Portfolio Dashboard${NC} - Real-time TAO portfolio analytics"
echo -e "${GREEN}✅ Workflow Manager${NC} - Multi-agent orchestration interface"
echo -e "${GREEN}✅ Real-time Progress${NC} - Live workflow execution tracking"
echo -e "${GREEN}✅ AI Chat Assistant${NC} - Natural language agent coordination"
echo -e "${GREEN}✅ Responsive Design${NC} - Mobile-first modern UI/UX"
echo ""
echo -e "${YELLOW}NAVIGATION:${NC}"
echo -e "${GREEN}📊 Portfolio Dashboard${NC} - Main investment analytics view"
echo -e "${GREEN}🔄 Workflow Manager${NC} - Create and manage multi-agent workflows"
echo -e "${GREEN}📡 Real-time Progress${NC} - Monitor live workflow execution"
echo -e "${GREEN}🤖 AI Assistant${NC} - Chat interface for natural language commands"
echo ""
echo -e "${YELLOW}BACKEND DEPENDENCY:${NC}"
echo -e "${BLUE}⚠️  Make sure the backend is running:${NC}"
echo -e "${BLUE}   ./start_backend.sh${NC}"
echo -e "${BLUE}   Backend API: http://localhost:5001${NC}"
echo ""
echo "=============================================================="
echo -e "${BLUE}💡 TIP: Open http://localhost:3000 in your browser${NC}"
echo -e "${YELLOW}🔧 Development mode with hot reload active${NC}"
echo -e "${YELLOW}📝 PID saved to: .frontend.pid${NC}"
echo -e "${RED}🛑 Press Ctrl+C to stop the frontend server${NC}"
echo "=============================================================="

# Monitor the frontend process
echo -e "${BLUE}📊 Monitoring frontend server...${NC}"
while kill -0 $FRONTEND_PID 2>/dev/null; do
    sleep 5
done

echo -e "${RED}❌ Frontend process ended unexpectedly${NC}"
