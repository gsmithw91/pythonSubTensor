#!/usr/bin/env python3
"""
Core Service Integration Test

Simplified test focusing on essential service integration functionality.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_service_registry_basic():
    """Test basic service registry functionality"""
    print("🔍 Testing Service Registry Basic Functionality...")
    
    try:
        from services.service_registry import ServiceRegistry, ServiceCategory, ServiceStatus
        
        # Create registry instance
        registry = ServiceRegistry()
        
        print(f"✅ Service Registry created successfully")
        
        # Test basic operations
        services = registry.get_all_services()
        print(f"✅ Retrieved {len(services)} services from registry")
        
        # Test categories
        for category in ServiceCategory:
            category_services = registry.get_services_by_category(category)
            print(f"   - {category.value}: {len(category_services)} services")
        
        # Test startup order
        startup_order = registry.get_startup_order()
        print(f"✅ Startup order resolved: {len(startup_order)} services")
        
        assert True
        
    except Exception as e:
        print(f"❌ Service Registry test failed: {e}")
        assert False, "Service Registry test failed"

def test_service_registry_tools_basic():
    """Test basic service registry tools functionality"""
    print("\n🔧 Testing Service Registry Tools Basic...")
    
    try:
        from tools.tools_service_registry import (
            get_service_registry_info,
            list_service_categories
        )
        
        # Test registry info tool
        result = get_service_registry_info.invoke({})
        if result.get('success'):
            print(f"✅ get_service_registry_info: {result['total_services']} services")
        else:
            print(f"❌ get_service_registry_info failed: {result.get('error')}")
            assert False, "get_service_registry_info failed"
        
        # Test categories tool
        result = list_service_categories.invoke({})
        if result.get('success'):
            print(f"✅ list_service_categories: {result['total_categories']} categories")
        else:
            print(f"❌ list_service_categories failed: {result.get('error')}")
            assert False, "list_service_categories failed"
        
        assert True
        
    except Exception as e:
        print(f"❌ Service Registry Tools test failed: {e}")
        assert False, "Service Registry Tools test failed"

def test_orchestrator_service_integration():
    """Test orchestrator agent service integration"""
    print("\n🤖 Testing Orchestrator Service Integration...")
    
    try:
        from tools.agent_template_loader import get_orchestrator_system_template
        
        # Test system template generation with service knowledge
        system_template = get_orchestrator_system_template()
        
        if "SERVICE INFRASTRUCTURE REGISTRY" in system_template:
            print("✅ Orchestrator system template includes service knowledge")
        else:
            print("❌ Orchestrator system template missing service knowledge")
            assert False, "Missing service knowledge in system template"
        
        if "SERVICE MANAGEMENT CAPABILITIES" in system_template:
            print("✅ Orchestrator system template includes service management capabilities")
        else:
            print("⚠️  Orchestrator system template missing service management capabilities section")
        
        # Test orchestrator agent can be built
        try:
            from agents.orchestrator_agent import build_orchestrator_agent
            agent = build_orchestrator_agent()
            print("✅ Orchestrator agent builds successfully with service tools")
        except Exception as e:
            print(f"❌ Orchestrator agent build failed: {e}")
            assert False, "Orchestrator agent build failed"
        
        assert True
        
    except Exception as e:
        print(f"❌ Orchestrator Service Integration test failed: {e}")
        assert False, "Orchestrator Service Integration test failed"

def test_server_service_routes():
    """Test server service route definitions"""
    print("\n🌐 Testing Server Service Route Definitions...")
    
    try:
        # Test that service management routes are defined
        from server.app_enhanced import app
        
        # Get all routes
        routes = []
        for rule in app.url_map.iter_rules():
            routes.append(rule.rule)
        
        # Check for service management routes
        service_routes = [r for r in routes if '/api/services' in r]
        
        if service_routes:
            print(f"✅ Found {len(service_routes)} service management routes")
            for route in service_routes[:5]:  # Show first 5
                print(f"   - {route}")
        else:
            print("❌ No service management routes found")
            assert False, "No service management routes found"
        
        assert True
        
    except Exception as e:
        print(f"❌ Server Service Routes test failed: {e}")
        assert False, "Server Service Routes test failed"

def main():
    """Run core service integration tests"""
    print("🚀 Starting Core Service Integration Tests...\n")
    
    tests = [
        ("Service Registry Basic", test_service_registry_basic),
        ("Service Registry Tools Basic", test_service_registry_tools_basic),
        ("Orchestrator Service Integration", test_orchestrator_service_integration),
        ("Server Service Routes", test_server_service_routes)
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ {test_name} test crashed: {e}")
            failed += 1
    
    print(f"\n📊 Test Results:")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📈 Success Rate: {passed/(passed+failed)*100:.1f}%")
    
    if failed == 0:
        print("\n🎉 All core service integration tests passed!")
        return 0
    else:
        print(f"\n⚠️  {failed} test(s) failed. Check the output above for details.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
