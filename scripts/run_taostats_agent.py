#!/usr/bin/env python3
"""
Runner script for the TaoStats Agent.

Usage:
    python scripts/run_taostats_agent.py
"""
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from agents.taostats_agent import run_taostats_agent


if __name__ == "__main__":
    run_taostats_agent()
