#!/usr/bin/env python3
"""
Runner script for the Bittensor Decision Agent.
Provides interactive interface for strategy-to-execution conversion.
"""

import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Set up environment
os.chdir(project_root)

# Import and run the decision agent
from agents.decision_agent import run_decision_agent

if __name__ == "__main__":
    run_decision_agent()
