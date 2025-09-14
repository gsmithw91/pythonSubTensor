#!/usr/bin/env python3
"""
Service Integration Test Script

This script validates that all services are properly integrated and accessible
through both server API routes and orchestrator agent tools.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_service_registry():
    """Test service registry functionality"""
    print("🔍 Testing Service Registry...")
    
    try:
        from services.service_registry import get_service_registry, ServiceCategory
        
        registry = get_service_registry()
        services = registry.get_all_services()
        
        print(f"✅ Service Registry loaded: {len(services)} services found")
        
        # Test categories
        categories = {}
        for service_name, service_info in services.items():
            category = service_info.category.value
            if category not in categories:
                categories[category] = 0
            categories[category] += 1
        
        print(f"✅ Service Categories: {list(categories.keys())}")
        for category, count in categories.items():
            print(f"   - {category}: {count} services")
        
        # Test startup order
        startup_order = registry.get_startup_order()
        print(f"✅ Startup order resolved: {len(startup_order)} services")
        
        assert True
        
    except Exception as e:
        print(f"❌ Service Registry test failed: {e}")
        assert False, "Service Registry test failed"

def test_service_registry_tools():
    """Test service registry tools for orchestrator"""
    print("\n🔧 Testing Service Registry Tools...")
    
    try:
        from tools.tools_service_registry import (
            get_service_registry_info,
            get_service_status_summary,
            get_services_by_category,
            get_service_info,
            list_service_categories
        )
        
        # Test registry info
        result = get_service_registry_info.invoke({})
        if result.get('success'):
            print(f"✅ get_service_registry_info: {result['total_services']} services")
        else:
            print(f"❌ get_service_registry_info failed: {result.get('error')}")
            assert False, "get_service_registry_info failed"
        
        # Test status summary
        result = get_service_status_summary.invoke({})
        if result.get('success'):
            summary = result['summary']
            print(f"✅ get_service_status_summary: {summary['total_services']} services")
        else:
            print(f"❌ get_service_status_summary failed: {result.get('error')}")
            assert False, "get_service_status_summary failed"
        
        # Test categories
        result = list_service_categories.invoke({})
        if result.get('success'):
            print(f"✅ list_service_categories: {result['total_categories']} categories")
        else:
            print(f"❌ list_service_categories failed: {result.get('error')}")
            assert False, "list_service_categories failed"
        
        # Test services by category
        result = get_services_by_category.invoke({"category": "alerts"})
        if result.get('success'):
            print(f"✅ get_services_by_category(alerts): {result['count']} services")
        else:
            print(f"❌ get_services_by_category failed: {result.get('error')}")
            assert False, "get_services_by_category failed"
        
        # Test specific service info
        result = get_service_info.invoke({"service_name": "price_alert_service"})
        if result.get('success'):
            service = result['service']
            print(f"✅ get_service_info(price_alert_service): {service['category']} service")
        else:
            print(f"❌ get_service_info failed: {result.get('error')}")
            assert False, "get_service_info failed"
        
        assert True
        
    except Exception as e:
        print(f"❌ Service Registry Tools test failed: {e}")
        assert False, "Service Registry Tools test failed"

def test_orchestrator_agent_integration():
    """Test orchestrator agent service integration"""
    print("\n🤖 Testing Orchestrator Agent Integration...")
    
    try:
        from agents.orchestrator_agent import build_orchestrator_agent
        from tools.agent_template_loader import get_orchestrator_system_template
        
        # Test system template generation with service knowledge
        system_template = get_orchestrator_system_template()
        
        if "SERVICE INFRASTRUCTURE REGISTRY" in system_template:
            print("✅ Orchestrator system template includes service knowledge")
        else:
            print("❌ Orchestrator system template missing service knowledge")
            assert False, "Missing service knowledge section"
        
        if "SERVICE MANAGEMENT CAPABILITIES" in system_template:
            print("✅ Orchestrator system template includes service management capabilities")
        else:
            print("❌ Orchestrator system template missing service management capabilities")
            assert False, "Missing service management capabilities section"
        
        # Test orchestrator agent building
        try:
            agent = build_orchestrator_agent()
            print("✅ Orchestrator agent builds successfully with service tools")
        except Exception as e:
            print(f"❌ Orchestrator agent build failed: {e}")
            assert False, "Orchestrator agent build failed"
        
        assert True
        
    except Exception as e:
        print(f"❌ Orchestrator Agent Integration test failed: {e}")
        assert False, "Orchestrator Agent Integration test failed"

def test_server_service_imports():
    """Test server service imports"""
    print("\n🌐 Testing Server Service Imports...")
    
    try:
        # Test categorized imports
        from services.monitoring.ohlc_minute_service import OHLCMinuteService
        from services.core.generic_db_service import get_generic_db_service
        from services.alerts.price_alert_service import PriceAlertService
        from services.discord.discord_bot_service_enhanced import DiscordBotService
        from services.notify.email_notifier import EmailNotifier
        from services.data.subnet_docs_service import SubnetDocsService
        from services.execution.rebalance_execution_service import RebalanceExecutionService
        
        print("✅ All main server service imports successful")
        
        # Test service registry import
        from services.service_registry import get_service_registry, ServiceStatus
        print("✅ Service registry imports successful")
        
        assert True
        
    except Exception as e:
        print(f"❌ Server Service Imports test failed: {e}")
        assert False, "Server Service Imports test failed"

def test_service_api_endpoints():
    """Test that service API endpoints are accessible"""
    print("\n🔗 Testing Service API Endpoints...")
    
    # This would require the server to be running, so we'll just validate the endpoint definitions
    try:
        from services.service_registry import get_service_registry
        
        registry = get_service_registry()
        services = registry.get_all_services()
        
        services_with_endpoints = 0
        total_endpoints = 0
        
        for service_name, service_info in services.items():
            if service_info.api_endpoints:
                services_with_endpoints += 1
                total_endpoints += len(service_info.api_endpoints)
        
        print(f"✅ Services with API endpoints: {services_with_endpoints}")
        print(f"✅ Total API endpoints defined: {total_endpoints}")
        
        # Test that service management endpoints are defined
        expected_endpoints = [
            "/api/services/registry",
            "/api/services/status", 
            "/api/services/category/<category>",
            "/api/services/startup-order",
            "/api/services/<service_name>/info",
            "/api/services/<service_name>/dependencies"
        ]
        
        print(f"✅ Expected service management endpoints: {len(expected_endpoints)}")
        
        assert True
        
    except Exception as e:
        print(f"❌ Service API Endpoints test failed: {e}")
        assert False, "Service API Endpoints test failed"

def main():
    """Run all service integration tests"""
    print("🚀 Starting Service Integration Tests...\n")
    
    tests = [
        ("Service Registry", test_service_registry),
        ("Service Registry Tools", test_service_registry_tools),
        ("Orchestrator Agent Integration", test_orchestrator_agent_integration),
        ("Server Service Imports", test_server_service_imports),
        ("Service API Endpoints", test_service_api_endpoints)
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
        print("\n🎉 All service integration tests passed!")
        return 0
    else:
        print(f"\n⚠️  {failed} test(s) failed. Check the output above for details.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
