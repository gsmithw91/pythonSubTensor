#!/usr/bin/env python3
"""
Runner script for the Bittensor Strategy Agent.
Provides interactive interface for investment strategy generation.
"""

import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Set up environment
os.chdir(project_root)

# Import and run the strategy agent
from agents.strategy_agent import run_strategy_agent

if __name__ == "__main__":
    run_strategy_agent()
