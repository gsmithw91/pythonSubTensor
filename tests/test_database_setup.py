#!/usr/bin/env python3
"""
Test script to verify SQL database setup for API rate manager and alert system.

This script will:
1. Initialize the API rate manager database
2. Test database operations
3. Show database schema and contents
4. Initialize alert system database
"""

import sqlite3
import json
import os
from datetime import datetime
from tools.api_rate_manager import rate_manager

def test_api_rate_manager_db():
    """Test API rate manager database setup"""
    print("=== Testing API Rate Manager Database ===")
    
    # The database should be automatically created when rate_manager is imported
    db_path = rate_manager.db_path
    print(f"Database path: {db_path}")
    
    # Check if database file exists
    if os.path.exists(db_path):
        print("✅ Database file exists")
    else:
        print("❌ Database file not found")
        assert False, "API rate manager DB file not found"
    
    # Connect and check tables
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get table list
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    
    expected_tables = ['api_usage', 'failed_requests', 'rate_limit_events']
    print(f"\nTables found: {[table[0] for table in tables]}")
    
    for expected_table in expected_tables:
        if any(expected_table in table for table in tables):
            print(f"✅ Table '{expected_table}' exists")
        else:
            print(f"❌ Table '{expected_table}' missing")
    
    # Show table schemas
    for table_name in expected_tables:
        print(f"\n--- Schema for {table_name} ---")
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        for col in columns:
            print(f"  {col[1]} ({col[2]}) {'NOT NULL' if col[3] else 'NULL'}")
    
    conn.close()
    assert True

def test_database_operations():
    """Test basic database operations"""
    print("\n=== Testing Database Operations ===")
    
    # Test recording a request
    print("Testing record_request...")
    rate_manager.record_request(
        endpoint="test_endpoint",
        subnet_id=1,
        success=True,
        response_time=0.5,
        retry_count=0
    )
    print("✅ Request recorded successfully")
    
    # Test adding a failed request
    print("Testing add_failed_request...")
    parameters = {"netuid": 1, "test": "data"}
    rate_manager.add_failed_request(
        endpoint="test_endpoint",
        subnet_id=1,
        parameters=parameters,
        error_message="Test error",
        priority=1
    )
    print("✅ Failed request added successfully")
    
    # Test getting retry requests
    print("Testing get_retry_requests...")
    retry_requests = rate_manager.get_retry_requests()
    print(f"✅ Found {len(retry_requests)} retry requests")
    
    # Test API stats
    print("Testing get_api_stats...")
    stats = rate_manager.get_api_stats(hours=1)
    print(f"✅ API stats retrieved: {len(stats)} endpoints")
    
    assert isinstance(retry_requests, list)
    assert isinstance(stats, dict)

def test_alert_database():
    """Test alert system database setup"""
    print("\n=== Testing Alert System Database ===")
    
    # Import alert service to trigger database creation
    try:
        from services.alerts.alert_service import AlertDatabase
        
        alert_db = AlertDatabase("data/alerts/alerts.db")
        print("✅ Alert database initialized")
        
        # Check if database file exists
        if os.path.exists("data/alerts/alerts.db"):
            print("✅ Alert database file exists")
        else:
            print("❌ Alert database file not found")
            assert False, "Alert DB file not found"
        
        # Connect and check tables
        conn = sqlite3.connect("data/alerts/alerts.db")
        cursor = conn.cursor()
        
        # Get table list
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        expected_tables = ['market_snapshots', 'alert_rules', 'alert_notifications']
        print(f"\nAlert tables found: {[table[0] for table in tables]}")
        
        for expected_table in expected_tables:
            if any(expected_table in table for table in tables):
                print(f"✅ Table '{expected_table}' exists")
            else:
                print(f"❌ Table '{expected_table}' missing")
        
        conn.close()
        assert True
        
    except ImportError as e:
        print(f"❌ Could not import alert service: {e}")
        assert False, f"Could not import alert service: {e}"

def show_database_contents():
    """Show current database contents"""
    print("\n=== Current Database Contents ===")
    
    # API Rate Manager DB
    conn = sqlite3.connect(rate_manager.db_path)
    cursor = conn.cursor()
    
    print("\n--- API Usage Records ---")
    cursor.execute("SELECT * FROM api_usage ORDER BY timestamp DESC LIMIT 5")
    records = cursor.fetchall()
    if records:
        for record in records:
            print(f"  {record[1]} | {record[2]} | Subnet {record[3]} | Success: {record[4]} | Time: {record[5]}s")
    else:
        print("  No records found")
    
    print("\n--- Failed Requests ---")
    cursor.execute("SELECT * FROM failed_requests ORDER BY created_at DESC LIMIT 5")
    failed = cursor.fetchall()
    if failed:
        for req in failed:
            print(f"  {req[1]} | {req[3]} | Subnet {req[4]} | Retries: {req[6]} | Error: {req[8][:50]}...")
    else:
        print("  No failed requests")
    
    print("\n--- Rate Limit Events ---")
    cursor.execute("SELECT * FROM rate_limit_events ORDER BY timestamp DESC LIMIT 5")
    events = cursor.fetchall()
    if events:
        for event in events:
            print(f"  {event[1]} | {event[2]} | Count: {event[3]}/{event[4]} | Backoff: {event[5]}s")
    else:
        print("  No rate limit events")
    
    conn.close()

def create_sample_alert_rule():
    """Create a sample alert rule to test alert database"""
    print("\n=== Creating Sample Alert Rule ===")
    
    try:
        from tools.tools_alerts import create_price_change_alert
        
        result = create_price_change_alert(
            name="Test Price Alert",
            threshold_percent=5.0,
            timeframe_minutes=60,
            notification_channels=["console"],
            cooldown_minutes=30
        )
        
        if result["success"]:
            print("✅ Sample alert rule created successfully")
            print(f"   Rule ID: {result['rule_id']}")
        else:
            print(f"❌ Failed to create alert rule: {result['message']}")
        
        assert result["success"], f"Failed to create alert rule: {result}"
        
    except ImportError as e:
        print(f"❌ Could not import alert tools: {e}")
        assert False, f"Could not import alert tools: {e}"

def main():
    """Main test function"""
    print("🔍 Database Setup Verification\n")
    
    # Test API rate manager database
    if test_api_rate_manager_db():
        test_database_operations()
        show_database_contents()
    
    # Test alert system database
    if test_alert_database():
        create_sample_alert_rule()
    
    print("\n✅ Database setup verification complete!")
    print("\nNext steps:")
    print("1. Start the retry processor: ./start_retry_processor.sh start")
    print("2. Start the alert service: ./start_alert_service.sh start")
    print("3. Test with real API calls using save_all_subnets_ohlc_data()")

if __name__ == "__main__":
    main()
