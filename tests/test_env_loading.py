#!/usr/bin/env python3
"""
Test script to verify environment variable loading from .env file.
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Load environment variables like the stake agent does
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("✅ dotenv loaded successfully")
except ImportError:
    print("❌ dotenv not available")

def test_env_variables():
    """Test environment variable loading"""
    print("=== Environment Variable Test ===\n")
    
    # Test BTCLI_PASSWORD
    btcli_password = os.getenv('BTCLI_PASSWORD')
    if btcli_password:
        print(f"✅ BTCLI_PASSWORD: Found (length: {len(btcli_password)})")
    else:
        print("❌ BTCLI_PASSWORD: Not found")
    
    # Test wallet names
    coldkey = os.getenv('COLDKEY_WALLET_NAME')
    hotkey = os.getenv('HOTKEY_WALLET_NAME')
    hotkey_typo = os.getenv('HOTKEY__WALLET_NAME')  # Check for typo
    
    print(f"✅ COLDKEY_WALLET_NAME: {coldkey}")
    print(f"{'✅' if hotkey else '❌'} HOTKEY_WALLET_NAME: {hotkey}")
    if hotkey_typo:
        print(f"⚠️  HOTKEY__WALLET_NAME (typo): {hotkey_typo}")
    
    # Test OLLAMA_MODEL
    ollama_model = os.getenv('OLLAMA_MODEL')
    print(f"✅ OLLAMA_MODEL: {ollama_model}")
    
    print(f"\n🎯 Summary:")
    if btcli_password and coldkey and hotkey:
        print("✅ All required environment variables loaded correctly")
    else:
        print("❌ Some environment variables are missing")
        if not btcli_password:
            print("  - BTCLI_PASSWORD is missing")
        if not hotkey:
            print("  - HOTKEY_WALLET_NAME is missing (check for typo: HOTKEY__WALLET_NAME)")

if __name__ == "__main__":
    test_env_variables()
