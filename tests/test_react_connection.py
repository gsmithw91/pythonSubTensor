#!/usr/bin/env python3
"""Test script to verify React UI and Flask backend connection"""

import requests
import json
import time
from datetime import datetime

def test_connection():
    """Test the connection between React UI and Flask backend"""
    
    print("=" * 60)
    print("Testing React UI and Flask Backend Connection")
    print("=" * 60)
    
    # Test Flask backend status endpoint
    print("\n1. Testing Flask backend status endpoint...")
    try:
        response = requests.get("http://localhost:5001/api/orchestrator/status")
        print(f"   Status Code: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Backend is running")
            print(f"   Response: {json.dumps(data, indent=2)}")
        else:
            print(f"   ❌ Backend returned status {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error connecting to backend: {e}")
    
    # Test React dev server
    print("\n2. Testing React development server...")
    try:
        response = requests.get("http://localhost:3000")
        print(f"   Status Code: {response.status_code}")
        if response.status_code == 200:
            print(f"   ✅ React dev server is running")
        else:
            print(f"   ❌ React dev server returned status {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error connecting to React dev server: {e}")
    
    # Test chat endpoint
    print("\n3. Testing chat endpoint...")
    try:
        test_message = {
            "message": "Test message from connection test script"
        }
        response = requests.post(
            "http://localhost:5001/api/chat",
            json=test_message,
            headers={"Content-Type": "application/json"}
        )
        print(f"   Status Code: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Chat endpoint is working")
            print(f"   Response: {data.get('response', 'No response')[:100]}...")
        else:
            print(f"   ❌ Chat endpoint returned status {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error testing chat endpoint: {e}")
    
    # Test Socket.IO connection (requires socketio client)
    print("\n4. Testing Socket.IO connection...")
    try:
        import socketio
        sio = socketio.Client()
        
        @sio.event
        def connect():
            print("   ✅ Socket.IO connected successfully")
            print(f"   Socket ID: {sio.sid}")
        
        @sio.event
        def disconnect():
            print("   Socket.IO disconnected")
        
        sio.connect('http://localhost:5001')
        time.sleep(1)
        
        if sio.connected:
            print("   ✅ Socket.IO connection verified")
            sio.disconnect()
        else:
            print("   ❌ Socket.IO failed to connect")
            
    except ImportError:
        print("   ⚠️  python-socketio not installed, skipping Socket.IO test")
    except Exception as e:
        print(f"   ❌ Error testing Socket.IO: {e}")
    
    print("\n" + "=" * 60)
    print("Connection test completed")
    print("=" * 60)

if __name__ == "__main__":
    test_connection()
