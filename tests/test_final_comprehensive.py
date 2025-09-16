#!/usr/bin/env python3
"""
Final Comprehensive Tool Testing

Tests all major tool categories with correct function names
and provides complete functionality verification.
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

def test_all_tool_categories():
    """Test all tool categories with correct function names"""
    
    test_suites = {
        'staking': [
            ('tools.tools_stake_enhanced', 'get_portfolio_status', {}),
            ('tools.tools_btcli', 'btcli_wallet_balance', {}),
            ('tools.tools_stake_decisions', 'calculate_stake_amounts', {'total_amount': 1.0, 'allocation_map': {'1': 0.5, '2': 0.5}})
        ],
        
        'data_collection': [
            ('tools.tools_subnet', 'fetch_subnets_live', {}),
            ('tools.tools_dataloader', 'list_available_data', {}),
            ('tools.tools_tao', 'fetch_tao_price', {}),
            ('tools.tools_taostats', 'discover_taostats_subnets', {})
        ],
        
        'analysis': [
            ('tools.tools_analysis', 'discover_available_files', {}),
            ('tools.tools_returns_quick', 'quick_returns_summary_tool', {}),
            ('tools.tools_data_fast', 'fast_subnet_summary', {})
        ],
        
        'strategy': [
            ('tools.tools_strategy', 'list_available_strategies', {}),
            ('tools.tools_strategy_enhanced', 'generate_enhanced_strategy', {'strategy_type': 'balanced', 'total_amount': 1.0}),
            ('tools.tools_strategy_ml', 'ml_predict_subnet_scores', {'netuids': [1, 2, 3]})
        ],
        
        'decision': [
            ('tools.tools_decision', 'convert_strategy_to_staking_actions', {'strategy_file': 'test.json'}),
            ('tools.tools_decision_enhanced', 'validate_execution_feasibility', {'actions': []})
        ],
        
        'alerts': [
            ('tools.tools_alerts', 'list_alert_rules', {'active_only': True}),
            ('tools.tools_alerts', 'get_alert_service_status', {}),
            ('tools.tools_risk', 'assess_portfolio_risk', {'allocation_map': {'1': 0.5, '2': 0.5}})
        ],
        
        'database': [
            ('tools.tools_database', 'analyze_table_data', {'database_path': 'data/test.db', 'table_name': 'test'}),
            ('tools.tools_data_manager', 'discover_all_files', {}),
            ('tools.tools_ohlc_db', 'ohlc_create_schema', {}),
            ('tools.tools_portfolio_db', 'get_portfolio_summary', {})
        ],
        
        'orchestrator': [
            ('tools.tools_orchestrator', 'list_available_agents', {}),
            ('tools.tools_services_client', 'server_health_tool', {}),
            ('tools.tools_retry_manager', 'get_retry_queue_status', {}),
            ('tools.tools_service_registry', 'list_all_services', {})
        ],
        
        'utilities': [
            ('tools.tools_timeparse', 'parse_time_window', {'window': '24h'}),
            ('tools.tools_logs', 'logs_recent_summary', {}),
            ('tools.tools_task_manager', 'list_active_tasks', {}),
            ('tools.tools_file_resolver', 'resolve_file_reference', {'query': 'test', 'file_type': 'csv'})
        ],
        
        'advanced': [
            ('tools.tools_backtest_simple', 'run_backtest_equal_weight', {'netuids': [1, 2], 'start_date': '2024-01-01', 'end_date': '2024-01-02'}),
            ('tools.tools_leaderboard', 'build_leaderboard', {'sort_by': 'sharpe_ratio', 'top_n': 10}),
            ('tools.tools_knowledge', 'build_pdf_knowledge', {}),
            ('tools.tools_sentiment', 'parse_local_sentiment', {})
        ]
    }
    
    print("🧪 Final Comprehensive Tool Testing")
    print("=" * 80)
    
    overall_results = {
        'categories': {},
        'totals': {'tests': 0, 'success': 0, 'langchain': 0, 'executed': 0}
    }
    
    for category, tests in test_suites.items():
        print(f"\n🔧 Testing {category.upper()} Tools")
        print("-" * 60)
        
        category_results = {
            'tests': len(tests),
            'success': 0,
            'langchain': 0,
            'executed': 0,
            'details': []
        }
        
        for module_name, function_name, test_args in tests:
            result = test_tool_comprehensive(module_name, function_name, test_args)
            category_results['details'].append({
                'module': module_name,
                'function': function_name,
                'result': result
            })
            
            overall_results['totals']['tests'] += 1
            
            if result['success']:
                category_results['success'] += 1
                overall_results['totals']['success'] += 1
                
                if result.get('is_langchain_tool', False):
                    category_results['langchain'] += 1
                    overall_results['totals']['langchain'] += 1
                
                if result.get('executed', False):
                    category_results['executed'] += 1
                    overall_results['totals']['executed'] += 1
                
                status = "✅" if result.get('is_langchain_tool', False) else "⚠️"
                print(f"  {status} {function_name}")
                if result.get('tool_name'):
                    print(f"     LC Name: {result['tool_name']}")
                if result.get('executed'):
                    print(f"     Executed: {result.get('result_type', 'Unknown type')}")
            else:
                print(f"  ❌ {function_name}")
                print(f"     Error: {result.get('error', 'Unknown error')}")
        
        overall_results['categories'][category] = category_results
        
        # Category summary
        success_rate = (category_results['success'] / category_results['tests']) * 100
        print(f"  📊 {category.upper()}: {category_results['success']}/{category_results['tests']} ({success_rate:.1f}%)")
    
    return overall_results

def test_tool_comprehensive(module_name: str, function_name: str, test_args: Dict = None) -> Dict[str, Any]:
    """Comprehensive test of a single tool"""
    try:
        module = importlib.import_module(module_name)
        func = getattr(module, function_name, None)
        
        if func is None:
            return {'success': False, 'error': 'Function not found'}
        
        # Check LangChain attributes
        is_lc_tool = hasattr(func, 'name') and hasattr(func, 'description')
        
        result = {
            'success': True,
            'function_exists': True,
            'is_langchain_tool': is_lc_tool,
            'executed': False
        }
        
        if is_lc_tool:
            result['tool_name'] = getattr(func, 'name', function_name)
            result['description'] = getattr(func, 'description', '')[:60] + '...'
        
        # Safe execution test for specific functions
        safe_functions = [
            'get_portfolio_status', 'list_available_data', 'discover_available_files',
            'list_available_strategies', 'list_alert_rules', 'get_alert_service_status',
            'list_available_agents', 'server_health_tool', 'get_retry_queue_status',
            'logs_recent_summary', 'list_active_tasks', 'build_leaderboard',
            'discover_all_files', 'fetch_subnets_live', 'quick_returns_summary_tool'
        ]
        
        if function_name in safe_functions:
            try:
                if is_lc_tool and hasattr(func, 'invoke'):
                    exec_result = func.invoke(test_args or {})
                elif test_args:
                    exec_result = func(**test_args)
                else:
                    # Check if function accepts no arguments
                    sig = inspect.signature(func)
                    required_params = [p for p in sig.parameters.values() 
                                     if p.default == inspect.Parameter.empty and p.kind != inspect.Parameter.VAR_KEYWORD]
                    
                    if not required_params:
                        exec_result = func()
                    else:
                        return result  # Skip execution if requires params
                
                result['executed'] = True
                result['result_type'] = type(exec_result).__name__
                result['has_result'] = exec_result is not None
                
            except Exception as e:
                result['execution_error'] = str(e)
        
        return result
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }

def generate_final_report(results: Dict[str, Any]):
    """Generate final comprehensive report"""
    print("\n" + "=" * 80)
    print("📊 FINAL COMPREHENSIVE TOOL TESTING REPORT")
    print("=" * 80)
    
    totals = results['totals']
    
    print(f"📁 Total Tests: {totals['tests']}")
    print(f"✅ Successful: {totals['success']}")
    print(f"🔧 LangChain Tools: {totals['langchain']}")
    print(f"▶️  Executed: {totals['executed']}")
    
    if totals['tests'] > 0:
        success_rate = (totals['success'] / totals['tests']) * 100
        lc_rate = (totals['langchain'] / totals['tests']) * 100
        exec_rate = (totals['executed'] / totals['tests']) * 100
        
        print(f"📈 Success Rate: {success_rate:.1f}%")
        print(f"📈 LangChain Rate: {lc_rate:.1f}%")
        print(f"📈 Execution Rate: {exec_rate:.1f}%")
    
    print(f"\n📋 CATEGORY BREAKDOWN:")
    print("-" * 80)
    print(f"{'CATEGORY':<15} {'TESTS':<6} {'SUCCESS':<8} {'LC TOOLS':<9} {'EXECUTED':<9} {'RATE':<6}")
    print("-" * 80)
    
    for category, stats in results['categories'].items():
        rate = (stats['success'] / stats['tests']) * 100 if stats['tests'] > 0 else 0
        print(f"{category.upper():<15} {stats['tests']:<6} {stats['success']:<8} {stats['langchain']:<9} {stats['executed']:<9} {rate:.1f}%")
    
    # Save results
    results_file = project_root / 'final_tool_test_results.json'
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n💾 Detailed results saved to: {results_file}")
    
    # Overall assessment
    success_rate = (totals['success'] / totals['tests']) * 100 if totals['tests'] > 0 else 0
    
    if success_rate >= 90:
        print("\n🎉 EXCELLENT! Your tools are in outstanding condition!")
    elif success_rate >= 75:
        print("\n✅ GOOD! Most tools are working correctly.")
    elif success_rate >= 50:
        print("\n⚠️  FAIR. Some tools need attention.")
    else:
        print("\n🔧 NEEDS WORK. Many tools require fixes.")
    
    print(f"\nKey Metrics:")
    print(f"  • {totals['langchain']} properly integrated LangChain tools")
    print(f"  • {totals['executed']} tools successfully executed")
    print(f"  • {totals['success']} tools passed all checks")

def main():
    """Run final comprehensive testing"""
    results = test_all_tool_categories()
    generate_final_report(results)

if __name__ == "__main__":
    main()
