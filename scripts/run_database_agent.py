#!/usr/bin/env python3
"""
Database Agent CLI Runner

This script provides an interactive command-line interface for the Database Agent,
which manages database operations, CSV import/export, schema management, and data analysis
for the Bittensor multi-agent trading system.

Usage:
    python scripts/run_database_agent.py
    python scripts/run_database_agent.py --help

Features:
- Interactive database management
- CSV import/export operations
- Schema creation and management
- Data querying and analysis
- Integration with existing agent ecosystem
- Workflow context tracking for orchestrator compatibility

Examples:
    # Start interactive session
    python scripts/run_database_agent.py

    # Common commands within the agent:
    "show me all databases"
    "import CSV from data/analysis/combined_subnets.csv to market_data table"
    "create a table for storing subnet performance metrics"
    "query the api_usage table for recent activity"
    "export alert_rules table to CSV"
    "analyze the market_snapshots table for trends"
"""

import sys
import os
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from agents.database_agent import run_cli, build_database_agent
    from config.logging_config import get_logger
    script_logger = get_logger("database_agent_script", extra={"service":"database"})
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running from the project root directory")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Database Agent CLI - Unified database management for Bittensor trading system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                    # Start interactive session
  %(prog)s --test-connection  # Test database connections
  %(prog)s --list-databases   # List available databases

Common Agent Commands:
  "show databases"           - List all available databases
  "import csv"              - Import CSV data to database tables
  "create table"            - Create new database tables
  "query data"              - Execute database queries
  "export table"            - Export table data to CSV
  "analyze table"           - Generate table statistics and insights
  "backup database"         - Create database backups
  "optimize database"       - Optimize database performance
        """
    )
    
    parser.add_argument(
        "--test-connection",
        action="store_true",
        help="Test database connections and exit"
    )
    
    parser.add_argument(
        "--list-databases", 
        action="store_true",
        help="List available databases and exit"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )

    args = parser.parse_args()

    # Setup logging
    logger = setup_logger('database_agent')
    
    try:
        if args.test_connection:
            print("🔍 Testing database connections...")
            test_database_connections()
            return
            
        if args.list_databases:
            print("📋 Listing available databases...")
            list_available_databases()
            return
            
        # Start interactive CLI
        print("🗄️ Starting Database Agent CLI...")
        print("Type 'help' for available commands or 'exit' to quit.\n")
        run_cli()
        
    except KeyboardInterrupt:
        print("\n👋 Database Agent CLI interrupted by user")
    except Exception as e:
        logger.error(f"Database Agent CLI error: {str(e)}")
        print(f"❌ Error: {str(e)}")
        sys.exit(1)


def test_database_connections():
    """Test connections to all known databases"""
    import sqlite3
    from pathlib import Path
    
    databases = [
        "data/api_usage.db",
        "data/alerts/alerts.db", 
        "data/analysis/analysis.db",
        "data/market_data.db"
    ]
    
    print("Testing database connections:\n")
    
    for db_path in databases:
        try:
            full_path = Path(db_path)
            if full_path.exists():
                conn = sqlite3.connect(str(full_path))
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = cursor.fetchall()
                conn.close()
                
                print(f"✅ {db_path}: Connected successfully ({len(tables)} tables)")
                for table in tables[:3]:  # Show first 3 tables
                    print(f"   - {table[0]}")
                if len(tables) > 3:
                    print(f"   ... and {len(tables) - 3} more tables")
            else:
                print(f"⚠️  {db_path}: File not found (will be created when needed)")
                
        except Exception as e:
            print(f"❌ {db_path}: Connection failed - {str(e)}")
    
    print("\nDatabase connection test completed.")


def list_available_databases():
    """List all available database files"""
    import sqlite3
    from pathlib import Path
    
    # Search for .db files in common locations
    search_paths = [
        Path("data"),
        Path("data/alerts"),
        Path("data/analysis"),
        Path("data/backtests")
    ]
    
    print("Available database files:\n")
    
    total_dbs = 0
    for search_path in search_paths:
        if search_path.exists():
            db_files = list(search_path.glob("*.db"))
            if db_files:
                print(f"📁 {search_path}/")
                for db_file in db_files:
                    try:
                        conn = sqlite3.connect(str(db_file))
                        cursor = conn.cursor()
                        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                        tables = cursor.fetchall()
                        conn.close()
                        
                        size_mb = db_file.stat().st_size / (1024 * 1024)
                        print(f"   📊 {db_file.name} ({size_mb:.2f} MB, {len(tables)} tables)")
                        total_dbs += 1
                        
                    except Exception as e:
                        print(f"   ❌ {db_file.name} (error: {str(e)})")
    
    if total_dbs == 0:
        print("No database files found. Databases will be created as needed.")
    else:
        print(f"\nTotal: {total_dbs} database files found")


if __name__ == "__main__":
    main()
