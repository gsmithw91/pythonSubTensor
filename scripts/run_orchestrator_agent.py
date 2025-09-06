#!/usr/bin/env python3
"""
Orchestrator Agent CLI Runner

This script provides a command-line interface for the Multi-Agent Orchestrator.
The orchestrator coordinates complex workflows across specialized agents.

Usage:
    python scripts/run_orchestrator_agent.py

Commands:
    - 'agents' - List available agents and capabilities
    - 'workflows' - Show available workflow templates
    - 'status' - Check active workflow status
    - Natural language requests for multi-agent coordination

Examples:
    - "Find the best performing subnets and invest 1 TAO"
    - "Analyze subnet 83 vs 94 performance and create report"  
    - "Review my current stakes and optimize based on recent performance"
"""

import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

try:
    from agents.orchestrator_agent import run_cli
    
    if __name__ == "__main__":
        print("🎯 Starting Multi-Agent Orchestrator...")
        print("This agent coordinates workflows across all specialized agents.\n")
        run_cli()
        
except ImportError as e:
    print(f"❌ Import Error: {e}")
    print("\nMissing dependencies. Please install:")
    print("pip install langgraph langchain-core langchain-ollama")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error starting Orchestrator Agent: {e}")
    sys.exit(1)
