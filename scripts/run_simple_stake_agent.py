#!/usr/bin/env python3
"""
Convenience runner for the minimal Simple Stake Agent.
Usage:
  python scripts/run_simple_stake_agent.py
"""
import os
import sys

# Ensure project root is on sys.path when running this script directly
# This allows 'agents.simple_stake_agent' to be imported as a package
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_THIS_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from agents.simple_stake_agent import run_cli

if __name__ == "__main__":
    run_cli()
