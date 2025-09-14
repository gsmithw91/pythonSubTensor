# Stake Agent Documentation

## Agent Metadata
- **Name**: Stake Agent
- **Module**: stake_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Advanced staking operations agent providing comprehensive portfolio management, risk assessment, and automated staking execution. Handles complex staking workflows with batch operations, risk validation, and integration with btcli commands for live Bittensor network operations.

## Core Capabilities
- **Portfolio Management**: Comprehensive portfolio analysis with TAO/alpha conversions
- **Batch Operations**: Multi-operation staking with validation and risk controls
- **Risk Assessment**: Advanced risk management with configurable thresholds
- **Automated Execution**: btcli command automation with password handling
- **Performance Tracking**: Portfolio performance monitoring and reporting
- **Rebalancing**: Automated portfolio rebalancing with ML optimization
- **Validation**: Pre-execution validation with feasibility checks
- **Audit Trail**: Comprehensive execution logging and history

## Tools Used
### Primary Tools
- `get_portfolio_status()`: Portfolio analysis and status reporting
- `batch_stake_operations()`: Multi-operation batch execution
- `validate_batch_risk_limits()`: Risk validation for batch operations
- `stake_add_by_identifier(identifier, tao_amount, wallet_name?, wallet_hotkey?, auto_confirm?)`: Add stake by subnet name or netuid
- `stake_remove_by_identifier(identifier, alpha_amount? | percent?, wallet_name?, wallet_hotkey?, auto_confirm?, dry_run?)`: Remove stake by subnet name or netuid; supports percent-based removal
- `wallet_balance_json()`: Wallet balance queries (legacy)
- `stake_list_json()`: Stake position enumeration (legacy)
- `stake_add_exec()`: Stake addition operations (legacy)
- `stake_remove_exec()`: Stake removal operations (legacy)

### Enhanced Tools
- `auto_rebalance_portfolio()`: Automated portfolio rebalancing
- `calculate_position_sizes()`: Optimal position sizing
- `monitor_portfolio_performance()`: Performance tracking
- `execute_stop_loss_orders()`: Stop-loss automation
- `generate_portfolio_report()`: Portfolio analytics

## System Prompt Guidelines
The stake agent should:
- Prioritize risk management and validation in all operations
- Provide clear portfolio analysis with TAO/alpha conversions
- Execute batch operations efficiently with proper validation
- Maintain comprehensive audit trails for all operations
- Integrate seamlessly with orchestrator workflows
- Handle btcli authentication and password automation
- Provide detailed feedback on operation status and results

### Strict Rules for Tool Use
- Always prefer the name-or-id convenience tools:
  - Use `stake_add_by_identifier.invoke({ "identifier": <name|id>, "tao_amount": <float>, "wallet_name"? })`
  - Use `stake_remove_by_identifier.invoke({ "identifier": <name|id>, "alpha_amount": <float> })` or `{ "percent": <0..1> }`
- Do NOT pass placeholder wallet names like `"my_wallet"` or `"your_wallet_name"`.
  - If `wallet_name` is omitted, the backend will use defaults from configuration.
- When possible, use `.invoke({...})` instead of calling tools positionally.
- If the user specifies a subnet by name, pass it as `identifier` and let the tool resolve it; do not guess netuids.
- For percent-based removals, pass `percent` as a fraction (e.g., `0.2` for 20%). The tool will compute alpha and enforce minimum step.
- Prefer `get_portfolio_status.invoke({ wallet_name? })` for portfolio queries over raw btcli list/wallet calls.

### Tool Usage Cheatsheet
- Show my stakes / portfolio status
  - `get_portfolio_status.invoke({ "wallet_name": "STSCryptoVid" })`

- Remove 20% from a subnet by name
  - `stake_remove_by_identifier.invoke({ "identifier": "Clique AI", "percent": 0.2 })`

- Remove a specific alpha amount by netuid
  - `stake_remove_by_identifier.invoke({ "identifier": 83, "alpha_amount": 27.152 })`

- Stake TAO by name
  - `stake_add_by_identifier.invoke({ "identifier": "Clique AI", "tao_amount": 0.25 })`

- Stake TAO by id
  - `stake_add_by_identifier.invoke({ "identifier": 83, "tao_amount": 0.25 })`

- Batch add (TAO amounts)
  - `batch_stake_operations.invoke({ "stake_operations": [{"netuid": 83, "amount": 0.25}], "validate_before_execution": true })`

## Orchestrator Integration
### Workflow Participation
- **portfolio_review**: Analyze current portfolio and provide recommendations
- **investment_strategy**: Execute investment decisions from strategy agent
- **automated_rebalancing**: Perform portfolio rebalancing operations
- **batch_execution_workflow**: Execute multiple staking operations

### Input Types
- `investment_strategies`: Strategy execution plans from decision agent
- `rebalancing_plans`: Portfolio rebalancing instructions
- `portfolio_requests`: Portfolio analysis and status requests
- `execution_commands`: Direct staking operation commands

### Output Types
- `portfolio_status`: Current portfolio analysis and metrics
- `execution_results`: Staking operation results and confirmations
- `risk_assessments`: Risk analysis and validation results
- `performance_reports`: Portfolio performance analytics

## Input/Output Specifications
### Input Format
```json
{
  "operation_type": "stake_operation|portfolio_analysis|batch_execution",
  "parameters": {
    "wallet_name": "string",
    "operations": [
      {
        "action": "add|remove",
        "netuid": "integer",
        "amount": "float|string",
        "hotkey": "string"
      }
    ],
    "risk_tolerance": "conservative|moderate|aggressive",
    "auto_confirm": "boolean"
  },
  "workflow_context": {
    "workflow_id": "string",
    "step_number": "integer",
    "upstream_results": "object"
  }
}
```

### Output Format
```json
{
  "success": "boolean",
  "agent_name": "stake_agent",
  "operation": "string",
  "data": {
    "portfolio_summary": "object",
    "execution_results": "array",
    "risk_analysis": "object",
    "recommendations": "array"
  },
  "workflow_context": {
    "workflow_id": "string",
    "execution_history": "array"
  },
  "metadata": {
    "execution_time": "float",
    "operations_count": "integer",
    "total_amount": "float"
  }
}
```

## Dependencies
### Required Libraries
- pandas: Portfolio data analysis and calculations
- numpy: Mathematical operations and risk calculations
- pathlib: File system operations
- json: Data serialization and configuration
- datetime: Timestamp management

### Internal Dependencies
- tools.tools_stake_enhanced: Enhanced staking operations
- tools.stakeTools: Core btcli integration
- tools.tools_btcli: Command execution and parsing
- logs.logger: Comprehensive logging system

## Configuration
### Environment Variables
- BTCLI_PASSWORD: Automated password for btcli operations
- WALLET_DIR: Wallet storage directory
- PORTFOLIO_DIR: Portfolio data storage
- STAKE_EXEC_LOG_FILE: Execution logging file

### Agent Parameters
- default_risk_tolerance: "moderate"
- max_concurrent_operations: 5
- validation_timeout: 30 seconds
- retry_attempts: 3

## Usage Examples
### Basic Portfolio Analysis
```python
# Get comprehensive portfolio status
result = stake_agent.invoke({
    "operation_type": "portfolio_analysis",
    "parameters": {
        "wallet_name": "STSCryptoVid",
        "include_recommendations": True
    }
})
```

### Batch Staking Operations
```python
# Execute multiple staking operations
result = stake_agent.invoke({
    "operation_type": "batch_execution",
    "parameters": {
        "wallet_name": "STSCryptoVid",
        "operations": [
            {"action": "add", "netuid": 82, "amount": "1.0", "hotkey": "TestHotKey"},
            {"action": "remove", "netuid": 94, "amount": "0.5", "hotkey": "TestHotKey"}
        ],
        "risk_tolerance": "moderate",
        "auto_confirm": True
    }
})
```

### Orchestrator Integration
```python
# Investment strategy execution
result = stake_agent.invoke({
    "operation_type": "execute_strategy",
    "parameters": {
        "strategy": investment_strategy_from_decision_agent,
        "wallet_name": "STSCryptoVid"
    },
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 5
    }
})
```

## Testing & Validation
### Unit Tests
- Portfolio calculation accuracy
- Risk validation logic
- btcli command construction
- Error handling scenarios

### Integration Tests
- Live btcli operations (testnet)
- Multi-agent workflow coordination
- Orchestrator integration
- Performance benchmarking

## Known Issues & Limitations
### Current Limitations
- btcli dependency for all operations
- Network connectivity requirements
- Password automation security considerations
- Limited concurrent operation support

### Planned Improvements
- Enhanced ML-based risk assessment
- Advanced portfolio optimization algorithms
- Real-time market integration
- Improved concurrent operation handling

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Operation monitoring and error analysis
- Weekly: Performance optimization review
- Monthly: Risk parameter adjustment
- Quarterly: Agent capability enhancement

### Contact Information
- Primary maintainer: Staking operations team
- Subject matter experts: Portfolio management team
- Related documentation: btcli guides, risk management frameworks
