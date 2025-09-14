#!/bin/bash
# Unified Bittensor Agent Launcher
# Production-ready launcher with proper environment setup

cd "$(dirname "$0")"

echo "🚀 Starting Unified Bittensor Agent..."

# Activate virtual environment if it exists
if [ -d ".venv" ]; then
    source .venv/bin/activate
    echo "✅ Virtual environment activated"
fi

# Run the production agent
python3 agents/unified_bittensor_agent_production.py

echo "👋 Agent session ended"
