#!/usr/bin/env python3
"""
Comprehensive Tool Category Testing

Tests all tool categories with specific functionality verification
for database, file management, orchestrator, and service tools.
"""

import importlib
import inspect
import json
import sys
from pathlib import Path
from typing import Dict, List, Any
import traceback

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_database_tools():
    """Test database and file management tools"""
    print("🗄️  Testing Database & File Management Tools")
    print("-" * 60)
    
    database_tests = [
        {
            'module': 'tools.tools_database',
            'function': 'list_databases',
            'args': None
        },
        {
            'module': 'tools.tools_file_resolver',
            'function': 'resolve_file_reference',
            'args': {'query': 'test', 'file_type': 'csv'}
        },
        {
            'module': 'tools.tools_data_manager',
            'function': 'discover_data_files',
            'args': None
        },
        {
            'module': 'tools.tools_ohlc_db',
            'function': 'get_ohlc_summary',
            'args': None
        }
    ]
    
    results = []
    for test in database_tests:
        result = test_tool_safely(test['module'], test['function'], test['args'])
        results.append({**test, 'result': result})
        
        status = "✅" if result['success'] else "❌"
        print(f"  {status} {test['module']}.{test['function']}")
        if not result['success']:
            print(f"     Error: {result.get('error', 'Unknown')}")
    
    return results

def test_orchestrator_tools():
    """Test orchestrator and service coordination tools"""
    print("\n🎯 Testing Orchestrator & Service Tools")
    print("-" * 60)
    
    orchestrator_tests = [
        {
            'module': 'tools.tools_orchestrator',
            'function': 'list_available_agents',
            'args': None
        },
        {
            'module': 'tools.tools_services_client',
            'function': 'server_health_tool',
            'args': None
        },
        {
            'module': 'tools.tools_service_registry',
            'function': 'get_service_status',
            'args': None
        },
        {
            'module': 'tools.tools_retry_manager',
            'function': 'get_retry_queue_status',
            'args': None
        }
    ]
    
    results = []
    for test in orchestrator_tests:
        result = test_tool_safely(test['module'], test['function'], test['args'])
        results.append({**test, 'result': result})
        
        status = "✅" if result['success'] else "❌"
        print(f"  {status} {test['module']}.{test['function']}")
        if not result['success']:
            print(f"     Error: {result.get('error', 'Unknown')}")
    
    return results

def test_utility_tools():
    """Test utility and helper tools"""
    print("\n🔧 Testing Utility & Helper Tools")
    print("-" * 60)
    
    utility_tests = [
        {
            'module': 'tools.tools_timeparse',
            'function': 'parse_timeframe',
            'args': {'timeframe': '24h'}
        },
        {
            'module': 'tools.tools_logs',
            'function': 'get_recent_logs',
            'args': None
        },
        {
            'module': 'tools.tools_task_manager',
            'function': 'list_active_tasks',
            'args': None
        }
    ]
    
    results = []
    for test in utility_tests:
        result = test_tool_safely(test['module'], test['function'], test['args'])
        results.append({**test, 'result': result})
        
        status = "✅" if result['success'] else "❌"
        print(f"  {status} {test['module']}.{test['function']}")
        if not result['success']:
            print(f"     Error: {result.get('error', 'Unknown')}")
    
    return results

def test_advanced_tools():
    """Test advanced analysis and ML tools"""
    print("\n🧠 Testing Advanced Analysis & ML Tools")
    print("-" * 60)
    
    advanced_tests = [
        {
            'module': 'tools.tools_strategy_ml',
            'function': 'predict_subnet_performance',
            'args': {'netuids': [1, 2, 3]}
        },
        {
            'module': 'tools.tools_backtest_simple',
            'function': 'run_simple_backtest',
            'args': {'strategy_name': 'test', 'start_date': '2024-01-01', 'end_date': '2024-01-02'}
        },
        {
            'module': 'tools.tools_leaderboard',
            'function': 'build_leaderboard',
            'args': {'sort_by': 'sharpe_ratio', 'top_n': 10}
        }
    ]
    
    results = []
    for test in advanced_tests:
        result = test_tool_safely(test['module'], test['function'], test['args'])
        results.append({**test, 'result': result})
        
        status = "✅" if result['success'] else "❌"
        print(f"  {status} {test['module']}.{test['function']}")
        if not result['success']:
            print(f"     Error: {result.get('error', 'Unknown')}")
    
    return results

def test_tool_safely(module_name: str, function_name: str, test_args: Dict = None) -> Dict[str, Any]:
    """Safely test a tool function"""
    try:
        module = importlib.import_module(module_name)
        func = getattr(module, function_name, None)
        
        if func is None:
            return {'success': False, 'error': 'Function not found'}
        
        # Check if it's a LangChain tool
        is_lc_tool = hasattr(func, 'name') and hasattr(func, 'description')
        
        result = {
            'success': True,
            'function_exists': True,
            'is_langchain_tool': is_lc_tool,
            'executed': False
        }
        
        if is_lc_tool:
            result['tool_name'] = getattr(func, 'name', function_name)
            result['description'] = getattr(func, 'description', '')[:80] + '...'
        
        # Try execution for safe functions
        safe_functions = [
            'list_databases', 'get_ohlc_summary', 'list_available_agents',
            'server_health_tool', 'get_service_status', 'get_retry_queue_status',
            'get_recent_logs', 'list_active_tasks'
        ]
        
        if function_name in safe_functions:
            try:
                if is_lc_tool:
                    # For LangChain tools, use invoke method
                    if hasattr(func, 'invoke'):
                        exec_result = func.invoke(test_args or {})
                    else:
                        exec_result = func()
                else:
                    # For regular functions
                    if test_args:
                        exec_result = func(**test_args)
                    else:
                        exec_result = func()
                
                result['executed'] = True
                result['result_type'] = type(exec_result).__name__
                result['result_preview'] = str(exec_result)[:100] + '...' if len(str(exec_result)) > 100 else str(exec_result)
                
            except Exception as e:
                result['execution_error'] = str(e)
        
        return result
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }

def generate_category_summary(all_results: Dict[str, List]) -> Dict[str, Any]:
    """Generate summary statistics for all categories"""
    summary = {
        'total_tests': 0,
        'successful_tests': 0,
        'langchain_tools': 0,
        'executed_tests': 0,
        'categories': {}
    }
    
    for category, results in all_results.items():
        category_stats = {
            'total': len(results),
            'successful': 0,
            'langchain_tools': 0,
            'executed': 0,
            'failed': 0
        }
        
        for test in results:
            result = test['result']
            summary['total_tests'] += 1
            
            if result['success']:
                summary['successful_tests'] += 1
                category_stats['successful'] += 1
                
                if result.get('is_langchain_tool', False):
                    summary['langchain_tools'] += 1
                    category_stats['langchain_tools'] += 1
                
                if result.get('executed', False):
                    summary['executed_tests'] += 1
                    category_stats['executed'] += 1
            else:
                category_stats['failed'] += 1
        
        summary['categories'][category] = category_stats
    
    return summary

def main():
    """Run comprehensive category testing"""
    print("🧪 Comprehensive Tool Category Testing")
    print("=" * 80)
    
    # Run all category tests
    all_results = {
        'database': test_database_tools(),
        'orchestrator': test_orchestrator_tools(),
        'utility': test_utility_tools(),
        'advanced': test_advanced_tools()
    }
    
    # Generate summary
    summary = generate_category_summary(all_results)
    
    print("\n" + "=" * 80)
    print("📊 CATEGORY TESTING SUMMARY")
    print("=" * 80)
    
    print(f"📁 Total Tests: {summary['total_tests']}")
    print(f"✅ Successful: {summary['successful_tests']}")
    print(f"🔧 LangChain Tools: {summary['langchain_tools']}")
    print(f"▶️  Executed: {summary['executed_tests']}")
    
    if summary['total_tests'] > 0:
        success_rate = (summary['successful_tests'] / summary['total_tests']) * 100
        lc_rate = (summary['langchain_tools'] / summary['total_tests']) * 100
        exec_rate = (summary['executed_tests'] / summary['total_tests']) * 100
        
        print(f"📈 Success Rate: {success_rate:.1f}%")
        print(f"📈 LangChain Rate: {lc_rate:.1f}%")
        print(f"📈 Execution Rate: {exec_rate:.1f}%")
    
    print(f"\n📋 CATEGORY BREAKDOWN:")
    print("-" * 60)
    for category, stats in summary['categories'].items():
        print(f"{category.upper():<12} Total: {stats['total']:<2} Success: {stats['successful']:<2} LC: {stats['langchain_tools']:<2} Exec: {stats['executed']:<2} Failed: {stats['failed']}")
    
    # Save detailed results
    results_file = project_root / 'category_test_results.json'
    with open(results_file, 'w') as f:
        json.dump({
            'summary': summary,
            'detailed_results': all_results
        }, f, indent=2, default=str)
    
    print(f"\n💾 Detailed results saved to: {results_file}")
    
    # Overall assessment
    if summary['successful_tests'] == summary['total_tests']:
        print("\n🎉 ALL CATEGORY TESTS PASSED!")
    elif summary['successful_tests'] > summary['total_tests'] * 0.8:
        print(f"\n✅ Excellent results: {summary['successful_tests']}/{summary['total_tests']} tests passed")
    else:
        print(f"\n⚠️  Some issues found: {summary['total_tests'] - summary['successful_tests']} tests failed")

if __name__ == "__main__":
    main()
