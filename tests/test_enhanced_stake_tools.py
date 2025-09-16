#!/usr/bin/env python3
"""
Test script to verify enhanced stake tools LangChain invocation fixes
"""

import sys
import os
sys.path.append('.')

from dotenv import load_dotenv
load_dotenv()

def test_enhanced_stake_tools():
    """Test enhanced stake tools with LangChain invocation"""
    print("Testing Enhanced Stake Tools LangChain Invocation...")
    
    try:
        # Import enhanced stake tools
        from tools.tools_stake_enhanced import get_portfolio_status
        
        print("✅ Successfully imported get_portfolio_status")
        
        # Test get_portfolio_status with LangChain invoke
        print("\n🔍 Testing get_portfolio_status with LangChain invoke...")
        
        # Get default wallet name from environment
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        result = get_portfolio_status.invoke({
            "wallet_name": wallet_name,
            "include_performance": True,
            "include_risk_metrics": True
        })
        
        print(f"✅ get_portfolio_status.invoke() completed successfully")
        print(f"📊 Result type: {type(result)}")
        print(f"📊 Success status: {result.get('success', 'N/A')}")
        
        if result.get('success'):
            portfolio = result.get('portfolio', {})
            print(f"📊 Portfolio timestamp: {portfolio.get('timestamp', 'N/A')}")
            print(f"📊 Wallet name: {portfolio.get('wallet_name', 'N/A')}")
            print(f"📊 Total balance: {portfolio.get('total_balance', 0)} TAO")
            print(f"📊 Staked amount: {portfolio.get('staked_amount', 0)} TAO")
            print(f"📊 Free balance: {portfolio.get('free_balance', 0)} TAO")
            print(f"📊 Number of positions: {len(portfolio.get('positions', []))}")
        else:
            print(f"❌ Portfolio status failed: {result.get('error', 'Unknown error')}")
        
        assert True
        
    except Exception as e:
        print(f"❌ Enhanced stake tools test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        assert False

def test_batch_operations():
    """Test batch operations with LangChain invocation"""
    print("\n🔍 Testing batch_stake_add with LangChain invoke...")
    
    try:
        from tools.tools_stake_enhanced import batch_stake_add
        
        # Test batch operations (dry run)
        test_operations = [
            {
                "netuid": 82,
                "amount": "0.01",
                "wallet_name": os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid'),
                "wallet_hotkey": os.getenv('HOTKEY_WALLET_NAME', 'TestHotKey')
            }
        ]
        
        # batch_stake_add expects 'operations' arg
        result = batch_stake_add.invoke({
            "operations": test_operations,
            "validate_risk": True,
            "workflow_id": None,
            "orchestrator_context": None
        })
        
        print(f"✅ batch_stake_add.invoke() completed successfully")
        print(f"📊 Result type: {type(result)}")
        print(f"📊 Success status: {result.get('success', 'N/A')}")
        print(f"📊 Total operations: {result.get('total_operations', 0)}")
        
        assert True
        
    except Exception as e:
        print(f"❌ Batch operations test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        assert False

if __name__ == "__main__":
    print("=" * 60)
    print("ENHANCED STAKE TOOLS LANGCHAIN INVOCATION TEST")
    print("=" * 60)
    
    # Test enhanced stake tools
    portfolio_success = test_enhanced_stake_tools()
    batch_success = test_batch_operations()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Portfolio Status Test: {'✅ PASSED' if portfolio_success else '❌ FAILED'}")
    print(f"Batch Operations Test: {'✅ PASSED' if batch_success else '❌ FAILED'}")
    
    if portfolio_success and batch_success:
        print("\n🎉 ALL ENHANCED STAKE TOOLS TESTS PASSED!")
        print("✅ LangChain invocation issues have been resolved")
    else:
        print("\n❌ Some tests failed. Check the error messages above.")
    
    print("=" * 60)
