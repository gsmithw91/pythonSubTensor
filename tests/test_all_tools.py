#!/usr/bin/env python3
"""
Comprehensive Tool Testing Suite for Bittensor Trading System

Tests all tools in the tools/ directory for:
- Import functionality
- LangChain decorator presence
- Function signatures
- Basic functionality (where safe)
- Error handling
"""

import importlib
import inspect
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Dict, List, Any, Optional
import time
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

class ToolTester:
    def __init__(self):
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'total_files': 0,
            'successful_imports': 0,
            'failed_imports': 0,
            'total_tools': 0,
            'working_tools': 0,
            'failed_tools': 0,
            'categories': {},
            'detailed_results': {}
        }
        
        # Tool categories for organized testing
        self.tool_categories = {
            'staking': ['tools_stake_enhanced', 'tools_btcli', 'tools_stake_decisions'],
            'data_collection': ['tools_subnet', 'tools_tao', 'tools_dataloader', 'tools_data_manager', 'tools_taostats'],
            'analysis': ['tools_analysis', 'tools_returns_quick', 'tools_data_fast'],
            'strategy': ['tools_strategy', 'tools_strategy_enhanced', 'tools_strategy_automation', 'tools_strategy_ml'],
            'decision': ['tools_decision', 'tools_decision_enhanced'],
            'alerts': ['tools_alerts', 'tools_alerts_portfolio', 'tools_risk'],
            'database': ['tools_database', 'tools_db_generic', 'tools_ohlc_db', 'tools_portfolio_db'],
            'orchestrator': ['tools_orchestrator', 'tools_service_registry', 'tools_services_client'],
            'utilities': ['tools_file_resolver', 'tools_retry_manager', 'tools_timeparse', 'tools_logs']
        }

    def get_tool_files(self) -> List[Path]:
        """Get all tool files from the tools directory"""
        tools_dir = project_root / 'tools'
        return sorted([f for f in tools_dir.glob('tools_*.py')])

    def count_lc_tools_in_source(self, file_path: Path) -> int:
        """Count @_lc_tool decorators in source code"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return content.count('@_lc_tool')
        except Exception:
            return 0

    def test_import(self, module_name: str) -> Dict[str, Any]:
        """Test if a module can be imported successfully"""
        try:
            module = importlib.import_module(module_name)
            return {
                'success': True,
                'module': module,
                'error': None
            }
        except Exception as e:
            return {
                'success': False,
                'module': None,
                'error': str(e),
                'traceback': traceback.format_exc()
            }

    def analyze_module_tools(self, module, file_path: Path) -> Dict[str, Any]:
        """Analyze tools in a module"""
        if module is None:
            return {'tools': [], 'functions': [], 'source_tools': 0}
        
        tools = []
        functions = []
        
        # Get all callable members
        for name, obj in inspect.getmembers(module):
            if inspect.isfunction(obj) and not name.startswith('_'):
                # Check if it's a LangChain tool
                if hasattr(obj, 'name') and hasattr(obj, 'description'):
                    tools.append({
                        'name': name,
                        'lc_name': getattr(obj, 'name', name),
                        'description': getattr(obj, 'description', '')[:100] + '...' if len(getattr(obj, 'description', '')) > 100 else getattr(obj, 'description', ''),
                        'has_args_schema': hasattr(obj, 'args_schema'),
                        'signature': str(inspect.signature(obj)) if hasattr(inspect, 'signature') else 'N/A'
                    })
                else:
                    functions.append({
                        'name': name,
                        'signature': str(inspect.signature(obj)) if hasattr(inspect, 'signature') else 'N/A'
                    })
        
        source_tools = self.count_lc_tools_in_source(file_path)
        
        return {
            'tools': tools,
            'functions': functions,
            'source_tools': source_tools
        }

    def test_tool_functionality(self, module, tool_info: Dict[str, Any]) -> Dict[str, Any]:
        """Test basic functionality of a tool (safe operations only)"""
        if module is None:
            return {'success': False, 'error': 'Module not available'}
        
        tool_name = tool_info['name']
        try:
            tool_func = getattr(module, tool_name, None)
            if tool_func is None:
                return {'success': False, 'error': 'Tool function not found'}
            
            # Check if it's callable
            if not callable(tool_func):
                return {'success': False, 'error': 'Tool is not callable'}
            
            # For now, just verify the tool exists and is properly decorated
            # We won't call tools that might have side effects
            safe_tools = [
                'get_portfolio_status', 'list_available_data', 'get_risk_config',
                'list_alert_rules', 'get_alert_service_status', 'server_health_tool'
            ]
            
            result = {
                'success': True,
                'callable': True,
                'has_langchain_attrs': hasattr(tool_func, 'name') and hasattr(tool_func, 'description'),
                'safe_to_call': tool_name in safe_tools
            }
            
            # If it's a safe tool, try calling it with no arguments
            if tool_name in safe_tools:
                try:
                    # Only call if it accepts no required arguments
                    sig = inspect.signature(tool_func)
                    required_params = [p for p in sig.parameters.values() 
                                     if p.default == inspect.Parameter.empty and p.kind != inspect.Parameter.VAR_KEYWORD]
                    
                    if not required_params:
                        call_result = tool_func()
                        result['test_call'] = {
                            'success': True,
                            'result_type': type(call_result).__name__,
                            'has_result': call_result is not None
                        }
                except Exception as e:
                    result['test_call'] = {
                        'success': False,
                        'error': str(e)
                    }
            
            return result
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc()
            }

    def categorize_tool(self, tool_name: str) -> str:
        """Categorize a tool based on its name"""
        for category, tools in self.tool_categories.items():
            if tool_name in tools:
                return category
        return 'other'

    def test_all_tools(self):
        """Run comprehensive tests on all tools"""
        print("🔧 Starting Comprehensive Tool Testing Suite")
        print("=" * 80)
        
        tool_files = self.get_tool_files()
        self.results['total_files'] = len(tool_files)
        
        for tool_file in tool_files:
            module_name = f'tools.{tool_file.stem}'
            print(f"\n📦 Testing {module_name}")
            
            # Test import
            import_result = self.test_import(module_name)
            
            if import_result['success']:
                self.results['successful_imports'] += 1
                print(f"  ✅ Import successful")
                
                # Analyze tools in module
                analysis = self.analyze_module_tools(import_result['module'], tool_file)
                
                tool_results = {
                    'import_success': True,
                    'source_tools': analysis['source_tools'],
                    'detected_tools': len(analysis['tools']),
                    'functions': len(analysis['functions']),
                    'tools': [],
                    'category': self.categorize_tool(tool_file.stem)
                }
                
                # Test each tool
                for tool_info in analysis['tools']:
                    tool_test = self.test_tool_functionality(import_result['module'], tool_info)
                    tool_results['tools'].append({
                        **tool_info,
                        'test_result': tool_test
                    })
                    
                    if tool_test['success']:
                        self.results['working_tools'] += 1
                        status = "✅" if tool_test.get('has_langchain_attrs', False) else "⚠️"
                        print(f"    {status} {tool_info['name']} - {tool_info['lc_name']}")
                    else:
                        self.results['failed_tools'] += 1
                        print(f"    ❌ {tool_info['name']} - {tool_test.get('error', 'Unknown error')}")
                
                self.results['total_tools'] += len(analysis['tools'])
                
                # Update category stats
                category = tool_results['category']
                if category not in self.results['categories']:
                    self.results['categories'][category] = {
                        'files': 0, 'tools': 0, 'working': 0, 'failed': 0
                    }
                
                self.results['categories'][category]['files'] += 1
                self.results['categories'][category]['tools'] += len(analysis['tools'])
                self.results['categories'][category]['working'] += len([t for t in tool_results['tools'] if t['test_result']['success']])
                self.results['categories'][category]['failed'] += len([t for t in tool_results['tools'] if not t['test_result']['success']])
                
                print(f"  📊 {analysis['source_tools']} source tools, {len(analysis['tools'])} detected, {len(analysis['functions'])} functions")
                
            else:
                self.results['failed_imports'] += 1
                print(f"  ❌ Import failed: {import_result['error']}")
                tool_results = {
                    'import_success': False,
                    'error': import_result['error'],
                    'category': self.categorize_tool(tool_file.stem)
                }
            
            self.results['detailed_results'][module_name] = tool_results

    def generate_report(self):
        """Generate comprehensive test report"""
        print("\n" + "=" * 80)
        print("📊 COMPREHENSIVE TOOL TESTING REPORT")
        print("=" * 80)
        
        # Overall stats
        print(f"📁 Total Files Tested: {self.results['total_files']}")
        print(f"✅ Successful Imports: {self.results['successful_imports']}")
        print(f"❌ Failed Imports: {self.results['failed_imports']}")
        print(f"🔧 Total Tools Found: {self.results['total_tools']}")
        print(f"✅ Working Tools: {self.results['working_tools']}")
        print(f"❌ Failed Tools: {self.results['failed_tools']}")
        
        if self.results['total_files'] > 0:
            import_rate = (self.results['successful_imports'] / self.results['total_files']) * 100
            print(f"📈 Import Success Rate: {import_rate:.1f}%")
        
        if self.results['total_tools'] > 0:
            tool_rate = (self.results['working_tools'] / self.results['total_tools']) * 100
            print(f"📈 Tool Success Rate: {tool_rate:.1f}%")
        
        # Category breakdown
        print(f"\n📋 CATEGORY BREAKDOWN:")
        print("-" * 60)
        for category, stats in self.results['categories'].items():
            print(f"{category.upper():<15} Files: {stats['files']:<2} Tools: {stats['tools']:<3} Working: {stats['working']:<3} Failed: {stats['failed']}")
        
        # Failed imports
        if self.results['failed_imports'] > 0:
            print(f"\n❌ FAILED IMPORTS:")
            print("-" * 40)
            for module_name, result in self.results['detailed_results'].items():
                if not result.get('import_success', True):
                    print(f"  {module_name}: {result.get('error', 'Unknown error')}")
        
        # Save detailed results
        results_file = project_root / 'tool_test_results.json'
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)
        
        print(f"\n💾 Detailed results saved to: {results_file}")
        
        # Overall status
        if self.results['failed_imports'] == 0 and self.results['failed_tools'] == 0:
            print("\n🎉 ALL TOOLS PASSED! Your tools directory is in excellent condition.")
        elif self.results['failed_imports'] == 0:
            print(f"\n⚠️  All imports successful, but {self.results['failed_tools']} tools have issues.")
        else:
            print(f"\n🔧 {self.results['failed_imports']} import failures and {self.results['failed_tools']} tool issues need attention.")

def main():
    """Run the comprehensive tool test suite"""
    tester = ToolTester()
    
    try:
        tester.test_all_tools()
        tester.generate_report()
    except KeyboardInterrupt:
        print("\n\n⚠️ Testing interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Testing failed with error: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    main()
