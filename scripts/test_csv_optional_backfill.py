#!/usr/bin/env python3
"""
Test script to verify CSV optional functionality in enhanced OHLC backfill functions.
Tests both multi-subnet and single subnet time range functions with and without CSV creation.
"""

import sys
import os
import time
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.subnetTools import fetch_multi_subnet_ohlc_backfill, fetch_subnet_ohlc_time_range
from tools.tools_subnet import fetch_multi_subnet_ohlc_backfill_tool, fetch_subnet_ohlc_time_range_tool

def test_multi_subnet_backfill():
    """Test multi-subnet backfill with and without CSV creation."""
    print("=" * 60)
    print("TESTING MULTI-SUBNET OHLC BACKFILL")
    print("=" * 60)
    
    subnet_ids = [15, 18, 25]
    hours_back = 2  # Small test window
    resolution = "15m"
    
    # Test 1: Without CSV creation (create_csv=False)
    print("\n1. Testing WITHOUT CSV creation (create_csv=False):")
    print("-" * 50)
    
    result_no_csv = fetch_multi_subnet_ohlc_backfill(
        subnet_ids=subnet_ids,
        hours_back=hours_back,
        resolution=resolution,
        individual_files=True,
        combined_file="test_combined_no_csv.csv",
        create_csv=False
    )
    
    print(f"Success: {result_no_csv.get('success')}")
    print(f"Total rows: {result_no_csv.get('total_rows', 0)}")
    print(f"Files created: {len(result_no_csv.get('files_created', []))}")
    print(f"Subnet data available: {len(result_no_csv.get('subnet_data', {}))}")
    print(f"Combined data available: {'combined_data' in result_no_csv}")
    
    if result_no_csv.get('subnet_data'):
        for subnet_id, data in result_no_csv['subnet_data'].items():
            print(f"  Subnet {subnet_id}: {len(data)} rows in memory")
    
    # Test 2: With CSV creation (create_csv=True)
    print("\n2. Testing WITH CSV creation (create_csv=True):")
    print("-" * 50)
    
    result_with_csv = fetch_multi_subnet_ohlc_backfill(
        subnet_ids=subnet_ids,
        hours_back=hours_back,
        resolution=resolution,
        individual_files=True,
        combined_file="test_combined_with_csv.csv",
        create_csv=True
    )
    
    print(f"Success: {result_with_csv.get('success')}")
    print(f"Total rows: {result_with_csv.get('total_rows', 0)}")
    print(f"Files created: {len(result_with_csv.get('files_created', []))}")
    print(f"Subnet data available: {len(result_with_csv.get('subnet_data', {}))}")
    print(f"Combined data available: {'combined_data' in result_with_csv}")
    
    if result_with_csv.get('files_created'):
        print("Files created:")
        for file_path in result_with_csv['files_created']:
            print(f"  - {file_path}")
    
    return result_no_csv, result_with_csv

def test_single_subnet_time_range():
    """Test single subnet time range backfill with and without CSV creation."""
    print("\n" + "=" * 60)
    print("TESTING SINGLE SUBNET TIME RANGE BACKFILL")
    print("=" * 60)
    
    netuid = 18
    end_time = int(time.time())
    start_time = end_time - (2 * 3600)  # 2 hours ago
    resolution = "15m"
    
    # Test 1: Without CSV creation (create_csv=False)
    print("\n1. Testing WITHOUT CSV creation (create_csv=False):")
    print("-" * 50)
    
    result_no_csv = fetch_subnet_ohlc_time_range(
        netuid=netuid,
        start_unix=start_time,
        end_unix=end_time,
        resolution=resolution,
        output_file="test_single_no_csv.csv",
        create_csv=False
    )
    
    print(f"Success: {result_no_csv.get('success')}")
    print(f"Rows: {result_no_csv.get('rows', 0)}")
    print(f"File created: {'file_path' in result_no_csv}")
    print(f"Data available: {len(result_no_csv.get('data', []))}")
    
    # Test 2: With CSV creation (create_csv=True)
    print("\n2. Testing WITH CSV creation (create_csv=True):")
    print("-" * 50)
    
    result_with_csv = fetch_subnet_ohlc_time_range(
        netuid=netuid,
        start_unix=start_time,
        end_unix=end_time,
        resolution=resolution,
        output_file="test_single_with_csv.csv",
        create_csv=True
    )
    
    print(f"Success: {result_with_csv.get('success')}")
    print(f"Rows: {result_with_csv.get('rows', 0)}")
    print(f"File created: {'file_path' in result_with_csv}")
    print(f"Data available: {len(result_with_csv.get('data', []))}")
    
    if result_with_csv.get('file_path'):
        print(f"File path: {result_with_csv['file_path']}")
    
    return result_no_csv, result_with_csv

def test_langchain_tools():
    """Test LangChain tool wrappers with CSV optional functionality."""
    print("\n" + "=" * 60)
    print("TESTING LANGCHAIN TOOL WRAPPERS")
    print("=" * 60)
    
    # Test multi-subnet tool
    print("\n1. Testing multi-subnet tool WITHOUT CSV:")
    print("-" * 50)
    
    result_multi = fetch_multi_subnet_ohlc_backfill_tool.invoke({
        "subnet_ids": "15,18",
        "hours_back": 1,
        "resolution": "15m",
        "individual_files": True,
        "combined_file": "test_tool_combined.csv",
        "create_csv": False
    })
    
    print(f"Success: {result_multi.get('success')}")
    print(f"Total rows: {result_multi.get('total_rows', 0)}")
    print(f"Files created: {len(result_multi.get('files_created', []))}")
    
    # Test single subnet tool
    print("\n2. Testing single subnet tool WITHOUT CSV:")
    print("-" * 50)
    
    end_time = int(time.time())
    start_time = end_time - 3600  # 1 hour ago
    
    result_single = fetch_subnet_ohlc_time_range_tool.invoke({
        "netuid": 18,
        "start_unix": start_time,
        "end_unix": end_time,
        "resolution": "15m",
        "output_file": "test_tool_single.csv",
        "create_csv": False
    })
    
    print(f"Success: {result_single.get('success')}")
    print(f"Rows: {result_single.get('rows', 0)}")
    print(f"File created: {'file_path' in result_single}")
    
    return result_multi, result_single

def main():
    """Run all tests."""
    print("ENHANCED OHLC BACKFILL CSV OPTIONAL FUNCTIONALITY TEST")
    print("=" * 60)
    print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Test core functions
        multi_no_csv, multi_with_csv = test_multi_subnet_backfill()
        single_no_csv, single_with_csv = test_single_subnet_time_range()
        
        # Test LangChain tools
        tool_multi, tool_single = test_langchain_tools()
        
        # Summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        
        tests = [
            ("Multi-subnet without CSV", multi_no_csv.get('success')),
            ("Multi-subnet with CSV", multi_with_csv.get('success')),
            ("Single subnet without CSV", single_no_csv.get('success')),
            ("Single subnet with CSV", single_with_csv.get('success')),
            ("LangChain multi-subnet tool", tool_multi.get('success')),
            ("LangChain single subnet tool", tool_single.get('success'))
        ]
        
        passed = sum(1 for _, success in tests if success)
        total = len(tests)
        
        print(f"Tests passed: {passed}/{total}")
        
        for test_name, success in tests:
            status = "✅ PASS" if success else "❌ FAIL"
            print(f"  {status} {test_name}")
        
        # Verify CSV optional behavior
        print("\nCSV Optional Behavior Verification:")
        print("-" * 40)
        
        # Multi-subnet verification
        no_csv_files = len(multi_no_csv.get('files_created', []))
        with_csv_files = len(multi_with_csv.get('files_created', []))
        print(f"Multi-subnet: No CSV={no_csv_files} files, With CSV={with_csv_files} files")
        
        # Single subnet verification
        single_no_file = 'file_path' in single_no_csv
        single_with_file = 'file_path' in single_with_csv
        print(f"Single subnet: No CSV={single_no_file}, With CSV={single_with_file}")
        
        # Data availability verification
        multi_data_available = len(multi_no_csv.get('subnet_data', {})) > 0
        single_data_available = len(single_no_csv.get('data', [])) > 0
        print(f"Data in memory: Multi-subnet={multi_data_available}, Single={single_data_available}")
        
        if passed == total and no_csv_files == 0 and with_csv_files > 0:
            print("\n🎉 ALL TESTS PASSED - CSV optional functionality working correctly!")
        else:
            print("\n⚠️  Some tests failed or CSV behavior not as expected")
            
    except Exception as e:
        print(f"\n❌ Test execution failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
