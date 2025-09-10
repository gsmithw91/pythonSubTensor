# Tools BTCLI Documentation

## Tool Metadata
- **Name**: BTCLI Integration Tools
- **Module**: tools_btcli.py
- **Type**: Integration
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Comprehensive btcli command-line interface integration toolkit providing wallet management, staking operations, network queries, and blockchain interactions. Supports automated password handling, command execution, and result parsing for seamless Bittensor network integration.

## Core Functions
- **execute_btcli_command**: Generic btcli command execution with error handling
- **get_wallet_balance**: Wallet balance queries with JSON parsing
- **list_stake_positions**: Stake position enumeration and analysis
- **execute_stake_operation**: Staking and unstaking operations
- **query_network_info**: Network status and information queries
- **manage_wallet_operations**: Wallet creation and management
- **validate_btcli_installation**: btcli installation and version validation
- **parse_btcli_output**: Output parsing and data extraction
- **handle_btcli_errors**: Error handling and recovery mechanisms
- **configure_btcli_environment**: Environment configuration and setup
- **batch_btcli_operations**: Batch command execution
- **monitor_btcli_performance**: Performance monitoring and optimization
- **secure_credential_handling**: Secure password and key management
- **format_btcli_results**: Result formatting and standardization

## LangChain Tools
- `execute_btcli_command()`: Generic command execution
- `get_wallet_balance()`: Balance query operations
- `list_stake_positions()`: Stake position listing
- `execute_stake_operation()`: Staking operations
- `query_network_info()`: Network information queries
- `manage_wallet_operations()`: Wallet management
- `validate_btcli_installation()`: Installation validation
- `parse_btcli_output()`: Output parsing
- `handle_btcli_errors()`: Error handling
- `configure_btcli_environment()`: Environment setup
- `batch_btcli_operations()`: Batch operations
- `monitor_btcli_performance()`: Performance monitoring
- `secure_credential_handling()`: Credential management
- `format_btcli_results()`: Result formatting

## Function Documentation Guidelines
- Clear parameter descriptions with btcli command syntax and options
- Return value specifications with parsed output and status codes
- Usage examples for different btcli operations and scenarios
- Error handling for command failures and network issues
- Security considerations for credential and password handling
- Performance optimization for batch operations
- Network connectivity and timeout management

## Agent Integration
### Used By Agents
- stake_agent: Primary consumer for staking operations
- subnet_data_agent: Network queries and data collection
- portfolio_insights_agent: Balance and position queries
- orchestrator_agent: Coordinates btcli operations

### Tool Dependencies
- subprocess: Command execution and process management
- json: Output parsing and data serialization
- os: Environment variable and system integration
- pathlib: File system operations for wallets
- expect: Automated password handling (pexpect)

## Configuration
### Environment Variables
- BTCLI_PASSWORD: Automated password for btcli operations
- BTCLI_PATH: Custom btcli installation path
- WALLET_DIR: Wallet storage directory
- BTCLI_TIMEOUT: Command timeout (default: 300s)

### Parameters
- default_wallet_name: "default" (default wallet identifier)
- command_timeout: 300 seconds
- retry_attempts: 3 (failed command retries)
- json_output_preferred: True (prefer JSON output format)

## Usage Examples
### Basic Usage
```python
# Get wallet balance
balance = get_wallet_balance(wallet_name="STSCryptoVid")

# List stake positions
stakes = list_stake_positions(wallet_name="STSCryptoVid")

# Execute staking operation
result = execute_stake_operation(
    action="add",
    netuid=82,
    amount="1.0",
    wallet_name="STSCryptoVid",
    hotkey="TestHotKey"
)
```

### Advanced Usage
```python
# Batch btcli operations
operations = [
    {"command": "wallet balance", "wallet": "STSCryptoVid"},
    {"command": "stake list", "wallet": "STSCryptoVid"},
    {"command": "subnet list"}
]
results = batch_btcli_operations(operations)

# Network information queries
network_info = query_network_info(
    queries=["subnet list", "network info", "validator list"]
)

# Secure staking with automated password
stake_result = execute_stake_operation(
    action="add",
    netuid=18,
    amount="5.0",
    wallet_name="STSCryptoVid",
    hotkey="ProductionHotKey",
    auto_confirm=True,
    use_password_automation=True
)
```

### Agent Integration Example
```python
# How stake_agent uses btcli tools
from tools.tools_btcli import execute_stake_operation
result = execute_stake_operation.invoke({
    "action": "add",
    "netuid": 82,
    "amount": "1.0",
    "wallet_name": "STSCryptoVid",
    "hotkey": "TestHotKey",
    "auto_confirm": True
})
```

## Testing & Validation
### Unit Tests
- tests/test_btcli_tools.py: Core function testing
- Command execution validation
- Output parsing accuracy testing
- Error handling verification

### Integration Tests
- Live btcli operation testing
- Multi-agent btcli workflow validation
- Network connectivity testing
- Performance benchmarking

## Performance Considerations
- Memory usage: Efficient command output processing
- Processing time: Optimized command execution
- Network latency: Timeout and retry handling
- Concurrent operations: Thread-safe btcli execution
- Resource usage: Process management and cleanup

## Error Handling
### Common Errors
- CommandExecutionError: btcli command failures
- NetworkError: Bittensor network connectivity issues
- AuthenticationError: Wallet or password authentication failures
- TimeoutError: Command execution timeout

### Logging
- btcli_logger: btcli operation logging
- Command execution tracking
- Error recovery and debugging information
- Performance metrics and optimization data

## Dependencies
### Required Libraries
- subprocess: standard library, process execution
- json: standard library, output parsing
- os: standard library, environment management
- pathlib: standard library, file operations
- pexpect: >=4.8.0, automated password handling

### Internal Dependencies
- tools.response_formatter: Standardized response formatting
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Enhancement Opportunities
### Current Limitations
- Basic output parsing mechanisms
- Limited concurrent operation support
- Simple error recovery strategies
- Manual performance optimization

### Planned Improvements
- Advanced output parsing with structured data extraction
- Concurrent btcli operation management
- Machine learning-based error prediction and recovery
- Automated performance optimization
- Real-time btcli operation monitoring

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation creation and function cataloging

### Maintenance Schedule
- Daily btcli operation monitoring
- Weekly performance optimization review
- Monthly security and credential audit
- Quarterly btcli integration enhancement

### Contact Information
- Primary maintainer: Blockchain integration team
- Subject matter experts: Bittensor network specialists
- Related documentation: btcli guides, wallet management procedures
