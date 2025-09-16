#!/usr/bin/env python3
"""
Test script for enhanced multi-subnet OHLC backfill functionality.
Demonstrates fetching 15m data for last 12 hours for subnets 15, 18, 25.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.subnetTools import fetch_multi_subnet_ohlc_backfill, fetch_subnet_ohlc_time_range
import json
import time

def test_multi_subnet_backfill():
    """Test the enhanced multi-subnet backfill function."""
    print("🚀 Testing Enhanced Multi-Subnet OHLC Backfill")
    print("=" * 60)
    
    # Test parameters - exactly what the user requested
    subnet_ids = [15, 18, 25]
    hours_back = 12
    resolution = "15m"
    
    print(f"📊 Parameters:")
    print(f"   Subnets: {subnet_ids}")
    print(f"   Time Range: {hours_back} hours back")
    print(f"   Resolution: {resolution}")
    print(f"   Current Time: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
    print()
    
    try:
        # Call the enhanced backfill function
        result = fetch_multi_subnet_ohlc_backfill(
            subnet_ids=subnet_ids,
            hours_back=hours_back,
            resolution=resolution,
            individual_files=True,
            combined_file="multi_subnet_15m_12h_combined.csv"
        )
        
        print("✅ Backfill Results:")
        print(f"   Overall Success: {result['success']}")
        print(f"   Total Rows: {result['total_rows']}")
        print(f"   Files Created: {len(result['files_created'])}")
        print(f"   Errors: {len(result['errors'])}")
        print()
        
        # Print individual subnet results
        print("📈 Individual Subnet Results:")
        for subnet_id in subnet_ids:
            subnet_result = result['subnet_results'].get(subnet_id, {})
            status = "✅" if subnet_result.get('success') else "❌"
            rows = subnet_result.get('rows', 0)
            print(f"   {status} Subnet {subnet_id}: {rows} rows")
            
            if subnet_result.get('first_timestamp') and subnet_result.get('last_timestamp'):
                print(f"      Time Range: {subnet_result['first_timestamp']} → {subnet_result['last_timestamp']}")
        print()
        
        # Print files created
        if result['files_created']:
            print("📁 Files Created:")
            for file_path in result['files_created']:
                print(f"   • {file_path}")
        print()
        
        # Print any errors
        if result['errors']:
            print("⚠️  Errors:")
            for error in result['errors']:
                print(f"   • {error}")
        print()
        
        # Print parameters used
        params = result['parameters']
        print("🔧 Parameters Used:")
        print(f"   Start Time: {params['start_iso']}")
        print(f"   End Time: {params['end_iso']}")
        print(f"   Resolution: {params['resolution']}")
        print()
        
        return result
        
    except Exception as e:
        print(f"❌ Error during backfill: {e}")
        return None

def test_single_subnet_time_range():
    """Test the time range function for a single subnet."""
    print("🎯 Testing Single Subnet Time Range Function")
    print("=" * 60)
    
    # Test with subnet 18, last 6 hours, 15m resolution
    subnet_id = 18
    hours_back = 6
    resolution = "15m"
    
    end_time = int(time.time())
    start_time = end_time - (hours_back * 3600)
    
    print(f"📊 Testing subnet {subnet_id} for {hours_back} hours at {resolution} resolution")
    
    try:
        result = fetch_subnet_ohlc_time_range(
            netuid=subnet_id,
            start_unix=start_time,
            end_unix=end_time,
            resolution=resolution,
            output_file=f"subnet{subnet_id}_test_{resolution}_{hours_back}h.csv"
        )
        
        print(f"✅ Result: {result['success']}")
        print(f"📈 Rows: {result['rows']}")
        
        if result['success']:
            time_range = result['time_range']
            print(f"🕐 Requested: {time_range['start_iso']} → {time_range['end_iso']}")
            print(f"🕐 Actual: {time_range['actual_start']} → {time_range['actual_end']}")
            
            if 'file_path' in result:
                print(f"📁 File: {result['file_path']}")
        else:
            print(f"❌ Error: {result.get('error', 'Unknown error')}")
        
        return result
        
    except Exception as e:
        print(f"❌ Error during single subnet test: {e}")
        return None

def main():
    """Run all tests."""
    print("🧪 Enhanced Subnet OHLC Backfill Tests")
    print("=" * 80)
    print()
    
    # Test 1: Multi-subnet backfill (main functionality)
    multi_result = test_multi_subnet_backfill()
    
    print("\n" + "=" * 80 + "\n")
    
    # Test 2: Single subnet time range
    single_result = test_single_subnet_time_range()
    
    print("\n" + "=" * 80)
    print("🏁 Test Summary")
    print("=" * 80)
    
    if multi_result:
        print(f"✅ Multi-subnet backfill: {multi_result['success']} ({multi_result['total_rows']} total rows)")
    else:
        print("❌ Multi-subnet backfill: Failed")
    
    if single_result:
        print(f"✅ Single subnet test: {single_result['success']} ({single_result['rows']} rows)")
    else:
        print("❌ Single subnet test: Failed")
    
    print("\n🎉 Tests completed!")

if __name__ == "__main__":
    main()
