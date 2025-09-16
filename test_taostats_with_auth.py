#!/usr/bin/env python3
"""
Test TaoStats integration with authentication from .env file.
"""

import sys
import os
import requests
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to path
sys.path.append('/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor')

def test_taostats_with_auth():
    """Test TaoStats API with authentication."""
    print("🔐 Testing TaoStats API with Authentication")
    print("=" * 45)
    
    # Check for API key
    api_key = os.getenv('TAOSTATS_API_KEY')
    if not api_key:
        print("❌ TAOSTATS_API_KEY not found in environment")
        return False
    
    print(f"✅ API Key found: {api_key[:10]}...{api_key[-4:] if len(api_key) > 14 else api_key}")
    
    # Test endpoints with authentication
    base_url = "https://api.taostats.io/api"
    headers = {
        "accept": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    test_cases = [
        {
            "name": "Liquidity Distribution",
            "endpoint": "/dtao/liquidity/distribution/v1",
            "params": {"netuid": 1, "num_points": 5}
        },
        {
            "name": "Liquidity Positions", 
            "endpoint": "/dtao/liquidity/positions/v1",
            "params": {"netuid": 1, "status": "open", "limit": 3}
        },
        {
            "name": "TradingView History",
            "endpoint": "/dtao/tradingview/history/v1",
            "params": {"symbol": "TAO", "resolution": "1h", "limit": 3}
        }
    ]
    
    results = {}
    
    for test_case in test_cases:
        name = test_case["name"]
        endpoint = test_case["endpoint"]
        params = test_case["params"]
        
        print(f"\n📍 Testing: {name}")
        
        try:
            url = f"{base_url}{endpoint}"
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ Success! Data type: {type(data).__name__}")
                
                if isinstance(data, list):
                    print(f"   📊 Array length: {len(data)}")
                    if len(data) > 0 and isinstance(data[0], dict):
                        print(f"   🔑 Sample keys: {list(data[0].keys())[:3]}")
                elif isinstance(data, dict):
                    print(f"   🔑 Keys: {list(data.keys())[:5]}")
                
                results[name] = {"success": True, "data_count": len(data) if isinstance(data, (list, dict)) else 1}
                
            else:
                print(f"   ❌ Failed: {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   📋 Error: {error_data}")
                except:
                    print(f"   📋 Error text: {response.text[:100]}")
                
                results[name] = {"success": False, "status_code": response.status_code}
            
            time.sleep(1)  # Rate limiting
            
        except Exception as e:
            print(f"   ❌ Exception: {e}")
            results[name] = {"success": False, "error": str(e)}
    
    return results

def test_tools_with_auth():
    """Test the actual tools with authentication."""
    print("\n🔧 Testing Tools with Authentication")
    print("=" * 35)
    
    try:
        # Test liquidity tools
        from tools.tools_liquidity import fetch_liquidity_distribution
        
        print("📊 Testing liquidity distribution tool...")
        result = fetch_liquidity_distribution(netuid=1, num_points=5)
        
        if result.get("success"):
            print("   ✅ Liquidity distribution tool working!")
            print(f"   📈 Total liquidity: {result.get('total_liquidity', 'N/A')}")
            dist_data = result.get('liquidity_distribution', [])
            print(f"   📊 Distribution points: {len(dist_data)}")
            return True
        else:
            print(f"   ❌ Tool failed: {result.get('error', 'Unknown error')}")
            return False
            
    except Exception as e:
        print(f"   ❌ Tool import/execution error: {e}")
        return False

def main():
    """Run authentication tests."""
    print("🚀 TaoStats Integration - Authentication Test")
    print("=" * 50)
    
    # Test 1: Direct API calls with auth
    api_results = test_taostats_with_auth()
    
    if not api_results:
        print("\n❌ Cannot proceed without API key")
        return False
    
    # Test 2: Tool integration
    tools_working = test_tools_with_auth()
    
    # Summary
    print("\n" + "=" * 50)
    print("📋 Authentication Test Results")
    print("=" * 30)
    
    if api_results:
        api_success = sum(1 for r in api_results.values() if r.get('success', False))
        total_apis = len(api_results)
        print(f"🌐 API Endpoints: {api_success}/{total_apis} working ({(api_success/total_apis)*100:.1f}%)")
        
        working_endpoints = [name for name, result in api_results.items() if result.get('success', False)]
        if working_endpoints:
            print(f"   ✅ Working: {', '.join(working_endpoints)}")
    
    print(f"🔧 Tool Integration: {'✅ Working' if tools_working else '❌ Failed'}")
    
    # Overall assessment
    if api_results:
        api_success_rate = sum(1 for r in api_results.values() if r.get('success', False)) / len(api_results)
        overall_success = api_success_rate >= 0.5 and tools_working
        
        if overall_success:
            print("\n🎉 TaoStats integration is working with authentication!")
            print("💡 Ready to proceed with full integration testing")
        else:
            print("\n⚠️  Some components need attention")
            print("💡 Check API endpoints and tool implementations")
        
        return overall_success
    
    return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
