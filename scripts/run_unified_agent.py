#!/usr/bin/env python3
"""
Unified Bittensor Agent Runner

Launch script for the comprehensive Bittensor management agent.
Provides complete TAO/subnet ecosystem management in one interface.
"""

import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

if __name__ == "__main__":
    from agents.unified_bittensor_agent_production import run_production_cli
    run_production_cli()
