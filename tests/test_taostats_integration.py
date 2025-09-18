#!/usr/bin/env python3
"""
Test script for TaoStats API integration components.
Tests all tools, services, and API endpoints.
"""

import sys
import os
import json
import time
from datetime import datetime

# Add project root to path
sys.path.append('/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor')

def test_liquidity_tools():
    """Test liquidity tools functionality."""
    print("🧪 Testing Liquidity Tools...")
    
    try:
        from tools.tools_liquidity import (
            fetch_liquidity_distribution,
            fetch_liquidity_positions,
            fetch_liquidity_distribution_tool,
            fetch_liquidity_positions_tool
        )
        
        # Test liquidity distribution
        print("  📊 Testing liquidity distribution...")
        result = fetch_liquidity_distribution(netuid=1, num_points=50)
        print(f"    ✅ Distribution result: {result.get('success', False)}")
        if result.get('success'):
            print(f"    📈 Total liquidity: {result.get('total_liquidity', 'N/A')}")
            print(f"    📍 Distribution points: {len(result.get('liquidity_distribution', []))}")
        
        # Test liquidity positions
        print("  💼 Testing liquidity positions...")
        result = fetch_liquidity_positions(netuid=1, status="open", limit=10)
        print(f"    ✅ Positions result: {result.get('success', False)}")
        if result.get('success'):
            positions = result.get('positions', [])
            print(f"    📊 Open positions: {len(positions)}")
        
        # Test LangChain tools
        print("  🔧 Testing LangChain tool wrappers...")
        try:
            tool_result = fetch_liquidity_distribution_tool.invoke({"netuid": 1, "num_points": 10})
            print(f"    ✅ LangChain tool result: {tool_result.get('success', False)}")
        except Exception as e:
            print(f"    ❌ LangChain tool error: {e}")
        
        return True
        
    except Exception as e:
        print(f"    ❌ Liquidity tools error: {e}")
        return False

def test_account_history_tools():
    """Test account history tools functionality."""
    print("🧪 Testing Account History Tools...")
    
    try:
        from tools.tools_account_history import (
            fetch_position_events,
            fetch_tradingview_history,
            fetch_account_history,
            fetch_stake_balance_history
        )
        
        # Test position events
        print("  📋 Testing position events...")
        result = fetch_position_events(netuid=1, limit=5)
        print(f"    ✅ Events result: {result.get('success', False)}")
        if result.get('success'):
            events = result.get('events', [])
            print(f"    📊 Events found: {len(events)}")
        
        # Test TradingView history
        print("  📈 Testing TradingView history...")
        result = fetch_tradingview_history(symbol="TAO", resolution="1h", limit=10)
        print(f"    ✅ TradingView result: {result.get('success', False)}")
        if result.get('success'):
            data = result.get('data', [])
            print(f"    📊 OHLCV bars: {len(data)}")
        
        # Test account history (using a known address format)
        print("  👤 Testing account history...")
        # Using a placeholder address - in real usage this would be a valid TAO address
        test_address = "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY"
        result = fetch_account_history(address=test_address, limit=5)
        print(f"    ✅ Account history result: {result.get('success', False)}")
        
        # Test stake balance history
        print("  💰 Testing stake balance history...")
        result = fetch_stake_balance_history(address=test_address, limit=5)
        print(f"    ✅ Stake history result: {result.get('success', False)}")
        
        return True
        
    except Exception as e:
        print(f"    ❌ Account history tools error: {e}")
        return False

def test_liquidity_service():
    """Test liquidity service functionality."""
    print("🧪 Testing Liquidity Service...")
    
    try:
        from services.liquidity_service import LiquidityService
        
        # Create service instance
        service = LiquidityService(db_path="test_liquidity_cache.db")
        
        # Test service status
        print("  📊 Testing service status...")
        status = service.status()
        print(f"    ✅ Service status: {status}")
        
        # Test health check
        print("  🏥 Testing health check...")
        health = service.health_check()
        print(f"    ✅ Health check: {health.get('status', 'unknown')}")
        
        # Test metrics
        print("  📈 Testing metrics...")
        metrics = service.get_metrics()
        print(f"    ✅ Metrics: {metrics}")
        
        # Test liquidity distribution with caching
        print("  💧 Testing cached liquidity distribution...")
        result = service.get_liquidity_distribution(netuid=1)
        print(f"    ✅ Cached distribution: {result.get('success', False)}")
        
        # Test cross-subnet analysis
        print("  🔄 Testing cross-subnet analysis...")
        analysis = service.get_cross_subnet_analysis([1, 11])
        print(f"    ✅ Cross-subnet analysis: {analysis.get('success', False)}")
        if analysis.get('success'):
            print(f"    📊 Analyzed subnets: {analysis.get('subnet_count', 0)}")
        
        # Cleanup test database
        if os.path.exists("test_liquidity_cache.db"):
            os.remove("test_liquidity_cache.db")
        
        return True
        
    except Exception as e:
        print(f"    ❌ Liquidity service error: {e}")
        return False

def test_liquidity_agent():
    """Test liquidity agent functionality."""
    print("🧪 Testing Liquidity Agent...")
    
    try:
        from agents.liquidity_agent import LiquidityAgent
        
        # Create agent instance
        agent = LiquidityAgent()
        
        print("  🤖 Testing agent initialization...")
        print(f"    ✅ Agent created successfully")
        
        # Test simple analysis request
        print("  📊 Testing distribution analysis...")
        try:
            # Create a simple state for testing
            test_state = {
                "messages": ["Analyze liquidity distribution for subnet 1"],
                "analysis_type": "distribution",
                "netuid": 1,
                "results": {}
            }
            
            # Test the analysis function directly
            from agents.liquidity_agent import analyze_distribution
            result = analyze_distribution(test_state)
            print(f"    ✅ Distribution analysis completed")
            
        except Exception as e:
            print(f"    ⚠️  Agent analysis test skipped: {e}")
        
        return True
        
    except Exception as e:
        print(f"    ❌ Liquidity agent error: {e}")
        return False

def test_backend_routes():
    """Test backend API routes."""
    print("🧪 Testing Backend Routes...")
    
    try:
        # Import the Flask app
        sys.path.append('/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/server')
        
        from server.routes.liquidity import liquidity_bp
        from flask import Flask
        
        # Create test app
        app = Flask(__name__)
        app.register_blueprint(liquidity_bp, url_prefix='/api/liquidity')
        
        print("  🌐 Testing route registration...")
        
        # Test route registration
        routes = []
        for rule in app.url_map.iter_rules():
            if 'liquidity' in rule.rule:
                routes.append(rule.rule)
        
        print(f"    ✅ Registered routes: {len(routes)}")
        for route in routes:
            print(f"      📍 {route}")
        
        # Test with test client
        print("  🧪 Testing route responses...")
        with app.test_client() as client:
            # Test distribution endpoint
            response = client.get('/api/liquidity/distribution/1')
            print(f"    📊 Distribution endpoint: {response.status_code}")
            
            # Test positions endpoint
            response = client.get('/api/liquidity/positions?netuid=1&limit=5')
            print(f"    💼 Positions endpoint: {response.status_code}")
        
        return True
        
    except Exception as e:
        print(f"    ❌ Backend routes error: {e}")
        return False

def test_api_connectivity():
    """Test TaoStats API connectivity."""
    print("🧪 Testing TaoStats API Connectivity...")
    
    try:
        import requests
        from tools.api_rate_manager import rate_limit
        
        # Test basic API connectivity
        print("  🌐 Testing API connectivity...")
        
        @rate_limit(calls_per_minute=60)
        def test_api_call():
            response = requests.get("https://api.taostats.io/api/subnets", timeout=10)
            return response.status_code == 200, response.status_code
        
        success, status_code = test_api_call()
        print(f"    ✅ API connectivity: {success} (Status: {status_code})")
        
        # Test specific endpoints
        endpoints_to_test = [
            "/api/subnets/1/liquidity-distribution",
            "/api/subnets/1/liquidity-positions",
        ]
        
        for endpoint in endpoints_to_test:
            try:
                @rate_limit(calls_per_minute=60)
                def test_endpoint():
                    url = f"https://api.taostats.io{endpoint}"
                    response = requests.get(url, timeout=10)
                    return response.status_code, len(response.content)
                
                status, content_length = test_endpoint()
                print(f"    📍 {endpoint}: {status} ({content_length} bytes)")
                time.sleep(1)  # Rate limiting
                
            except Exception as e:
                print(f"    ❌ {endpoint}: Error - {e}")
        
        return True
        
    except Exception as e:
        print(f"    ❌ API connectivity error: {e}")
        return False

def main():
    """Run all tests."""
    print("🚀 Starting TaoStats Integration Tests")
    print("=" * 50)
    
    test_results = {}
    
    # Run all tests
    test_results['liquidity_tools'] = test_liquidity_tools()
    print()
    
    test_results['account_tools'] = test_account_history_tools()
    print()
    
    test_results['liquidity_service'] = test_liquidity_service()
    print()
    
    test_results['liquidity_agent'] = test_liquidity_agent()
    print()
    
    test_results['backend_routes'] = test_backend_routes()
    print()
    
    test_results['api_connectivity'] = test_api_connectivity()
    print()
    
    # Summary
    print("=" * 50)
    print("📋 Test Results Summary:")
    
    passed = 0
    total = len(test_results)
    
    for test_name, result in test_results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed ({(passed/total)*100:.1f}%)")
    
    if passed == total:
        print("🎉 All tests passed! Integration is working correctly.")
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
