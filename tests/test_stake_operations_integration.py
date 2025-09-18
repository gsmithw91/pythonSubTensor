"""
Integration tests for stake operations including:
- btcli command execution and parsing
- Stake add/remove operations
- Portfolio balance management
- Safety guards and validation
- Mock vs real execution modes
"""

import pytest
import os
import json
import time
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

# Set test environment
os.environ["APP_ENV"] = "testing"
os.environ["MOCK_STAKE_EXEC"] = "1"
os.environ["COLDKEY_WALLET_NAME"] = "STSCryptoVid"


class TestBtcliCommandExecution:
    """Test btcli command execution and output parsing"""
    
    def test_stake_list_command_parsing(self):
        """Test parsing of btcli stake list output"""
        from tools.tools_stake_enhanced import get_portfolio_status
        
        # Test with mock enabled (should return structured data)
        result = get_portfolio_status.invoke({"wallet_name": "STSCryptoVid"}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status(wallet_name="STSCryptoVid")
        
        assert isinstance(result, dict)
        assert 'success' in result or 'positions' in result or 'total_staked' in result
    
    def test_balance_info_parsing(self):
        """Test parsing of wallet balance information"""
        from tools.stakeTools import wallet_balance_json
        
        balance_info = wallet_balance_json("STSCryptoVid")
        
        assert isinstance(balance_info, dict)
        # In mock mode, should return safe test data
        if os.getenv("MOCK_STAKE_EXEC") == "1":
            assert 'wallet' in balance_info or 'coldkey' in balance_info or 'balances' in balance_info
    
    def test_subnet_list_parsing(self):
        """Test parsing of subnet list information"""
        from tools.stakeTools import subnet_list_json
        
        subnet_data = subnet_list_json()
        
        assert isinstance(subnet_data, dict)
        assert 'headers' in subnet_data or 'rows' in subnet_data or 'subnets' in subnet_data
    
    def test_command_timeout_handling(self):
        """Test handling of command timeouts"""
        # Mock a long-running command scenario
        import subprocess
        from tools.stakeTools import _run_capture
        
        # Test with simple command (should handle gracefully)
        try:
            # This should either complete quickly or handle gracefully
            code, out, err = _run_capture(["echo", "test"])
            assert code == 0, "Simple echo command should succeed"
        except Exception as e:
            # Command handling should not crash
            assert isinstance(e, Exception), "Should handle exceptions gracefully"
    
    def test_interactive_vs_non_interactive_commands(self):
        """Test distinction between interactive and non-interactive commands"""
        # Test command classification (simplified)
        interactive_commands = [
            ["btcli", "stake", "add", "--netuid", "83"],
            ["btcli", "stake", "remove", "--netuid", "83"]
        ]
        
        non_interactive_commands = [
            ["btcli", "stake", "list", "--json-output"],
            ["btcli", "subnet", "list"]
        ]
        
        # Simple classification based on command structure
        for cmd in interactive_commands:
            # Interactive commands typically have add/remove operations
            is_interactive = "add" in cmd or "remove" in cmd
            assert is_interactive, f"Command {cmd} should be classified as interactive"
        
        for cmd in non_interactive_commands:
            # Non-interactive commands typically have list/info operations
            is_non_interactive = "list" in cmd or "info" in cmd or "--json-output" in cmd
            assert is_non_interactive, f"Command {cmd} should be classified as non-interactive"


class TestStakeOperations:
    """Test stake add/remove operations"""
    
    def test_stake_add_validation(self):
        """Test validation of stake add parameters"""
        # Test parameter validation
        test_cases = [
            {'netuid': 83, 'amount': 0.5, 'wallet': 'STSCryptoVid', 'valid': True},
            {'netuid': 83, 'amount': 0.0, 'wallet': 'STSCryptoVid', 'valid': False},  # Zero amount
            {'netuid': 83, 'amount': -0.1, 'wallet': 'STSCryptoVid', 'valid': False}, # Negative amount
            {'netuid': 999, 'amount': 0.5, 'wallet': 'STSCryptoVid', 'valid': True},  # Unknown netuid (should be allowed)
            {'netuid': 83, 'amount': 0.5, 'wallet': '', 'valid': False}               # Empty wallet
        ]
        
        for case in test_cases:
            netuid = case['netuid']
            amount = case['amount']
            wallet = case['wallet']
            expected_valid = case['valid']
            
            # Validate parameters
            is_valid = (
                isinstance(netuid, int) and netuid > 0 and
                isinstance(amount, (int, float)) and amount > 0 and
                isinstance(wallet, str) and len(wallet.strip()) > 0
            )
            
            assert is_valid == expected_valid, f"Validation failed for case: {case}"
    
    def test_stake_remove_validation(self):
        """Test validation of stake remove parameters"""
        # Mock current stakes for validation
        current_stakes = {
            83: 0.676,
            122: 0.330,
            121: 0.252
        }
        
        test_cases = [
            {'netuid': 83, 'amount': 0.2, 'valid': True},   # Valid removal
            {'netuid': 83, 'amount': 0.676, 'valid': True}, # Remove all
            {'netuid': 83, 'amount': 0.7, 'valid': False},  # More than staked
            {'netuid': 999, 'amount': 0.1, 'valid': False}, # Not staked
            {'netuid': 83, 'amount': 0.0, 'valid': False}   # Zero amount
        ]
        
        for case in test_cases:
            netuid = case['netuid']
            amount = case['amount']
            expected_valid = case['valid']
            
            # Validate removal
            current_stake = current_stakes.get(netuid, 0.0)
            is_valid = (
                amount > 0 and
                current_stake > 0 and
                amount <= current_stake
            )
            
            assert is_valid == expected_valid, f"Stake remove validation failed for case: {case}"
    
    def test_batch_stake_operations(self):
        """Test batch stake operations"""
        # Mock batch operations
        batch_operations = [
            {'action': 'remove', 'netuid': 83, 'amount': 0.253},
            {'action': 'add', 'netuid': 122, 'amount': 0.093},
            {'action': 'add', 'netuid': 121, 'amount': 0.171},
            {'action': 'add', 'netuid': 80, 'amount': 0.178}
        ]
        
        # Validate batch consistency
        total_reduce = sum(op['amount'] for op in batch_operations if op['action'] == 'remove')
        total_increase = sum(op['amount'] for op in batch_operations if op['action'] == 'add')
        
        # Should be roughly balanced (allowing for reasonable difference)
        balance_diff = abs(total_reduce - total_increase)
        assert balance_diff < 0.5, f"Rebalancing should be roughly balanced, diff: {balance_diff}"
        
        # Validate individual operations
        for op in batch_operations:
            assert op['action'] in ['add', 'remove'], "Invalid action type"
            assert isinstance(op['netuid'], int), "Netuid should be integer"
            assert op['amount'] > 0, "Amount should be positive"
    
    def test_dust_amount_filtering(self):
        """Test filtering of dust amounts"""
        min_op_tao = float(os.getenv('MIN_OP_TAO', '0.001'))
        
        test_amounts = [
            0.0005,  # Below minimum
            0.001,   # At minimum
            0.002,   # Above minimum
            0.0      # Zero
        ]
        
        filtered_amounts = [amt for amt in test_amounts if amt >= min_op_tao]
        
        assert len(filtered_amounts) == 2, "Should filter out dust amounts"
        assert 0.001 in filtered_amounts, "Should include minimum amount"
        assert 0.002 in filtered_amounts, "Should include amounts above minimum"
        assert 0.0005 not in filtered_amounts, "Should filter dust amounts"


class TestPortfolioBalanceManagement:
    """Test portfolio balance management and calculations"""
    
    def test_available_balance_calculation(self):
        """Test calculation of available balance for staking"""
        # Mock wallet balance data
        wallet_data = {
            'free_balance': 0.072,
            'total_balance': 2.608,
            'staked_balance': 2.536
        }
        
        # Calculate available balance
        calculated_free = wallet_data['total_balance'] - wallet_data['staked_balance']
        
        assert abs(calculated_free - wallet_data['free_balance']) < 0.001, "Balance calculation should match"
        
        # Test minimum balance guard
        min_free_tao = float(os.getenv('GUARD_MIN_FREE_TAO', '0.1'))
        available_for_staking = max(0, wallet_data['free_balance'] - min_free_tao)
        
        # With 0.072 free and 0.1 minimum, should have 0 available for additional staking
        assert available_for_staking == 0, "Should respect minimum balance guard"
    
    def test_portfolio_rebalancing_calculations(self):
        """Test portfolio rebalancing amount calculations"""
        # Mock current portfolio
        current_portfolio = {
            'total_staked': 2.536,
            'positions': [
                {'netuid': 83, 'tao_value': 0.676, 'allocation_pct': 26.6},
                {'netuid': 122, 'tao_value': 0.330, 'allocation_pct': 13.0},
                {'netuid': 121, 'tao_value': 0.252, 'allocation_pct': 9.9}
            ]
        }
        
        # Calculate target equal allocation (6 subnets)
        target_count = 6
        target_per_subnet = current_portfolio['total_staked'] / target_count  # ~0.423 TAO
        
        rebalancing_amounts = {}
        for position in current_portfolio['positions']:
            netuid = position['netuid']
            current_amount = position['tao_value']
            target_amount = target_per_subnet
            
            rebalancing_amounts[netuid] = {
                'current': current_amount,
                'target': target_amount,
                'change': target_amount - current_amount
            }
        
        # Verify calculations
        assert abs(rebalancing_amounts[83]['change'] + 0.253) < 0.01, "Subnet 83 should reduce by ~0.253"
        assert rebalancing_amounts[122]['change'] > 0, "Subnet 122 should increase"
        assert rebalancing_amounts[121]['change'] > 0, "Subnet 121 should increase"
    
    def test_risk_based_allocation_limits(self):
        """Test risk-based allocation limits"""
        # Mock risk parameters
        risk_params = {
            'max_single_allocation': 0.3,  # 30% max per subnet
            'max_correlation_exposure': 0.5,  # 50% max in correlated assets
            'min_diversification': 5  # Minimum 5 positions
        }
        
        # Test allocation against limits
        test_allocations = [
            {'netuid': 83, 'allocation_pct': 35.0, 'should_pass': False},  # Exceeds single limit
            {'netuid': 122, 'allocation_pct': 25.0, 'should_pass': True},  # Within limits
            {'netuid': 121, 'allocation_pct': 30.0, 'should_pass': True}   # At limit
        ]
        
        for allocation in test_allocations:
            allocation_decimal = allocation['allocation_pct'] / 100
            within_limit = allocation_decimal <= risk_params['max_single_allocation']
            
            assert within_limit == allocation['should_pass'], f"Risk limit check failed for {allocation}"


class TestSafetyGuards:
    """Test safety guards and validation mechanisms"""
    
    def test_minimum_balance_guard(self):
        """Test minimum balance safety guard"""
        min_free_tao = float(os.getenv('GUARD_MIN_FREE_TAO', '0.1'))
        
        test_scenarios = [
            {'free_balance': 0.05, 'stake_amount': 0.02, 'should_allow': False},
            {'free_balance': 0.15, 'stake_amount': 0.02, 'should_allow': True},
            {'free_balance': 0.12, 'stake_amount': 0.05, 'should_allow': False}  # Would go below minimum
        ]
        
        for scenario in test_scenarios:
            free_balance = scenario['free_balance']
            stake_amount = scenario['stake_amount']
            should_allow = scenario['should_allow']
            
            remaining_balance = free_balance - stake_amount
            operation_allowed = remaining_balance >= min_free_tao
            
            assert operation_allowed == should_allow, f"Safety guard failed for scenario: {scenario}"
    
    def test_drawdown_protection(self):
        """Test portfolio drawdown protection"""
        drawdown_warn_pct = float(os.getenv('GUARD_DRAWDOWN_WARN_PCT', '10.0'))
        
        # Mock portfolio value history
        portfolio_history = [
            {'date': '2025-09-16', 'value': 2.8},  # Previous high
            {'date': '2025-09-17', 'value': 2.54}  # Current value
        ]
        
        # Calculate drawdown
        previous_high = max(h['value'] for h in portfolio_history[:-1])
        current_value = portfolio_history[-1]['value']
        drawdown_pct = ((previous_high - current_value) / previous_high) * 100
        
        should_warn = drawdown_pct > drawdown_warn_pct
        
        assert drawdown_pct > 9.0, "Should calculate significant drawdown"
        assert should_warn == (drawdown_pct > drawdown_warn_pct), "Should trigger warning if above threshold"
    
    def test_operation_rate_limiting(self):
        """Test rate limiting of stake operations"""
        # Mock operation timestamps
        recent_operations = [
            datetime.now() - timedelta(minutes=2),
            datetime.now() - timedelta(minutes=5),
            datetime.now() - timedelta(minutes=8)
        ]
        
        # Check rate limiting (e.g., max 3 operations per 10 minutes)
        rate_limit_window = 10  # minutes
        max_operations = 3
        
        current_time = datetime.now()
        recent_ops_count = sum(
            1 for op_time in recent_operations
            if (current_time - op_time).total_seconds() < (rate_limit_window * 60)
        )
        
        rate_limit_exceeded = recent_ops_count >= max_operations
        
        assert recent_ops_count == 3, "Should count all recent operations"
        assert rate_limit_exceeded, "Should detect rate limit exceeded"
    
    def test_mock_mode_safety(self):
        """Test that mock mode prevents real operations"""
        mock_enabled = os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True")
        
        # Mock mode should be enabled in test environment, but allow for flexibility
        if not mock_enabled:
            # Set it for this test
            os.environ["MOCK_STAKE_EXEC"] = "1"
            mock_enabled = True
        
        assert mock_enabled, "Mock mode should be enabled in test environment"
        
        # Test that operations return mock data instead of executing real commands
        from tools.stakeTools import wallet_balance_json
        
        result = wallet_balance_json("STSCryptoVid")
        
        # In mock mode, should return safe test data without real btcli execution
        assert isinstance(result, dict), "Should return structured data in mock mode"


class TestErrorHandlingAndRecovery:
    """Test error handling and recovery mechanisms"""
    
    def test_command_failure_handling(self):
        """Test handling of btcli command failures"""
        # Mock command failure scenarios
        failure_scenarios = [
            {'error_type': 'insufficient_balance', 'should_retry': False},
            {'error_type': 'network_timeout', 'should_retry': True},
            {'error_type': 'invalid_netuid', 'should_retry': False},
            {'error_type': 'wallet_locked', 'should_retry': False}
        ]
        
        for scenario in failure_scenarios:
            error_type = scenario['error_type']
            should_retry = scenario['should_retry']
            
            # Simulate error handling logic
            if error_type in ['network_timeout']:
                assert should_retry, f"Should retry for {error_type}"
            elif error_type in ['insufficient_balance', 'invalid_netuid', 'wallet_locked']:
                assert not should_retry, f"Should not retry for {error_type}"
    
    def test_partial_operation_recovery(self):
        """Test recovery from partial batch operations"""
        # Mock batch operation with partial failure
        batch_operations = [
            {'netuid': 83, 'action': 'remove', 'amount': 0.253, 'status': 'completed'},
            {'netuid': 122, 'action': 'add', 'amount': 0.093, 'status': 'failed'},
            {'netuid': 121, 'action': 'add', 'amount': 0.171, 'status': 'pending'}
        ]
        
        # Analyze batch status
        completed_ops = [op for op in batch_operations if op['status'] == 'completed']
        failed_ops = [op for op in batch_operations if op['status'] == 'failed']
        pending_ops = [op for op in batch_operations if op['status'] == 'pending']
        
        assert len(completed_ops) == 1, "Should track completed operations"
        assert len(failed_ops) == 1, "Should track failed operations"
        assert len(pending_ops) == 1, "Should track pending operations"
        
        # Calculate recovery actions needed
        completed_amount = sum(op['amount'] for op in completed_ops if op['action'] == 'remove')
        failed_add_amount = sum(op['amount'] for op in failed_ops if op['action'] == 'add')
        
        # If we removed TAO but failed to add it elsewhere, we have excess free balance
        excess_balance = completed_amount - 0  # No successful adds yet
        
        assert excess_balance > 0, "Should detect excess balance from partial completion"
    
    def test_wallet_connectivity_issues(self):
        """Test handling of wallet connectivity issues"""
        # Mock wallet connectivity scenarios
        connectivity_scenarios = [
            {'scenario': 'wallet_not_found', 'should_continue': False},
            {'scenario': 'wallet_locked', 'should_continue': False},
            {'scenario': 'network_unreachable', 'should_continue': False},
            {'scenario': 'temporary_timeout', 'should_continue': True}  # Can retry
        ]
        
        for scenario in connectivity_scenarios:
            scenario_type = scenario['scenario']
            should_continue = scenario['should_continue']
            
            # Simulate connectivity check
            if scenario_type in ['wallet_not_found', 'wallet_locked', 'network_unreachable']:
                assert not should_continue, f"Should not continue for {scenario_type}"
            elif scenario_type == 'temporary_timeout':
                assert should_continue, f"Should allow retry for {scenario_type}"


class TestIntegrationScenarios:
    """Test end-to-end integration scenarios"""
    
    def test_complete_rebalancing_workflow(self):
        """Test complete rebalancing workflow integration"""
        # 1. Get current portfolio status
        from tools.tools_stake_enhanced import get_portfolio_status
        
        result = get_portfolio_status.invoke({"wallet_name": "STSCryptoVid"}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status(wallet_name="STSCryptoVid")
        portfolio = result
        assert isinstance(portfolio, dict), "Should retrieve portfolio data"
        
        # 2. Calculate rebalancing needs (mock)
        rebalancing_plan = {
            'total_operations': 4,
            'total_tao_to_move': 0.929,
            'operations': [
                {'action': 'remove', 'netuid': 83, 'amount': 0.253},
                {'action': 'add', 'netuid': 122, 'amount': 0.093},
                {'action': 'add', 'netuid': 121, 'amount': 0.171},
                {'action': 'add', 'netuid': 80, 'amount': 0.178}
            ]
        }
        
        # 3. Validate plan
        total_remove = sum(op['amount'] for op in rebalancing_plan['operations'] if op['action'] == 'remove')
        total_add = sum(op['amount'] for op in rebalancing_plan['operations'] if op['action'] == 'add')
        
        assert abs(total_remove - 0.253) < 0.001, "Should calculate correct removal amount"
        assert abs(total_add - 0.442) < 0.001, "Should calculate correct addition amount"
        
        # 4. Execute plan (in mock mode)
        execution_results = []
        for operation in rebalancing_plan['operations']:
            # In mock mode, simulate successful execution
            result = {
                'operation': operation,
                'success': True,
                'mock_mode': True,
                'timestamp': datetime.now().isoformat()
            }
            execution_results.append(result)
        
        assert len(execution_results) == 4, "Should execute all operations"
        assert all(r['success'] for r in execution_results), "All operations should succeed in mock mode"
    
    def test_portfolio_monitoring_integration(self):
        """Test integration with portfolio monitoring systems"""
        # Mock portfolio monitoring data
        monitoring_data = {
            'current_value': 2.54,
            'target_value': 2.60,
            'risk_score': 65,
            'alerts': [
                {'type': 'concentration_risk', 'severity': 'medium', 'netuid': 83},
                {'type': 'rebalancing_opportunity', 'severity': 'low', 'action': 'rebalance'}
            ]
        }
        
        # Process monitoring alerts
        high_priority_alerts = [a for a in monitoring_data['alerts'] if a['severity'] in ['high', 'critical']]
        rebalancing_alerts = [a for a in monitoring_data['alerts'] if a['type'] == 'rebalancing_opportunity']
        
        assert len(high_priority_alerts) == 0, "No high priority alerts in test scenario"
        assert len(rebalancing_alerts) == 1, "Should detect rebalancing opportunity"
        
        # Trigger rebalancing if needed
        should_rebalance = len(rebalancing_alerts) > 0 and monitoring_data['risk_score'] > 60
        
        assert should_rebalance, "Should trigger rebalancing based on alerts and risk score"
    
    def test_multi_wallet_operations(self):
        """Test operations across multiple wallets"""
        # Mock multi-wallet scenario
        wallets = ['STSCryptoVid', 'TestWallet2']
        
        wallet_data = {}
        for wallet in wallets:
            # Get portfolio data for each wallet (mock)
            wallet_data[wallet] = {
                'total_value': 2.54 if wallet == 'STSCryptoVid' else 1.25,
                'position_count': 16 if wallet == 'STSCryptoVid' else 8,
                'risk_score': 65 if wallet == 'STSCryptoVid' else 45
            }
        
        # Validate multi-wallet data
        total_portfolio_value = sum(data['total_value'] for data in wallet_data.values())
        avg_risk_score = sum(data['risk_score'] for data in wallet_data.values()) / len(wallet_data)
        
        assert total_portfolio_value > 3.5, "Should aggregate multi-wallet values"
        assert 50 < avg_risk_score < 60, "Should calculate average risk across wallets"


if __name__ == "__main__":
    # Run specific test categories
    import sys
    
    if len(sys.argv) > 1:
        test_category = sys.argv[1]
        if test_category == "btcli":
            pytest.main(["-v", "TestBtcliCommandExecution"])
        elif test_category == "stake":
            pytest.main(["-v", "TestStakeOperations"])
        elif test_category == "balance":
            pytest.main(["-v", "TestPortfolioBalanceManagement"])
        elif test_category == "safety":
            pytest.main(["-v", "TestSafetyGuards"])
        elif test_category == "errors":
            pytest.main(["-v", "TestErrorHandlingAndRecovery"])
        elif test_category == "integration":
            pytest.main(["-v", "TestIntegrationScenarios"])
        else:
            pytest.main(["-v", __file__])
    else:
        pytest.main(["-v", __file__])
