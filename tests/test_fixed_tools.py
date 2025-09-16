#!/usr/bin/env python3
"""
Comprehensive test of fixed tools to verify all missing functions are now available.
Tests the specific functions that were missing and newly added.
"""

import sys
import importlib
import traceback
from typing import Dict, Any, List

def test_fixed_functions():
    """Test all the functions that were fixed/added"""
    
    results = {
        "total_tests": 0,
        "passed": 0,
        "failed": 0,
        "details": []
    }
    
    # Define the fixed functions to test
    fixed_functions = [
        # Data collection tools
        ("tools.tools_tao", "fetch_tao_price"),
        ("tools.tools_taostats", "discover_taostats_subnets"),
        
        # Analysis tools  
        ("tools.tools_returns_quick", "quick_returns_summary"),
        
        # Strategy tools
        ("tools.tools_strategy_enhanced", "generate_enhanced_strategy"),
        
        # Decision tools
        ("tools.tools_decision_enhanced", "validate_execution_feasibility"),
        
        # Database/orchestrator tools
        ("tools.tools_portfolio_db", "get_portfolio_summary"),
        ("tools.tools_service_registry", "list_all_services"),
    ]
    
    print("Testing Fixed Functions")
    print("=" * 50)
    
    for module_name, func_name in fixed_functions:
        results["total_tests"] += 1
        
        try:
            # Import the module
            module = importlib.import_module(module_name)
            
            # Check if function exists
            if hasattr(module, func_name):
                func = getattr(module, func_name)
                
                # Check if it's callable
                if callable(func):
                    # Check if it has LangChain tool attributes
                    is_lc_tool = hasattr(func, 'name') or hasattr(func, 'description') or hasattr(func, 'args_schema')
                    
                    results["passed"] += 1
                    status = "✓ PASS"
                    details = f"Function exists, callable, LangChain: {is_lc_tool}"
                    
                    print(f"{status} {module_name}.{func_name} - {details}")
                    
                else:
                    results["failed"] += 1
                    status = "✗ FAIL"
                    details = "Function exists but not callable"
                    print(f"{status} {module_name}.{func_name} - {details}")
            else:
                results["failed"] += 1
                status = "✗ FAIL"
                details = "Function not found"
                print(f"{status} {module_name}.{func_name} - {details}")
                
        except Exception as e:
            results["failed"] += 1
            status = "✗ ERROR"
            details = f"Import/access error: {str(e)}"
            print(f"{status} {module_name}.{func_name} - {details}")
        
        results["details"].append({
            "module": module_name,
            "function": func_name,
            "status": status,
            "details": details
        })
    
    return results

def test_langchain_integration():
    """Test LangChain integration for key tools"""
    
    print("\n" + "=" * 50)
    print("Testing LangChain Integration")
    print("=" * 50)
    
    # Test modules that should have LangChain tools
    test_modules = [
        "tools.tools_tao",
        "tools.tools_taostats", 
        "tools.tools_returns_quick",
        "tools.tools_strategy_enhanced",
        "tools.tools_decision_enhanced"
    ]
    
    lc_results = {
        "modules_tested": 0,
        "modules_with_lc_tools": 0,
        "total_lc_tools": 0
    }
    
    for module_name in test_modules:
        lc_results["modules_tested"] += 1
        
        try:
            module = importlib.import_module(module_name)
            
            # Count LangChain tools in module
            lc_tools = []
            for attr_name in dir(module):
                if not attr_name.startswith('_'):
                    attr = getattr(module, attr_name)
                    if callable(attr) and (hasattr(attr, 'name') or hasattr(attr, 'description') or hasattr(attr, 'args_schema')):
                        lc_tools.append(attr_name)
            
            if lc_tools:
                lc_results["modules_with_lc_tools"] += 1
                lc_results["total_lc_tools"] += len(lc_tools)
                print(f"✓ {module_name}: {len(lc_tools)} LangChain tools")
                for tool in lc_tools[:3]:  # Show first 3 tools
                    print(f"  - {tool}")
                if len(lc_tools) > 3:
                    print(f"  ... and {len(lc_tools) - 3} more")
            else:
                print(f"✗ {module_name}: No LangChain tools detected")
                
        except Exception as e:
            print(f"✗ {module_name}: Error - {str(e)}")
    
    return lc_results

def main():
    """Run all tests and provide summary"""
    
    print("Bittensor Tools - Fixed Functions Test")
    print("=" * 60)
    
    # Test fixed functions
    fixed_results = test_fixed_functions()
    
    # Test LangChain integration
    lc_results = test_langchain_integration()
    
    # Print summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    print(f"Fixed Functions Test:")
    print(f"  Total Tests: {fixed_results['total_tests']}")
    print(f"  Passed: {fixed_results['passed']}")
    print(f"  Failed: {fixed_results['failed']}")
    print(f"  Success Rate: {(fixed_results['passed'] / fixed_results['total_tests'] * 100):.1f}%")
    
    print(f"\nLangChain Integration:")
    print(f"  Modules Tested: {lc_results['modules_tested']}")
    print(f"  Modules with LC Tools: {lc_results['modules_with_lc_tools']}")
    print(f"  Total LC Tools: {lc_results['total_lc_tools']}")
    print(f"  Integration Rate: {(lc_results['modules_with_lc_tools'] / lc_results['modules_tested'] * 100):.1f}%")
    
    # Overall assessment
    overall_success = (fixed_results['passed'] == fixed_results['total_tests'] and 
                      lc_results['modules_with_lc_tools'] >= lc_results['modules_tested'] * 0.8)
    
    print(f"\nOverall Status: {'✓ SUCCESS' if overall_success else '⚠ NEEDS ATTENTION'}")
    
    if not overall_success:
        print("\nIssues to address:")
        for detail in fixed_results['details']:
            if "✗" in detail['status']:
                print(f"  - {detail['module']}.{detail['function']}: {detail['details']}")
    
    return overall_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
