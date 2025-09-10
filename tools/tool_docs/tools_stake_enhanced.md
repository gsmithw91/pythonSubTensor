# Tools Stake Enhanced Documentation

## Tool Metadata
- **Name**: Enhanced Staking Tools
- **Module**: tools_stake_enhanced.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Advanced staking operations toolkit with batch processing, risk management, portfolio monitoring, and automated rebalancing capabilities. Provides sophisticated portfolio management features for the stake_agent with comprehensive risk controls and execution tracking.

## Core Functions
- **get_portfolio_status**: Comprehensive portfolio analysis with TAO/alpha conversions
- **batch_stake_operations**: Execute multiple staking operations with validation
- **validate_batch_risk_limits**: Risk assessment for batch operations
- **get_risk_config**: Retrieve current risk management configuration
- **update_risk_config**: Modify risk parameters and thresholds
- **auto_rebalance_portfolio**: Automated portfolio rebalancing with risk controls
- **calculate_position_sizes**: Optimal position sizing based on risk parameters
- **monitor_portfolio_performance**: Track portfolio metrics and performance
- **execute_stop_loss_orders**: Automated stop-loss execution
- **generate_portfolio_report**: Comprehensive portfolio analytics
- **validate_stake_operation**: Pre-execution validation with risk checks
- **record_execution_history**: Transaction logging and audit trail
- **calculate_rebalance_targets**: Determine optimal portfolio allocation

## LangChain Tools
- `get_portfolio_status()`: Portfolio analysis and status reporting
- `batch_stake_operations()`: Multi-operation batch execution
- `validate_batch_risk_limits()`: Risk validation for batch operations
- `get_risk_config()`: Risk configuration retrieval
- `update_risk_config()`: Risk parameter management
- `auto_rebalance_portfolio()`: Automated portfolio rebalancing
- `calculate_position_sizes()`: Position sizing calculations
- `monitor_portfolio_performance()`: Performance tracking
- `execute_stop_loss_orders()`: Stop-loss automation
- `generate_portfolio_report()`: Portfolio analytics
- `validate_stake_operation()`: Pre-execution validation
- `record_execution_history()`: Execution logging
- `calculate_rebalance_targets()`: Rebalancing calculations

## Function Documentation Guidelines
- Comprehensive parameter validation with risk checks
- Return value specifications with portfolio metrics
- Usage examples for batch operations and risk management
- Error handling for btcli failures and validation errors
- Risk management considerations and safety checks
- Portfolio performance tracking and reporting
- Execution history and audit trail maintenance

## Agent Integration
### Used By Agents
- stake_agent: Primary consumer for all enhanced staking functions
- decision_agent: Uses portfolio status for execution planning
- risk_agent: Integrates with risk management functions
- orchestrator_agent: Coordinates complex portfolio operations

### Tool Dependencies
- tools_btcli: Core btcli command execution
- stakeTools: Basic staking operations
- tools_database: Trade ledger recording
- pandas: Portfolio data analysis
- numpy: Risk calculations and metrics

## Configuration
### Environment Variables
- PORTFOLIO_DIR: Portfolio data storage directory
- STAKE_EXEC_LOG_FILE: Execution logging file path
- RISK_CONFIG_PATH: Risk configuration file location

### Parameters
- max_position_size_pct: 20.0 (maximum position size percentage)
- max_total_exposure_pct: 80.0 (maximum portfolio exposure)
- min_cash_reserve_pct: 20.0 (minimum cash reserve)
- rebalance_threshold_pct: 5.0 (rebalancing trigger threshold)
- stop_loss_pct: 15.0 (stop-loss percentage)
- max_daily_trades: 10 (daily trading limit)

## Usage Examples
### Basic Usage
```python
# Get comprehensive portfolio status
portfolio = get_portfolio_status(wallet_name="STSCryptoVid")
risk_config = get_risk_config()
```

### Advanced Usage
```python
# Batch operations with risk validation
operations = [
    {"action": "add", "netuid": 82, "amount": "0.5"},
    {"action": "remove", "netuid": 94, "amount": "1.0"}
]
result = batch_stake_operations(operations, wallet_name="STSCryptoVid")

# Automated rebalancing
rebalance_result = auto_rebalance_portfolio(
    wallet_name="STSCryptoVid",
    target_allocation={"82": 30, "94": 25, "18": 20}
)
```

### Agent Integration Example
```python
# How stake_agent uses enhanced tools
from tools.tools_stake_enhanced import get_portfolio_status
result = get_portfolio_status.invoke({"wallet_name": "STSCryptoVid"})
portfolio_data = result["portfolio_summary"]
```

## Testing & Validation
### Unit Tests
- tests/test_stake_enhanced.py: Enhanced function testing
- Portfolio calculation validation
- Risk management rule testing
- Batch operation validation

### Integration Tests
- End-to-end portfolio management workflows
- Multi-agent coordination testing
- Risk management integration testing
- Performance monitoring validation

## Performance Considerations
- Memory usage: Efficient portfolio data processing
- Processing time: Optimized batch operations
- Risk calculations: Real-time validation
- Database operations: Efficient ledger recording
- Concurrent operations: Thread-safe execution

## Error Handling
### Common Errors
- ValidationError: Risk limit violations or invalid parameters
- ExecutionError: btcli command failures
- PortfolioError: Portfolio calculation errors
- ConfigurationError: Invalid risk configuration

### Logging
- stake_logger: Enhanced staking operation logging
- stake_exec_logger: Execution-specific logging
- Portfolio operation tracking
- Risk management event logging

## Dependencies
### Required Libraries
- pandas: >=1.3.0, portfolio data analysis
- numpy: >=1.20.0, risk calculations
- pathlib: standard library, file operations
- json: standard library, configuration management

### Internal Dependencies
- tools.tools_btcli: Core btcli operations
- tools.stakeTools: Basic staking functions
- tools.tools_database: Trade ledger integration
- tools.response_formatter: Standardized responses

## Enhancement Opportunities
### Current Limitations
- Manual risk parameter tuning
- Basic stop-loss mechanisms
- Limited portfolio optimization algorithms
- Simple rebalancing strategies

### Planned Improvements
- Machine learning-based risk assessment
- Advanced portfolio optimization
- Dynamic risk parameter adjustment
- Sophisticated rebalancing algorithms
- Real-time market integration

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation creation and function cataloging

### Maintenance Schedule
- Weekly risk parameter review
- Monthly portfolio performance analysis
- Quarterly enhancement updates
- Continuous integration testing

### Contact Information
- Primary maintainer: Staking operations team
- Subject matter experts: Risk management team
- Related documentation: Portfolio management guides, risk framework docs
