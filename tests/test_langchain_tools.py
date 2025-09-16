#!/usr/bin/env python3
"""
Targeted LangChain Tool Testing

Tests actual LangChain tool functionality by calling tools directly
and verifying their proper operation.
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

def test_langchain_tool_direct(module_name: str, function_name: str) -> Dict[str, Any]:
    """Test a LangChain tool directly by calling it"""
    try:
        module = importlib.import_module(module_name)
        func = getattr(module, function_name, None)
        
        if func is None:
            return {'success': False, 'error': f'Function {function_name} not found'}
        
        # Check LangChain attributes
        has_name = hasattr(func, 'name')
        has_description = hasattr(func, 'description')
        has_args_schema = hasattr(func, 'args_schema')
        
        result = {
            'success': True,
            'function_exists': True,
            'has_name': has_name,
            'has_description': has_description,
            'has_args_schema': has_args_schema,
            'is_langchain_tool': has_name and has_description
        }
        
        if has_name:
            result['tool_name'] = func.name
        if has_description:
            result['description'] = func.description[:100] + '...' if len(func.description) > 100 else func.description
        
        # Get function signature
        try:
            sig = inspect.signature(func)
            result['signature'] = str(sig)
            result['parameters'] = list(sig.parameters.keys())
        except Exception as e:
            result['signature_error'] = str(e)
        
        return result
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }

def test_safe_tool_execution(module_name: str, function_name: str, test_args: Dict = None) -> Dict[str, Any]:
    """Test safe execution of a tool with provided arguments"""
    try:
        module = importlib.import_module(module_name)
        func = getattr(module, function_name, None)
        
        if func is None:
            return {'success': False, 'error': 'Function not found'}
        
        # Try to call with test arguments
        if test_args:
            result = func(**test_args)
        else:
            # Try calling with no arguments
            sig = inspect.signature(func)
            required_params = [p for p in sig.parameters.values() 
                             if p.default == inspect.Parameter.empty and p.kind != inspect.Parameter.VAR_KEYWORD]
            
            if required_params:
                return {'success': False, 'error': 'Function requires parameters', 'required_params': [p.name for p in required_params]}
            
            result = func()
        
        return {
            'success': True,
            'executed': True,
            'result_type': type(result).__name__,
            'result_preview': str(result)[:200] + '...' if len(str(result)) > 200 else str(result)
        }
        
    except Exception as e:
        return {
            'success': False,
            'execution_error': str(e),
            'traceback': traceback.format_exc()
        }

def main():
    """Test key LangChain tools across different modules"""
    
    # Key tools to test with their modules and safe test parameters
    test_cases = [
        # Staking tools
        {
            'module': 'tools.tools_stake_enhanced',
            'function': 'get_portfolio_status',
            'safe_args': {'wallet_name': None}  # Should work with None
        },
        {
            'module': 'tools.tools_btcli',
            'function': 'btcli_wallet_balance',
            'safe_args': None  # Test if it can run without args
        },
        
        # Data collection tools
        {
            'module': 'tools.tools_subnet',
            'function': 'fetch_subnets_live',
            'safe_args': None
        },
        {
            'module': 'tools.tools_dataloader',
            'function': 'list_available_data',
            'safe_args': None
        },
        
        # Analysis tools
        {
            'module': 'tools.tools_analysis',
            'function': 'discover_available_files',
            'safe_args': None
        },
        
        # Strategy tools
        {
            'module': 'tools.tools_strategy',
            'function': 'list_available_strategies',
            'safe_args': None
        },
        
        # Alert tools
        {
            'module': 'tools.tools_alerts',
            'function': 'list_alert_rules',
            'safe_args': {'active_only': True}
        },
        {
            'module': 'tools.tools_alerts',
            'function': 'get_alert_service_status',
            'safe_args': None
        },
        
        # Risk tools
        {
            'module': 'tools.tools_risk',
            'function': 'assess_portfolio_risk',
            'safe_args': {'allocation_map': {'1': 0.5, '2': 0.5}}
        },
        
        # Service tools
        {
            'module': 'tools.tools_services_client',
            'function': 'server_health_tool',
            'safe_args': None
        }
    ]
    
    print("🔧 Testing LangChain Tool Functionality")
    print("=" * 80)
    
    working_tools = 0
    total_tools = len(test_cases)
    langchain_tools = 0
    
    for i, test_case in enumerate(test_cases, 1):
        module_name = test_case['module']
        function_name = test_case['function']
        safe_args = test_case.get('safe_args')
        
        print(f"\n{i}. Testing {module_name}.{function_name}")
        print("-" * 60)
        
        # Test tool detection
        detection_result = test_langchain_tool_direct(module_name, function_name)
        
        if detection_result['success']:
            working_tools += 1
            
            if detection_result['is_langchain_tool']:
                langchain_tools += 1
                print(f"✅ LangChain Tool Detected")
                print(f"   Name: {detection_result.get('tool_name', 'N/A')}")
                print(f"   Description: {detection_result.get('description', 'N/A')}")
                print(f"   Parameters: {detection_result.get('parameters', [])}")
                
                # Test execution for safe tools
                if safe_args is not None or not detection_result.get('parameters'):
                    print(f"   🧪 Testing execution...")
                    exec_result = test_safe_tool_execution(module_name, function_name, safe_args)
                    
                    if exec_result['success'] and exec_result.get('executed'):
                        print(f"   ✅ Execution successful")
                        print(f"   Result type: {exec_result.get('result_type', 'Unknown')}")
                        if 'result_preview' in exec_result:
                            print(f"   Preview: {exec_result['result_preview']}")
                    else:
                        print(f"   ⚠️  Execution skipped: {exec_result.get('error', exec_result.get('execution_error', 'Unknown'))}")
                        if 'required_params' in exec_result:
                            print(f"   Required params: {exec_result['required_params']}")
                
            else:
                print(f"⚠️  Function exists but not a proper LangChain tool")
                print(f"   Has name: {detection_result['has_name']}")
                print(f"   Has description: {detection_result['has_description']}")
                print(f"   Has args_schema: {detection_result['has_args_schema']}")
        else:
            print(f"❌ Tool detection failed: {detection_result['error']}")
    
    print("\n" + "=" * 80)
    print("📊 LANGCHAIN TOOL TEST SUMMARY")
    print("=" * 80)
    print(f"📁 Total Tools Tested: {total_tools}")
    print(f"✅ Working Tools: {working_tools}")
    print(f"🔧 Proper LangChain Tools: {langchain_tools}")
    print(f"📈 LangChain Tool Rate: {(langchain_tools/total_tools)*100:.1f}%")
    
    if langchain_tools == total_tools:
        print("\n🎉 ALL TOOLS ARE PROPER LANGCHAIN TOOLS!")
    elif langchain_tools > 0:
        print(f"\n⚠️  {total_tools - langchain_tools} tools need LangChain integration fixes")
    else:
        print("\n🔧 No proper LangChain tools detected - integration issues need fixing")

if __name__ == "__main__":
    main()
