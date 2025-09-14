#!/usr/bin/env python3
"""
Runner script for the Knowledge Agent.

Usage:
    python scripts/run_knowledge_agent.py
"""
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from agents.knowledge_agent import run_knowledge_agent


if __name__ == "__main__":
    run_knowledge_agent()
