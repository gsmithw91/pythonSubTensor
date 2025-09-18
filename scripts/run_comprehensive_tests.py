#!/usr/bin/env python3
"""
Comprehensive test runner for the Bittensor portfolio management system.
Runs all test suites with proper environment setup and reporting.
"""

import os
import sys
import subprocess
import time
from pathlib import Path
from datetime import datetime

# Set test environment
os.environ["APP_ENV"] = "testing"
os.environ["MOCK_STAKE_EXEC"] = "1"
os.environ["PYTEST_CURRENT_TEST"] = "1"

# Test configuration
TEST_SUITES = {
    "rebalancing_system": {
        "file": "tests/test_comprehensive_rebalancing_system.py",
        "description": "Rebalancing system tests (services, risk monitoring, alerts)",
        "categories": ["service", "risk", "alerts", "frontend", "safety", "integration"]
    },
    "monitoring_alerting": {
        "file": "tests/test_monitoring_alerting_services.py", 
        "description": "Monitoring and alerting services tests",
        "categories": ["snapshot", "price_alerts", "market_alerts", "risk_alerts", "tiers", "discord", "health"]
    },
    "frontend_dashboard": {
        "file": "tests/test_frontend_portfolio_dashboard.py",
        "description": "Frontend portfolio dashboard tests",
        "categories": ["data", "rebalance", "websocket", "ui", "errors", "performance"]
    },
    "stake_operations": {
        "file": "tests/test_stake_operations_integration.py",
        "description": "Stake operations integration tests",
        "categories": ["btcli", "stake", "balance", "safety", "errors", "integration"]
    },
    "agents": {
        "file": "tests/test_agents_comprehensive.py",
        "description": "AI agents comprehensive tests",
        "categories": ["orchestrator", "rebalancing", "unified", "communication", "performance"]
    },
    "database": {
        "file": "tests/test_database_data_layer.py",
        "description": "Database and data layer tests",
        "categories": ["connections", "ohlc", "portfolio", "alerts", "integrity", "performance"]
    }
}

def setup_test_environment():
    """Setup test environment and directories"""
    print("🔧 Setting up test environment...")
    
    # Create test data directories
    test_dirs = ["data", "logs", "data/workflows"]
    for dir_name in test_dirs:
        Path(dir_name).mkdir(parents=True, exist_ok=True)
    
    # Set additional test environment variables
    test_env_vars = {
        "GENERIC_DB_PATH": "data/test_system.db",
        "OHLC_DB_PATH": "data/test_market_data.db",
        "API_RATE_DB_PATH": "data/test_api_rate_manager.db",
        "LOG_LEVEL": "WARNING",  # Reduce log noise during tests
        "ORCHESTRATOR_COMPACT": "0",
        "COLDKEY_WALLET_NAME": "STSCryptoVid"
    }
    
    for key, value in test_env_vars.items():
        os.environ[key] = value
    
    print("✅ Test environment setup complete")

def run_test_suite(suite_name, suite_config, category=None, verbose=False):
    """Run a specific test suite or category"""
    file_path = suite_config["file"]
    description = suite_config["description"]
    
    if not Path(file_path).exists():
        print(f"❌ Test file not found: {file_path}")
        return False
    
    print(f"\n🧪 Running {suite_name}: {description}")
    if category:
        print(f"   Category: {category}")
    
    # Build pytest command
    cmd = ["python", "-m", "pytest", "-v"]
    
    if verbose:
        cmd.append("-s")  # Don't capture output
    
    if category:
        # Run specific category by calling the test file directly with category argument
        cmd = ["python", file_path, category]
    else:
        # Run entire suite with pytest
        cmd.append(file_path)
    
    # Add test markers only for pytest commands
    if not category:
        cmd.extend([
            "--tb=short",  # Shorter traceback format
            "-x",          # Stop on first failure
            "--disable-warnings"  # Reduce warning noise
        ])
    
    start_time = time.time()
    
    try:
        result = subprocess.run(cmd, capture_output=not verbose, text=True, timeout=300)
        duration = time.time() - start_time
        
        if result.returncode == 0:
            print(f"✅ {suite_name} passed ({duration:.1f}s)")
            return True
        else:
            print(f"❌ {suite_name} failed ({duration:.1f}s)")
            if not verbose and result.stdout:
                print("STDOUT:", result.stdout[-500:])  # Last 500 chars
            if not verbose and result.stderr:
                print("STDERR:", result.stderr[-500:])  # Last 500 chars
            return False
            
    except subprocess.TimeoutExpired:
        print(f"⏰ {suite_name} timed out after 5 minutes")
        return False
    except Exception as e:
        print(f"💥 {suite_name} crashed: {e}")
        return False

def run_all_tests(verbose=False, fast_mode=False):
    """Run all test suites"""
    print("🚀 Starting comprehensive test run...")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Mode: {'Fast' if fast_mode else 'Complete'}")
    
    setup_test_environment()
    
    results = {}
    total_start_time = time.time()
    
    for suite_name, suite_config in TEST_SUITES.items():
        if fast_mode:
            # In fast mode, run only core categories
            core_categories = suite_config["categories"][:2]  # First 2 categories
            for category in core_categories:
                success = run_test_suite(suite_name, suite_config, category, verbose)
                results[f"{suite_name}_{category}"] = success
        else:
            # Run complete suite
            success = run_test_suite(suite_name, suite_config, None, verbose)
            results[suite_name] = success
    
    total_duration = time.time() - total_start_time
    
    # Print summary
    print(f"\n📊 Test Summary ({total_duration:.1f}s total)")
    print("=" * 50)
    
    passed = sum(1 for success in results.values() if success)
    failed = len(results) - passed
    
    for test_name, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
    
    print("=" * 50)
    print(f"Total: {len(results)} tests, {passed} passed, {failed} failed")
    
    if failed == 0:
        print("🎉 All tests passed!")
        return True
    else:
        print(f"💥 {failed} test(s) failed")
        return False

def run_specific_category(suite_name, category, verbose=False):
    """Run a specific test category"""
    if suite_name not in TEST_SUITES:
        print(f"❌ Unknown test suite: {suite_name}")
        print(f"Available suites: {', '.join(TEST_SUITES.keys())}")
        return False
    
    suite_config = TEST_SUITES[suite_name]
    
    if category not in suite_config["categories"]:
        print(f"❌ Unknown category '{category}' for suite '{suite_name}'")
        print(f"Available categories: {', '.join(suite_config['categories'])}")
        return False
    
    setup_test_environment()
    return run_test_suite(suite_name, suite_config, category, verbose)

def main():
    """Main test runner"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Comprehensive test runner for Bittensor portfolio system")
    parser.add_argument("--suite", help="Run specific test suite", choices=list(TEST_SUITES.keys()))
    parser.add_argument("--category", help="Run specific category within a suite")
    parser.add_argument("--fast", action="store_true", help="Run in fast mode (core tests only)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--list", action="store_true", help="List available test suites and categories")
    
    args = parser.parse_args()
    
    if args.list:
        print("📋 Available Test Suites:")
        for suite_name, suite_config in TEST_SUITES.items():
            print(f"\n{suite_name}: {suite_config['description']}")
            print(f"  Categories: {', '.join(suite_config['categories'])}")
        return
    
    if args.suite and args.category:
        # Run specific category
        success = run_specific_category(args.suite, args.category, args.verbose)
        sys.exit(0 if success else 1)
    elif args.suite:
        # Run specific suite
        setup_test_environment()
        suite_config = TEST_SUITES[args.suite]
        success = run_test_suite(args.suite, suite_config, None, args.verbose)
        sys.exit(0 if success else 1)
    else:
        # Run all tests
        success = run_all_tests(args.verbose, args.fast)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
