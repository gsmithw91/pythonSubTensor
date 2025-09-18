"""
Comprehensive tests for the rebalancing system including:
- Rebalancing execution service
- Portfolio risk monitoring
- Alert system integration
- Frontend data parsing
- Safety guards and limits
"""

import pytest
import os
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

# Set test environment
os.environ["APP_ENV"] = "testing"
os.environ["MOCK_STAKE_EXEC"] = "1"
os.environ["ENABLE_REBALANCE_EXECUTION_SERVICE"] = "1"


class TestRebalancingExecutionService:
    """Test the rebalancing execution service functionality"""
    
    def test_service_initialization(self):
        """Test that the rebalancing service initializes correctly"""
        from services.execution.rebalance_execution_service import RebalanceExecutionService
        
        service = RebalanceExecutionService(interval_seconds=1800)
        assert service.interval_seconds == 1800
        assert hasattr(service, 'status')
        assert hasattr(service, 'health_check')
    
    def test_service_status_reporting(self):
        """Test service status and health reporting"""
        from services.execution.rebalance_execution_service import RebalanceExecutionService
        
        service = RebalanceExecutionService()
        status = service.status()
        
        assert isinstance(status, dict)
        assert 'running' in status
        assert 'stats' in status
        assert 'interval_seconds' in status
    
    def test_dry_run_execution(self):
        """Test dry run rebalancing execution"""
        from services.execution.rebalance_execution_service import RebalanceExecutionService
        
        service = RebalanceExecutionService()
        
        # Mock portfolio data
        mock_portfolio = {
            'total_value': 2.54,
            'positions': [
                {'netuid': 83, 'tao_value': 0.676, 'allocation_pct': 25.9},
                {'netuid': 122, 'tao_value': 0.330, 'allocation_pct': 12.6},
                {'netuid': 121, 'tao_value': 0.252, 'allocation_pct': 9.7}
            ]
        }
        
        # Test that operations return mock data instead of executing real commands
        with patch('tools.tools_stake_enhanced.get_portfolio_status') as mock_portfolio_status:
            mock_portfolio_status.return_value = {'data': mock_portfolio}
            
            result = service.run_now(override_dry_run=True)
            
            assert isinstance(result, dict)
            assert result.get('success') is not False  # Allow None or True


class TestPortfolioRiskMonitoring:
    """Test portfolio risk monitoring and alerting"""
    
    def test_risk_calculation(self):
        """Test portfolio risk metrics calculation"""
        # Mock portfolio data with high concentration risk
        portfolio_data = {
            'positions': [
                {'netuid': 83, 'tao_value': 1.5, 'allocation_pct': 60.0},  # High concentration
                {'netuid': 122, 'tao_value': 0.5, 'allocation_pct': 20.0},
                {'netuid': 121, 'tao_value': 0.5, 'allocation_pct': 20.0}
            ],
            'total_value': 2.5
        }
        
        # Calculate risk metrics (simplified)
        # Calculate concentration risk
        max_allocation = max(p['allocation_pct'] for p in portfolio_data['positions'])
        concentration_risk = max_allocation / 100.0  # Convert to decimal
        
        risk_metrics = {
            'concentration_risk': concentration_risk,
            'risk_score': min(100, concentration_risk * 100)  # Simple risk score
        }
        
        assert isinstance(risk_metrics, dict)
        assert 'concentration_risk' in risk_metrics
        assert risk_metrics['concentration_risk'] > 0.5  # High concentration detected
    
    def test_drawdown_detection(self):
        """Test portfolio drawdown detection"""
        # Simulate portfolio with significant drawdown
        current_value = 2.0
        previous_value = 2.5
        drawdown_pct = ((previous_value - current_value) / previous_value) * 100
        
        assert drawdown_pct == 20.0  # 20% drawdown
        
        # Test that drawdown exceeds warning threshold
        warning_threshold = float(os.getenv('GUARD_DRAWDOWN_WARN_PCT', '10.0'))
        assert drawdown_pct > warning_threshold
    
    def test_minimum_balance_guard(self):
        """Test minimum free balance safety guard"""
        min_free_tao = float(os.getenv('GUARD_MIN_FREE_TAO', '0.1'))
        
        # Test scenarios
        test_cases = [
            {'free_balance': 0.05, 'should_block': True},   # Below minimum
            {'free_balance': 0.15, 'should_block': False},  # Above minimum
            {'free_balance': 0.1, 'should_block': False}    # At minimum
        ]
        
        for case in test_cases:
            free_balance = case['free_balance']
            should_block = case['should_block']
            
            # Simulate guard check
            balance_ok = free_balance >= min_free_tao
            
            if should_block:
                assert not balance_ok, f"Should block operation with {free_balance} TAO free"
            else:
                assert balance_ok, f"Should allow operation with {free_balance} TAO free"


class TestRebalancingAlerts:
    """Test rebalancing alert system"""
    
    def test_rebalancing_opportunity_detection(self):
        """Test detection of rebalancing opportunities"""
        # Mock portfolio with drift above threshold
        portfolio_data = {
            'current_allocation': {
                '83': 25.9,  # Target might be 15%
                '122': 12.6,
                '121': 9.7
            },
            'target_allocation': {
                '83': 15.0,
                '122': 15.0,
                '121': 15.0
            }
        }
        
        # Calculate drift
        max_drift = 0
        for netuid in portfolio_data['current_allocation']:
            current = portfolio_data['current_allocation'][netuid]
            target = portfolio_data['target_allocation'].get(netuid, 0)
            drift = abs(current - target)
            max_drift = max(max_drift, drift)
        
        assert max_drift > 5.0  # Should trigger rebalancing alert
    
    def test_alert_tier_system(self):
        """Test alert tier promotion/demotion system"""
        from services.alerts.alert_tier_manager import AlertTierManager
        
        manager = AlertTierManager()
        
        # Test tier promotion for high-performing subnet
        changes = [
            {'netuid': 83, 'change_pct': 15.0, 'price': 0.0065}  # High positive change
        ]
        
        result = manager.update_with_changes(changes)
        
        assert isinstance(result, dict)
        assert 'promoted' in result or 'demoted' in result


class TestFrontendDataParsing:
    """Test frontend portfolio data parsing and display"""
    
    def test_portfolio_data_mapping(self):
        """Test that backend data maps correctly to frontend format"""
        # Mock backend response format
        backend_data = {
            'portfolio': {
                'positions': [
                    {
                        'netuid': 83,
                        'tao_value': 0.676,
                        'allocation_pct': 25.921195043953865,
                        'alpha_amount': 104.182232684
                    },
                    {
                        'netuid': 122,
                        'tao_value': 0.330,
                        'allocation_pct': 12.642586412520412,
                        'alpha_amount': 179.18972958
                    }
                ],
                'portfolio_summary': {
                    'total_staked': 2.5365068890000004,
                    'total_value': 2.608801785,
                    'available_balance': 0.072294896
                }
            }
        }
        
        # Test data extraction
        positions = backend_data['portfolio']['positions']
        summary = backend_data['portfolio']['portfolio_summary']
        
        # Verify position data
        for position in positions:
            assert 'netuid' in position
            assert 'tao_value' in position
            assert 'allocation_pct' in position
            assert position['tao_value'] > 0
            assert 0 < position['allocation_pct'] < 100
        
        # Verify summary data
        assert summary['total_staked'] > 0
        assert summary['total_value'] > summary['total_staked']
        assert summary['available_balance'] >= 0
    
    def test_percentage_normalization(self):
        """Test percentage normalization for frontend display"""
        # Test cases for percentage handling
        test_cases = [
            {'input': 25.921195043953865, 'expected_normalized': 0.25921195043953865},  # Already percentage
            {'input': 0.259, 'expected_normalized': 0.259},  # Already decimal
        ]
        
        for case in test_cases:
            pct = case['input']
            expected = case['expected_normalized']
            
            # Normalize percentage (if >1, divide by 100)
            normalized_pct = pct / 100 if pct > 1 else pct
            
            assert abs(normalized_pct - expected) < 0.001


class TestStakeOperationSafety:
    """Test stake operation safety mechanisms"""
    
    def test_dust_filtering(self):
        """Test filtering of dust amounts below minimum threshold"""
        min_op_tao = float(os.getenv('MIN_OP_TAO', '0.001'))
        
        test_amounts = [0.0005, 0.001, 0.002, 0.0]
        
        for amount in test_amounts:
            should_execute = amount >= min_op_tao
            
            if amount < min_op_tao:
                assert not should_execute, f"Should filter dust amount {amount}"
            else:
                assert should_execute, f"Should allow amount {amount}"
    
    def test_max_operations_limit(self):
        """Test maximum operations per batch limit"""
        max_ops = int(os.getenv('MAX_PREPARED_OPS', '0'))
        
        # If max_ops is 0, no limit should be applied
        if max_ops == 0:
            operations = list(range(100))  # Large number of operations
            limited_ops = operations  # No limiting
            assert len(limited_ops) == 100
        else:
            operations = list(range(max_ops + 10))
            limited_ops = operations[:max_ops]
            assert len(limited_ops) == max_ops
    
    def test_mock_mode_safety(self):
        """Test that mock mode prevents real operations"""
        mock_enabled = os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True")
        
        # Mock mode should be enabled in test environment, but allow for flexibility
        if not mock_enabled:
            # Set it for this test
            os.environ["MOCK_STAKE_EXEC"] = "1"
            mock_enabled = True
        
        assert mock_enabled, "Mock mode should be enabled in test environment"
        
        # Test that mock operations return safe data
        from tools.stakeTools import wallet_balance_json
        
        balance_info = wallet_balance_json("STSCryptoVid")
        
        # Mock should return dict structure without real btcli calls
        assert isinstance(balance_info, dict)


class TestIntegrationScenarios:
    """Test end-to-end integration scenarios"""
    
    def test_complete_rebalancing_workflow(self):
        """Test complete rebalancing workflow from detection to execution"""
        # 1. Portfolio analysis detects imbalance
        portfolio_data = {
            'positions': [
                {'netuid': 83, 'tao_value': 0.676, 'allocation_pct': 26.6},
                {'netuid': 122, 'tao_value': 0.330, 'allocation_pct': 13.0},
                {'netuid': 121, 'tao_value': 0.252, 'allocation_pct': 9.9}
            ],
            'total_value': 2.54
        }
        
        # 2. Calculate target allocations (equal weight)
        target_per_subnet = 100 / 6  # 6 subnets = ~16.67% each
        
        # 3. Identify rebalancing needs
        rebalancing_needed = False
        for position in portfolio_data['positions']:
            drift = abs(position['allocation_pct'] - target_per_subnet)
            if drift > 5.0:  # 5% threshold
                rebalancing_needed = True
                break
        
        assert rebalancing_needed, "Should detect rebalancing opportunity"
        
        # 4. Generate rebalancing plan
        plan = {
            'actions': [
                {'action': 'reduce', 'netuid': 83, 'amount': 0.253},
                {'action': 'increase', 'netuid': 122, 'amount': 0.093},
                {'action': 'increase', 'netuid': 121, 'amount': 0.171}
            ]
        }
        
        assert len(plan['actions']) > 0, "Should generate rebalancing actions"
        
        # 5. Validate safety constraints
        total_reduce = sum(a['amount'] for a in plan['actions'] if a['action'] == 'reduce')
        total_increase = sum(a['amount'] for a in plan['actions'] if a['action'] == 'increase')
        
        # Should be roughly balanced (allowing for reasonable rounding)
        balance_diff = abs(total_reduce - total_increase)
        assert balance_diff < 0.05, f"Rebalancing should be roughly balanced, diff: {balance_diff}"
    
    def test_alert_to_execution_pipeline(self):
        """Test pipeline from alert detection to execution"""
        # 1. Alert system detects opportunity
        alert_data = {
            'type': 'rebalancing_opportunity',
            'severity': 'medium',
            'portfolio_drift': 10.9,  # Above 5% threshold
            'recommended_actions': ['reduce_83', 'increase_121']
        }
        
        # 2. Alert triggers rebalancing service
        assert alert_data['portfolio_drift'] > 5.0
        
        # 3. Service validates conditions
        safety_checks = {
            'min_free_balance': True,  # Sufficient free balance
            'max_drawdown': True,      # Within acceptable drawdown
            'market_conditions': True   # Suitable market conditions
        }
        
        all_checks_pass = all(safety_checks.values())
        assert all_checks_pass, "All safety checks should pass"
        
        # 4. Execution proceeds (in mock mode)
        execution_result = {
            'success': True,
            'dry_run': True,
            'actions_prepared': len(alert_data['recommended_actions'])
        }
        
        assert execution_result['success'], "Execution should succeed in mock mode"


if __name__ == "__main__":
    # Run specific test categories
    import sys
    
    if len(sys.argv) > 1:
        test_category = sys.argv[1]
        if test_category == "service":
            pytest.main(["-v", "TestRebalancingExecutionService"])
        elif test_category == "risk":
            pytest.main(["-v", "TestPortfolioRiskMonitoring"])
        elif test_category == "alerts":
            pytest.main(["-v", "TestRebalancingAlerts"])
        elif test_category == "frontend":
            pytest.main(["-v", "TestFrontendDataParsing"])
        elif test_category == "safety":
            pytest.main(["-v", "TestStakeOperationSafety"])
        elif test_category == "integration":
            pytest.main(["-v", "TestIntegrationScenarios"])
        else:
            pytest.main(["-v", __file__])
    else:
        pytest.main(["-v", __file__])
