#!/usr/bin/env python3
"""
Simplified TaoStats API integration test.
Tests core functionality without complex dependencies.
"""

import sys
import os
import requests
import time
import json

# Add project root to path
sys.path.append('/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor')

def test_taostats_api_connectivity():
    """Test direct TaoStats API connectivity."""
    print("🌐 Testing TaoStats API Connectivity...")
    
    base_url = "https://api.taostats.io/api"
    
    # Test endpoints
    endpoints = [
        "/subnets",
        "/subnets/1/liquidity-distribution",
        "/subnets/1/liquidity-positions",
    ]
    
    results = {}
    
    for endpoint in endpoints:
        try:
            url = f"{base_url}{endpoint}"
            print(f"  📍 Testing: {endpoint}")
            
            response = requests.get(url, timeout=10)
            
            results[endpoint] = {
                "status_code": response.status_code,
                "success": response.status_code == 200,
                "content_length": len(response.content),
                "response_time": response.elapsed.total_seconds()
            }
            
            if response.status_code == 200:
                print(f"    ✅ Success: {response.status_code} ({len(response.content)} bytes)")
                
                # Try to parse JSON
                try:
                    data = response.json()
                    if isinstance(data, dict):
                        print(f"    📊 JSON keys: {list(data.keys())[:5]}")
                    elif isinstance(data, list):
                        print(f"    📊 Array length: {len(data)}")
                except:
                    print(f"    ⚠️  Non-JSON response")
            else:
                print(f"    ❌ Failed: {response.status_code}")
                
            time.sleep(1)  # Rate limiting
            
        except Exception as e:
            print(f"    ❌ Error: {e}")
            results[endpoint] = {"success": False, "error": str(e)}
    
    return results

def test_basic_tool_imports():
    """Test basic tool imports without execution."""
    print("🧪 Testing Tool Imports...")
    
    import_results = {}
    
    # Test liquidity tools
    try:
        from tools.tools_liquidity import (
            fetch_liquidity_distribution,
            fetch_liquidity_positions
        )
        print("  ✅ Liquidity tools imported successfully")
        import_results['liquidity_tools'] = True
    except Exception as e:
        print(f"  ❌ Liquidity tools import failed: {e}")
        import_results['liquidity_tools'] = False
    
    # Test account history tools
    try:
        from tools.tools_account_history import (
            fetch_position_events,
            fetch_tradingview_history,
            fetch_account_history,
            fetch_stake_balance_history
        )
        print("  ✅ Account history tools imported successfully")
        import_results['account_tools'] = True
    except Exception as e:
        print(f"  ❌ Account history tools import failed: {e}")
        import_results['account_tools'] = False
    
    # Test rate limiting
    try:
        from tools.api_rate_manager import rate_limit
        print("  ✅ Rate limiting imported successfully")
        import_results['rate_limiting'] = True
    except Exception as e:
        print(f"  ❌ Rate limiting import failed: {e}")
        import_results['rate_limiting'] = False
    
    return import_results

def test_tool_execution():
    """Test actual tool execution with real API calls."""
    print("🔧 Testing Tool Execution...")
    
    execution_results = {}
    
    try:
        from tools.tools_liquidity import fetch_liquidity_distribution
        
        print("  📊 Testing liquidity distribution...")
        result = fetch_liquidity_distribution(netuid=1, num_points=10)
        
        execution_results['liquidity_distribution'] = {
            'success': result.get('success', False),
            'has_data': bool(result.get('liquidity_distribution')),
            'total_liquidity': result.get('total_liquidity'),
            'error': result.get('error')
        }
        
        if result.get('success'):
            print(f"    ✅ Success: {result.get('total_liquidity', 'N/A')} total liquidity")
        else:
            print(f"    ❌ Failed: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        print(f"    ❌ Execution error: {e}")
        execution_results['liquidity_distribution'] = {'success': False, 'error': str(e)}
    
    try:
        from tools.tools_account_history import fetch_tradingview_history
        
        print("  📈 Testing TradingView history...")
        result = fetch_tradingview_history(symbol="TAO", resolution="1h", limit=5)
        
        execution_results['tradingview_history'] = {
            'success': result.get('success', False),
            'has_data': bool(result.get('data')),
            'data_count': len(result.get('data', [])),
            'error': result.get('error')
        }
        
        if result.get('success'):
            print(f"    ✅ Success: {len(result.get('data', []))} data points")
        else:
            print(f"    ❌ Failed: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        print(f"    ❌ Execution error: {e}")
        execution_results['tradingview_history'] = {'success': False, 'error': str(e)}
    
    return execution_results

def test_flask_routes():
    """Test Flask route registration."""
    print("🌐 Testing Flask Routes...")
    
    try:
        from server.routes.liquidity import liquidity_bp
        from flask import Flask
        
        app = Flask(__name__)
        app.register_blueprint(liquidity_bp, url_prefix='/api/liquidity')
        
        routes = []
        for rule in app.url_map.iter_rules():
            if 'liquidity' in rule.rule:
                routes.append(rule.rule)
        
        print(f"  ✅ Registered {len(routes)} routes:")
        for route in routes[:5]:  # Show first 5
            print(f"    📍 {route}")
        
        return {'success': True, 'route_count': len(routes)}
        
    except Exception as e:
        print(f"  ❌ Flask routes error: {e}")
        return {'success': False, 'error': str(e)}

def main():
    """Run simplified tests."""
    print("🚀 TaoStats Integration - Simplified Tests")
    print("=" * 50)
    
    # Test 1: API Connectivity
    api_results = test_taostats_api_connectivity()
    print()
    
    # Test 2: Import Tests
    import_results = test_basic_tool_imports()
    print()
    
    # Test 3: Tool Execution (if imports work)
    execution_results = {}
    if import_results.get('liquidity_tools') and import_results.get('rate_limiting'):
        execution_results = test_tool_execution()
        print()
    else:
        print("⚠️  Skipping tool execution tests due to import failures")
        print()
    
    # Test 4: Flask Routes
    flask_results = test_flask_routes()
    print()
    
    # Summary
    print("=" * 50)
    print("📋 Test Summary:")
    
    # API connectivity
    api_success = sum(1 for r in api_results.values() if r.get('success', False))
    print(f"  🌐 API Connectivity: {api_success}/{len(api_results)} endpoints working")
    
    # Imports
    import_success = sum(1 for r in import_results.values() if r)
    print(f"  📦 Tool Imports: {import_success}/{len(import_results)} modules imported")
    
    # Execution
    if execution_results:
        exec_success = sum(1 for r in execution_results.values() if r.get('success', False))
        print(f"  🔧 Tool Execution: {exec_success}/{len(execution_results)} tools working")
    
    # Flask
    flask_success = flask_results.get('success', False)
    print(f"  🌐 Flask Routes: {'✅ Working' if flask_success else '❌ Failed'}")
    
    # Overall assessment
    total_tests = len(api_results) + len(import_results) + len(execution_results) + 1
    total_passed = api_success + import_success + (exec_success if execution_results else 0) + (1 if flask_success else 0)
    
    print(f"\n🎯 Overall: {total_passed}/{total_tests} components working ({(total_passed/total_tests)*100:.1f}%)")
    
    if total_passed >= total_tests * 0.8:
        print("🎉 Integration is mostly working! Ready for production use.")
    elif total_passed >= total_tests * 0.5:
        print("⚠️  Integration partially working. Some components need attention.")
    else:
        print("❌ Integration needs significant work before production use.")
    
    return total_passed >= total_tests * 0.8

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
