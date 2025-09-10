#!/usr/bin/env python3
"""Test script to verify React UI logging by sending test messages"""

import requests
import os
import pytest
import json
import time

def test_frontend_logging():
    """Send test messages to trigger React UI logging"""
    
    print("=" * 60)
    print("Testing React UI Logging")
    print("=" * 60)
    print("\nOpen http://localhost:3000 in your browser")
    print("Open the browser console (F12) to see the logging output")
    print("=" * 60)
    
    # Test 1: API Status
    print("\n1. Testing API status endpoint...")
    # In CI or restricted environments, skip if network is unavailable
    try:
        response = requests.get("http://localhost:5001/api/status", timeout=1)
    except Exception as e:
        pytest.skip(f"Skipping frontend logging tests due to network restrictions: {e}")
    print(f"   Status: {response.status_code}")
    print(f"   Response: {json.dumps(response.json(), indent=2)}")
    
    # Test 2: Send chat message
    print("\n2. Sending test chat message...")
    test_message = {
        "message": "test: Check console for detailed logging"
    }
    response = requests.post(
        "http://localhost:5001/api/chat",
        json=test_message,
        headers={"Content-Type": "application/json"}
    )
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        print(f"   Response: {response.json()['response'][:100]}...")
    
    # Test 3: List agents
    print("\n3. Testing list agents endpoint...")
    response = requests.get("http://localhost:5001/api/agents")
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        agents = response.json()
        print(f"   Found {len(agents)} agents")
    
    print("\n" + "=" * 60)
    print("WHAT TO LOOK FOR IN THE BROWSER CONSOLE:")
    print("=" * 60)
    print("1. [index.js] - React app initialization logs")
    print("2. [App] - Component lifecycle logs")
    print("3. [Socket.IO] - Connection status and events")
    print("4. [API] - Request/response details with timing")
    print("5. [State] - State updates for messages and activities")
    print("6. [UI] - User interaction logs")
    print("7. [ErrorBoundary] - Any caught errors")
    print("\nThe console should show:")
    print("- Socket.IO connection with ID and transport type")
    print("- API calls with full request/response details")
    print("- Response times for all API calls")
    print("- State updates when data changes")
    print("=" * 60)

if __name__ == "__main__":
    test_frontend_logging()
