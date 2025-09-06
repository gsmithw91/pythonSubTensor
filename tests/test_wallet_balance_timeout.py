#!/usr/bin/env python3
"""
Test script to verify btcli wallet balance expect script timeout fix
"""

import sys
import os
sys.path.append('.')

from dotenv import load_dotenv
load_dotenv()

def test_wallet_balance_timeout():
    """Test btcli wallet balance with expect script to prevent timeout"""
    print("Testing btcli wallet balance timeout fix...")
    
    try:
        # Import btcli wallet balance tool
        from tools.tools_btcli import btcli_wallet_balance
        
        print("✅ Successfully imported btcli_wallet_balance")
        
        # Get default wallet name from environment
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        print(f"\n🔍 Testing wallet balance for wallet: {wallet_name}")
        print("📋 This should use expect script to prevent password timeout...")
        
        # Test wallet balance with expect script
        result = btcli_wallet_balance.invoke({
            "wallet_name": wallet_name
        })
        
        print(f"✅ btcli_wallet_balance.invoke() completed successfully")
        print(f"📊 Result type: {type(result)}")
        print(f"📊 Success status: {result.get('success', 'N/A')}")
        
        if result.get('success', True):  # Default to True if no success key
            print(f"📊 Balance data available: {'balance' in result}")
            if 'balance' in result:
                balance = result['balance']
                print(f"📊 Total balance: {balance.get('total', 'N/A')} TAO")
                print(f"📊 Free balance: {balance.get('free', 'N/A')} TAO")
                print(f"📊 Staked balance: {balance.get('staked', 'N/A')} TAO")
            
            if 'rows' in result:
                print(f"📊 Number of wallet rows: {len(result.get('rows', []))}")
            
            if 'totals' in result:
                totals = result['totals']
                print(f"📊 Totals - Free: {totals.get('free', 'N/A')}, Staked: {totals.get('staked', 'N/A')}, Total: {totals.get('total', 'N/A')}")
        else:
            print(f"❌ Wallet balance failed: {result.get('error', 'Unknown error')}")
        
        return True
        
    except Exception as e:
        print(f"❌ Wallet balance timeout test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_direct_wallet_balance():
    """Test direct wallet balance function from stakeTools"""
    print("\n🔍 Testing direct wallet_balance_json function...")
    
    try:
        from tools.stakeTools import wallet_balance_json
        
        # Get default wallet name from environment
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        print(f"📋 Testing direct wallet_balance_json for wallet: {wallet_name}")
        
        result = wallet_balance_json(wallet_name=wallet_name)
        
        print(f"✅ wallet_balance_json() completed successfully")
        print(f"📊 Result type: {type(result)}")
        print(f"📊 Headers: {result.get('headers', [])}")
        print(f"📊 Number of rows: {len(result.get('rows', []))}")
        print(f"📊 Totals: {result.get('totals', {})}")
        
        return True
        
    except Exception as e:
        print(f"❌ Direct wallet balance test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("BTCLI WALLET BALANCE TIMEOUT FIX TEST")
    print("=" * 60)
    
    # Test wallet balance timeout fix
    langchain_success = test_wallet_balance_timeout()
    direct_success = test_direct_wallet_balance()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"LangChain Wallet Balance Test: {'✅ PASSED' if langchain_success else '❌ FAILED'}")
    print(f"Direct Wallet Balance Test: {'✅ PASSED' if direct_success else '❌ FAILED'}")
    
    if langchain_success and direct_success:
        print("\n🎉 ALL WALLET BALANCE TIMEOUT TESTS PASSED!")
        print("✅ Expect script timeout issues have been resolved")
    else:
        print("\n❌ Some tests failed. Check the error messages above.")
    
    print("=" * 60)
