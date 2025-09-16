#!/usr/bin/env python3
"""
Core TaoStats API integration test - no external dependencies.
Tests the actual API endpoints from scratch.md with proper URLs.
"""

import sys
import os
import requests
import time
import json

def test_taostats_api_endpoints():
    """Test TaoStats API endpoints with correct URLs from scratch.md."""
    print("🌐 Testing TaoStats API Endpoints (from scratch.md)")
    print("=" * 50)
    
    # Test cases based on scratch.md
    test_cases = [
        {
            "name": "Liquidity Distribution",
            "url": "https://api.taostats.io/api/dtao/liquidity/distribution/v1",
            "params": {"netuid": 1, "num_points": 10}
        },
        {
            "name": "Liquidity Positions", 
            "url": "https://api.taostats.io/api/dtao/liquidity/positions/v1",
            "params": {"netuid": 1, "status": "open", "limit": 5}
        },
        {
            "name": "Position Events",
            "url": "https://api.taostats.io/api/dtao/liquidity/events/v1", 
            "params": {"netuid": 1, "limit": 5}
        },
        {
            "name": "TradingView History",
            "url": "https://api.taostats.io/api/dtao/tradingview/history/v1",
            "params": {"symbol": "TAO", "resolution": "1h", "limit": 5}
        },
        {
            "name": "Account History",
            "url": "https://api.taostats.io/api/dtao/account/history/v1",
            "params": {"address": "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY", "limit": 5}
        },
        {
            "name": "Stake Balance History", 
            "url": "https://api.taostats.io/api/dtao/stake/balance/history/v1",
            "params": {"address": "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY", "limit": 5}
        }
    ]
    
    results = {}
    
    for test_case in test_cases:
        name = test_case["name"]
        url = test_case["url"]
        params = test_case["params"]
        
        print(f"\n📍 Testing: {name}")
        print(f"   URL: {url}")
        print(f"   Params: {params}")
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            result = {
                "status_code": response.status_code,
                "success": response.status_code == 200,
                "content_length": len(response.content),
                "response_time": response.elapsed.total_seconds()
            }
            
            if response.status_code == 200:
                print(f"   ✅ Success: {response.status_code} ({len(response.content)} bytes)")
                
                # Try to parse JSON and show structure
                try:
                    data = response.json()
                    if isinstance(data, dict):
                        keys = list(data.keys())[:5]
                        print(f"   📊 JSON keys: {keys}")
                        
                        # Show some sample data structure
                        for key in keys[:2]:
                            value = data[key]
                            if isinstance(value, list) and len(value) > 0:
                                print(f"   📋 {key}: array with {len(value)} items")
                                if isinstance(value[0], dict):
                                    print(f"      Sample keys: {list(value[0].keys())[:3]}")
                            elif isinstance(value, (int, float, str)):
                                print(f"   📋 {key}: {value}")
                                
                    elif isinstance(data, list):
                        print(f"   📊 Array length: {len(data)}")
                        if len(data) > 0 and isinstance(data[0], dict):
                            print(f"   📋 Item keys: {list(data[0].keys())[:5]}")
                            
                    result["data_structure"] = "valid_json"
                    result["data_type"] = type(data).__name__
                    result["data_size"] = len(data) if isinstance(data, (list, dict)) else 1
                    
                except json.JSONDecodeError:
                    print(f"   ⚠️  Non-JSON response")
                    result["data_structure"] = "non_json"
                    
            else:
                print(f"   ❌ Failed: {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   📋 Error: {error_data}")
                    result["error_data"] = error_data
                except:
                    print(f"   📋 Error text: {response.text[:200]}")
                    result["error_text"] = response.text[:200]
            
            results[name] = result
            time.sleep(1)  # Rate limiting
            
        except Exception as e:
            print(f"   ❌ Exception: {e}")
            results[name] = {"success": False, "error": str(e)}
    
    return results

def test_core_functionality():
    """Test core functionality without external dependencies."""
    print("\n🔧 Testing Core Functionality")
    print("=" * 30)
    
    # Test basic imports that should work
    import_tests = {
        "requests": False,
        "json": False,
        "time": False,
        "os": False,
        "sys": False
    }
    
    for module in import_tests.keys():
        try:
            __import__(module)
            import_tests[module] = True
            print(f"   ✅ {module}: Available")
        except ImportError:
            print(f"   ❌ {module}: Not available")
    
    # Test basic API call function
    def make_api_call(url, params=None):
        """Basic API call function."""
        try:
            response = requests.get(url, params=params, timeout=10)
            return {
                "success": response.status_code == 200,
                "status_code": response.status_code,
                "data": response.json() if response.status_code == 200 else None,
                "error": response.text if response.status_code != 200 else None
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # Test the function
    print(f"\n   🧪 Testing API call function...")
    test_result = make_api_call(
        "https://api.taostats.io/api/dtao/liquidity/distribution/v1",
        {"netuid": 1, "num_points": 5}
    )
    
    if test_result["success"]:
        print(f"   ✅ API call function works")
        return True
    else:
        print(f"   ❌ API call function failed: {test_result.get('error', 'Unknown')}")
        return False

def create_working_tools():
    """Create simplified working versions of the tools."""
    print("\n🛠️  Creating Working Tool Examples")
    print("=" * 35)
    
    # Simple liquidity distribution function
    def fetch_liquidity_distribution_simple(netuid, num_points=200):
        """Simplified liquidity distribution fetch."""
        url = "https://api.taostats.io/api/dtao/liquidity/distribution/v1"
        params = {"netuid": netuid, "num_points": num_points}
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "netuid": netuid,
                    "liquidity_distribution": data,
                    "total_points": len(data) if isinstance(data, list) else 0,
                    "timestamp": time.time()
                }
            else:
                return {
                    "success": False,
                    "error": f"API returned {response.status_code}: {response.text[:200]}"
                }
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # Test the simplified function
    print("   🧪 Testing simplified liquidity distribution...")
    result = fetch_liquidity_distribution_simple(netuid=1, num_points=5)
    
    if result["success"]:
        print(f"   ✅ Function works: {result['total_points']} data points")
        
        # Show sample data structure
        if result.get("liquidity_distribution") and isinstance(result["liquidity_distribution"], list):
            sample = result["liquidity_distribution"][0] if result["liquidity_distribution"] else {}
            print(f"   📊 Sample data keys: {list(sample.keys()) if isinstance(sample, dict) else 'N/A'}")
        
        return True
    else:
        print(f"   ❌ Function failed: {result.get('error', 'Unknown')}")
        return False

def main():
    """Run all tests."""
    print("🚀 TaoStats Integration - Core Functionality Test")
    print("=" * 55)
    
    # Test 1: API Endpoints
    api_results = test_taostats_api_endpoints()
    
    # Test 2: Core Functionality  
    core_working = test_core_functionality()
    
    # Test 3: Working Tools
    tools_working = create_working_tools()
    
    # Summary
    print("\n" + "=" * 55)
    print("📋 Test Results Summary")
    print("=" * 25)
    
    # API Results
    api_success = sum(1 for r in api_results.values() if r.get('success', False))
    total_apis = len(api_results)
    print(f"🌐 API Endpoints: {api_success}/{total_apis} working ({(api_success/total_apis)*100:.1f}%)")
    
    # Show working endpoints
    working_endpoints = [name for name, result in api_results.items() if result.get('success', False)]
    if working_endpoints:
        print(f"   ✅ Working: {', '.join(working_endpoints)}")
    
    failing_endpoints = [name for name, result in api_results.items() if not result.get('success', False)]
    if failing_endpoints:
        print(f"   ❌ Failing: {', '.join(failing_endpoints)}")
    
    # Core functionality
    print(f"🔧 Core Functions: {'✅ Working' if core_working else '❌ Failed'}")
    print(f"🛠️  Tool Examples: {'✅ Working' if tools_working else '❌ Failed'}")
    
    # Overall assessment
    total_components = total_apis + 2  # APIs + core + tools
    working_components = api_success + (1 if core_working else 0) + (1 if tools_working else 0)
    
    success_rate = (working_components / total_components) * 100
    print(f"\n🎯 Overall Success: {working_components}/{total_components} ({success_rate:.1f}%)")
    
    if success_rate >= 80:
        print("🎉 Integration is working well! Ready for production.")
    elif success_rate >= 50:
        print("⚠️  Integration partially working. Some endpoints may need attention.")
    else:
        print("❌ Integration needs work. Check API endpoints and connectivity.")
    
    # Recommendations
    print(f"\n💡 Recommendations:")
    if api_success > 0:
        print(f"   • Focus on working endpoints: {', '.join(working_endpoints)}")
    if failing_endpoints:
        print(f"   • Investigate failing endpoints: {', '.join(failing_endpoints[:3])}")
    if core_working and tools_working:
        print(f"   • Core functionality is solid - can build full integration")
    
    return success_rate >= 50

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
