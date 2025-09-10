#!/usr/bin/env python3
"""
Test script for background task system integration
"""

import sys
import os
import time
import logging

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools.background_task_manager import BackgroundTaskManager, run_background_task, get_task_status, list_active_tasks
from tools.tools_task_manager import get_task_status as tool_get_status, list_active_tasks as tool_list_active

def simple_test_task(duration: int = 3) -> dict:
    """Simple test task that runs for a specified duration."""
    print(f"Test task starting, will run for {duration} seconds...")
    
    for i in range(duration):
        time.sleep(1)
        print(f"Test task progress: {((i + 1) / duration) * 100:.1f}%")
    
    return {
        "success": True,
        "message": f"Test task completed successfully after {duration} seconds",
        "result": "Task finished"
    }

def test_background_task_system():
    """Test the complete background task system."""
    print("=" * 60)
    print("Testing Background Task System")
    print("=" * 60)
    
    try:
        # Test 1: Start a background task
        print("\n1. Starting background task...")
        task_id = run_background_task(
            task_function=simple_test_task,
            task_kwargs={"duration": 5},
            task_name="test_task",
            task_description="Simple test task for 5 seconds"
        )
        print(f"✅ Task started with ID: {task_id}")
        
        # Test 2: Check task status immediately
        print("\n2. Checking task status...")
        status = get_task_status(task_id)
        print(f"✅ Task status: {status}")
        
        # Test 3: List active tasks
        print("\n3. Listing active tasks...")
        active = list_active_tasks()
        print(f"✅ Active tasks: {len(active['active_tasks'])}")
        
        # Test 4: Test LangChain tools
        print("\n4. Testing LangChain tools...")
        tool_status = tool_get_status(task_id)
        print(f"✅ Tool status check: {tool_status.get('success', False)}")
        
        tool_active = tool_list_active()
        print(f"✅ Tool active tasks: {len(tool_active.get('active_tasks', []))}")
        
        # Test 5: Wait for task completion
        print("\n5. Waiting for task completion...")
        timeout = 10
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            status = get_task_status(task_id)
            if status and status.get('status') == 'completed':
                print(f"✅ Task completed successfully!")
                print(f"   Final result: {status.get('result', {})}")
                break
            elif status and status.get('status') == 'failed':
                print(f"❌ Task failed: {status.get('error', 'Unknown error')}")
                break
            else:
                print(f"   Task status: {status.get('status', 'unknown')} - Progress: {status.get('progress', 0)}%")
                time.sleep(1)
        else:
            print(f"⚠️  Task did not complete within {timeout} seconds")
        
        print("\n" + "=" * 60)
        print("Background Task System Test Complete")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    test_background_task_system()
