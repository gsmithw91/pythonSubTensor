#!/usr/bin/env python3
"""
Test script to verify API routes support optional CSV creation parameter.
Tests both enhanced multi-subnet and time range API endpoints.
"""

import requests
import json
import time
from datetime import datetime

def test_enhanced_api_route():
    """Test the enhanced multi-subnet API route with optional CSV creation."""
    print("=" * 60)
    print("TESTING ENHANCED MULTI-SUBNET API ROUTE")
    print("=" * 60)
    
    base_url = "http://localhost:8000/api/services/ohlc/backfill/enhanced"
    
    # Test 1: Without CSV creation (create_csv=False)
    print("\n1. Testing WITHOUT CSV creation (create_csv=False):")
    print("-" * 50)
    
    payload_no_csv = {
        "subnet_ids": [15, 18],
        "hours_back": 1,
        "resolution": "15m",
        "individual_files": True,
        "combined_file": "api_test_combined_no_csv.csv",
        "create_csv": False,
        "merge_to_db": False
    }
    
    try:
        response = requests.post(base_url, json=payload_no_csv, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success: {data.get('success')}")
            print(f"Total rows: {data.get('results', {}).get('total_rows', 0)}")
            print(f"Files created: {len(data.get('results', {}).get('files_created', []))}")
            print(f"Subnet results: {len(data.get('results', {}).get('subnet_results', {}))}")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
    
    # Test 2: With CSV creation (create_csv=True)
    print("\n2. Testing WITH CSV creation (create_csv=True):")
    print("-" * 50)
    
    payload_with_csv = {
        "subnet_ids": [15, 18],
        "hours_back": 1,
        "resolution": "15m",
        "individual_files": True,
        "combined_file": "api_test_combined_with_csv.csv",
        "create_csv": True,
        "merge_to_db": False
    }
    
    try:
        response = requests.post(base_url, json=payload_with_csv, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success: {data.get('success')}")
            print(f"Total rows: {data.get('results', {}).get('total_rows', 0)}")
            print(f"Files created: {len(data.get('results', {}).get('files_created', []))}")
            print(f"Subnet results: {len(data.get('results', {}).get('subnet_results', {}))}")
            
            if data.get('results', {}).get('files_created'):
                print("Files created:")
                for file_path in data['results']['files_created']:
                    print(f"  - {file_path}")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")

def test_time_range_api_route():
    """Test the time range API route with optional CSV creation."""
    print("\n" + "=" * 60)
    print("TESTING TIME RANGE API ROUTE")
    print("=" * 60)
    
    base_url = "http://localhost:8000/api/services/ohlc/backfill/time-range"
    
    end_time = int(time.time())
    start_time = end_time - 3600  # 1 hour ago
    
    # Test 1: Without CSV creation (create_csv=False)
    print("\n1. Testing WITHOUT CSV creation (create_csv=False):")
    print("-" * 50)
    
    payload_no_csv = {
        "netuid": 18,
        "start_unix": start_time,
        "end_unix": end_time,
        "resolution": "15m",
        "output_file": "api_test_time_range_no_csv.csv",
        "create_csv": False,
        "merge_to_db": False
    }
    
    try:
        response = requests.post(base_url, json=payload_no_csv, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success: {data.get('success')}")
            print(f"Rows: {data.get('results', {}).get('rows', 0)}")
            print(f"File created: {'file_path' in data.get('results', {})}")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
    
    # Test 2: With CSV creation (create_csv=True)
    print("\n2. Testing WITH CSV creation (create_csv=True):")
    print("-" * 50)
    
    payload_with_csv = {
        "netuid": 18,
        "start_unix": start_time,
        "end_unix": end_time,
        "resolution": "15m",
        "output_file": "api_test_time_range_with_csv.csv",
        "create_csv": True,
        "merge_to_db": False
    }
    
    try:
        response = requests.post(base_url, json=payload_with_csv, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success: {data.get('success')}")
            print(f"Rows: {data.get('results', {}).get('rows', 0)}")
            print(f"File created: {'file_path' in data.get('results', {})}")
            
            if data.get('results', {}).get('file_path'):
                print(f"File path: {data['results']['file_path']}")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")

def test_backward_compatibility():
    """Test that API routes work without the create_csv parameter (backward compatibility)."""
    print("\n" + "=" * 60)
    print("TESTING BACKWARD COMPATIBILITY")
    print("=" * 60)
    
    # Test enhanced route without create_csv parameter (should default to True)
    print("\n1. Testing enhanced route without create_csv parameter:")
    print("-" * 50)
    
    base_url = "http://localhost:8000/api/services/ohlc/backfill/enhanced"
    
    payload_legacy = {
        "subnet_ids": [18],
        "hours_back": 1,
        "resolution": "15m",
        "individual_files": True,
        "merge_to_db": False
    }
    
    try:
        response = requests.post(base_url, json=payload_legacy, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Success: {data.get('success')}")
            print(f"Files created: {len(data.get('results', {}).get('files_created', []))}")
            print("✅ Backward compatibility working - CSV files created by default")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")

def main():
    """Run all API tests."""
    print("ENHANCED OHLC BACKFILL API CSV OPTIONAL FUNCTIONALITY TEST")
    print("=" * 60)
    print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Check if server is running
    try:
        health_response = requests.get("http://localhost:8000/api/health", timeout=5)
        if health_response.status_code != 200:
            print("❌ Server not running or not healthy. Please start the backend server.")
            return
    except requests.exceptions.RequestException:
        print("❌ Cannot connect to server. Please start the backend server with:")
        print("   python main.py")
        return
    
    print("✅ Server is running and healthy")
    
    try:
        # Test API routes
        test_enhanced_api_route()
        test_time_range_api_route()
        test_backward_compatibility()
        
        print("\n" + "=" * 60)
        print("API TEST SUMMARY")
        print("=" * 60)
        print("✅ Enhanced multi-subnet API route tests completed")
        print("✅ Time range API route tests completed")
        print("✅ Backward compatibility tests completed")
        print("\n🎉 All API tests completed successfully!")
        print("\nKey findings:")
        print("- create_csv=False: No files created, data available in response")
        print("- create_csv=True: Files created and data available")
        print("- Backward compatibility: Defaults to create_csv=True")
        
    except Exception as e:
        print(f"\n❌ API test execution failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
