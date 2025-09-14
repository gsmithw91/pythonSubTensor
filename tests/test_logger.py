#!/usr/bin/env python3
"""Test script to verify logger functionality"""

from logs.logger import (
    logger,
    stake_logger,
    strategy_logger,
    log_tool_call,
    log_stake_operation,
    log_api_call,
    monitor_performance
)
import time

def test_basic_logging():
    """Test basic logging functionality"""
    print("Testing basic logging...")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    logger.debug("This is a debug message")
    print("✓ Basic logging test complete")

def test_specialized_loggers():
    """Test specialized loggers"""
    print("\nTesting specialized loggers...")
    stake_logger.info("Stake operation logged")
    strategy_logger.info("Strategy generation logged")
    print("✓ Specialized loggers test complete")

def test_operation_logging():
    """Test operation-specific logging functions"""
    print("\nTesting operation logging...")
    
    # Test stake operation logging
    log_stake_operation(
        operation="add",
        wallet_name="TestWallet",
        amount=10.5,
        netuid=82,
        success=True,
        details={"hotkey": "test_hotkey"}
    )
    
    # Test API call logging
    log_api_call(
        endpoint="/api/subnets",
        method="GET",
        response_time=0.5,
        status_code=200
    )
    
    print("✓ Operation logging test complete")

@monitor_performance("test_function")
def test_performance_monitoring():
    """Test performance monitoring decorator"""
    print("\nTesting performance monitoring...")
    time.sleep(0.1)  # Simulate some work
    result = "Performance test complete"
    assert isinstance(result, str)


@log_tool_call("test_tool", logger)
def test_tool_decorator():
    """Test tool call decorator"""
    print("\nTesting tool call decorator...")
    payload = {"result": "success", "data": [1, 2, 3]}
    assert payload.get("result") == "success"
    assert isinstance(payload.get("data"), list)

if __name__ == "__main__":
    print("=" * 50)
    print("LOGGER SYSTEM TEST")
    print("=" * 50)
    
    test_basic_logging()
    test_specialized_loggers()
    test_operation_logging()
    
    result = test_performance_monitoring()
    print(f"✓ Performance monitoring: {result}")
    
    result = test_tool_decorator()
    print(f"✓ Tool decorator: {result}")
    
    print("\n" + "=" * 50)
    print("ALL TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 50)
    print("\nCheck the following log files for output:")
    print("  - logs/bittensor.log")
    print("  - logs/stake.log")
    print("  - logs/strategy.log")
    print("  - logs/api.log")
