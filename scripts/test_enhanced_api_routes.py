#!/usr/bin/env python3
"""
Test script for the enhanced OHLC backfill API routes.
Demonstrates the new /api/services/ohlc/backfill/enhanced and /backfill/time-range endpoints.
"""

import requests
import json
import time
from datetime import datetime, timedelta

# Configuration
BASE_URL = "http://localhost:8000"  # Adjust as needed
ENHANCED_ENDPOINT = f"{BASE_URL}/api/services/ohlc/backfill/enhanced"
TIME_RANGE_ENDPOINT = f"{BASE_URL}/api/services/ohlc/backfill/time-range"

def test_enhanced_multi_subnet_backfill():
    """Test the enhanced multi-subnet backfill API endpoint."""
    print("🚀 Testing Enhanced Multi-Subnet OHLC Backfill API")
    print("=" * 60)
    
    # Test data - exactly what the user requested
    payload = {
        "subnet_ids": [15, 18, 25],
        "hours_back": 12,
        "resolution": "15m",
        "individual_files": True,
        "combined_file": "api_test_multi_subnet_15m_12h.csv",
        "merge_to_db": False  # Set to True if you want to populate database
    }
    
    print(f"📊 Request Payload:")
    print(json.dumps(payload, indent=2))
    print()
    
    try:
        print("📡 Making API request...")
        response = requests.post(ENHANCED_ENDPOINT, json=payload, timeout=60)
        
        print(f"📈 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Success!")
            print(f"   Total Rows: {result['results']['total_rows']}")
            print(f"   Files Created: {result['results']['files_created']}")
            print(f"   Subnet Results:")
            
            for subnet_id, subnet_result in result['results']['subnet_results'].items():
                status = "✅" if subnet_result.get('success') else "❌"
                rows = subnet_result.get('rows', 0)
                print(f"      {status} Subnet {subnet_id}: {rows} rows")
            
            print(f"   Time Range: {result['time_range']['start_iso']} → {result['time_range']['end_iso']}")
            
            if result['results'].get('file_paths'):
                print(f"   Files:")
                for file_path in result['results']['file_paths']:
                    print(f"      • {file_path}")
            
        else:
            print(f"❌ Error: {response.status_code}")
            print(f"   Response: {response.text}")
            
        return response.status_code == 200
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return False

def test_time_range_backfill():
    """Test the time range backfill API endpoint."""
    print("\n🎯 Testing Time Range OHLC Backfill API")
    print("=" * 60)
    
    # Calculate time range (last 6 hours)
    end_time = int(time.time())
    start_time = end_time - (6 * 3600)  # 6 hours back
    
    payload = {
        "netuid": 18,
        "start_unix": start_time,
        "end_unix": end_time,
        "resolution": "15m",
        "output_file": "api_test_subnet18_6h_15m.csv",
        "merge_to_db": False  # Set to True if you want to populate database
    }
    
    print(f"📊 Request Payload:")
    print(json.dumps(payload, indent=2))
    print(f"📅 Time Range: {datetime.fromtimestamp(start_time)} → {datetime.fromtimestamp(end_time)}")
    print()
    
    try:
        print("📡 Making API request...")
        response = requests.post(TIME_RANGE_ENDPOINT, json=payload, timeout=60)
        
        print(f"📈 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Success!")
            print(f"   Rows: {result['results']['rows']}")
            print(f"   File: {result['results']['file_path']}")
            
            time_range = result['results']['time_range']
            print(f"   Requested: {time_range['start_iso']} → {time_range['end_iso']}")
            print(f"   Actual: {time_range['actual_start']} → {time_range['actual_end']}")
            
        else:
            print(f"❌ Error: {response.status_code}")
            print(f"   Response: {response.text}")
            
        return response.status_code == 200
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return False

def test_api_availability():
    """Test if the API server is running."""
    try:
        response = requests.get(f"{BASE_URL}/api/health", timeout=5)
        return response.status_code == 200
    except:
        return False

def main():
    """Run all API tests."""
    print("🧪 Enhanced OHLC Backfill API Tests")
    print("=" * 80)
    
    # Check if API is available
    if not test_api_availability():
        print("❌ API server not available at", BASE_URL)
        print("   Please start the server first: python main.py")
        return
    
    print("✅ API server is available")
    print()
    
    # Test 1: Enhanced multi-subnet backfill
    enhanced_success = test_enhanced_multi_subnet_backfill()
    
    # Test 2: Time range backfill
    time_range_success = test_time_range_backfill()
    
    print("\n" + "=" * 80)
    print("🏁 API Test Summary")
    print("=" * 80)
    
    print(f"✅ Enhanced multi-subnet backfill: {'PASS' if enhanced_success else 'FAIL'}")
    print(f"✅ Time range backfill: {'PASS' if time_range_success else 'FAIL'}")
    
    if enhanced_success and time_range_success:
        print("\n🎉 All API tests passed!")
        print("\n📚 Usage Examples:")
        print("# Enhanced multi-subnet backfill")
        print("curl -X POST http://localhost:8000/api/services/ohlc/backfill/enhanced \\")
        print('  -H "Content-Type: application/json" \\')
        print('  -d \'{"subnet_ids": [15,18,25], "hours_back": 12, "resolution": "15m"}\'')
        print()
        print("# Time range backfill")
        print("curl -X POST http://localhost:8000/api/services/ohlc/backfill/time-range \\")
        print('  -H "Content-Type: application/json" \\')
        print(f'  -d \'{{"netuid": 18, "start_unix": {int(time.time()-3600)}, "end_unix": {int(time.time())}, "resolution": "15m"}}\'')
    else:
        print("\n❌ Some tests failed. Check server logs for details.")

if __name__ == "__main__":
    main()
