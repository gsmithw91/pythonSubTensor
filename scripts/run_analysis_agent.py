#!/usr/bin/env python3
"""
Analysis Agent Runner Script

Provides an interactive CLI for the Analysis Agent that can perform
comprehensive data analysis using pandas and numpy operations.

Usage:
    python scripts/run_analysis_agent.py

Features:
- Load and describe CSV datasets
- Correlation analysis with heatmap visualization
- Time series analysis with trend detection
- Comparative analysis between groups
- Outlier detection using multiple methods
- Export results in various formats
"""

import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from agents.analysis_agent import run_cli
except ImportError as e:
    print(f"Error importing analysis agent: {e}")
    sys.exit(1)

if __name__ == "__main__":
    print("="*60)
    print("BITTENSOR DATA ANALYSIS AGENT")
    print("="*60)
    print("Powered by pandas, numpy, and advanced statistical analysis")
    print("Supports correlation analysis, time series, outlier detection, and more")
    print("All plots and reports saved to data/analysis/ directory")
    print("="*60)
    print()
    
    try:
        run_cli()
    except KeyboardInterrupt:
        print("\nShutting down Analysis Agent...")
    except Exception as e:
        print(f"Error running Analysis Agent: {e}")
        sys.exit(1)
