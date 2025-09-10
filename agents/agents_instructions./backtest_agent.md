# Backtest Agent

## Agent Metadata
- **Name**: Backtest Agent
- **Type**: Analysis Agent
- **Purpose**: Historical Strategy Backtesting
- **Model**: Ollama (configurable)
- **Dependencies**: LangGraph, tools_backtest_simple

## Purpose & Scope

The Backtest Agent provides simple historical backtesting capabilities over subnet OHLC (Open, High, Low, Close) series data. It enables users to test investment strategies against historical data to evaluate their potential performance and risk characteristics.

This agent focuses on equal-weight backtesting strategies over recent time periods, generating performance metrics and visual charts for analysis.

## Core Capabilities

- **Equal-Weight Backtesting**: Run equal-weight portfolio backtests across multiple subnets
- **Historical Analysis**: Analyze performance over configurable time periods (hours from end)
- **Metrics Generation**: Calculate key performance metrics (returns, volatility, Sharpe ratio)
- **Chart Creation**: Generate visual charts showing backtest results and performance
- **Database Recording**: Record backtest results in database for future reference

## Tools Used

### Primary Tools
- `run_backtest_equal_weight`: Execute equal-weight backtest with specified parameters
  - Parameters: netuids (subnet IDs), hours_from_end (time period), res (resolution)
  - Outputs: Performance metrics, chart path, database entry

## System Prompt Guidelines

- Keep responses concise and focused on backtest execution
- When asked to backtest, immediately call the appropriate tool
- Use run_backtest_equal_weight for equal-weight strategy testing
- Provide clear feedback on backtest results and metrics
- Include chart paths and database entries in responses
- Handle parameter validation for subnet IDs and time periods

## Orchestrator Integration

### Workflow Participation
- **Strategy Validation**: Validate investment strategies through historical backtesting
- **Performance Analysis**: Analyze historical performance of subnet combinations
- **Risk Assessment**: Evaluate risk characteristics through backtesting

### Input Types
- Subnet ID lists for backtesting
- Time period specifications (hours from end)
- Resolution parameters for OHLC data
- Strategy parameters for testing

### Output Types
- Backtest performance metrics
- Chart file paths for visualization
- Database entries for result tracking
- Risk and return analysis

## Usage Examples

### Basic Equal-Weight Backtest
```
User: "Backtest subnets 18, 82, 94 over the last 24 hours"
Agent: Executes run_backtest_equal_weight with netuids=[18,82,94], hours_from_end=24
```

### Multi-Subnet Performance Analysis
```
User: "Run a backtest on top 5 subnets for the past week"
Agent: Configures and executes backtest with appropriate parameters and time period
```

### Strategy Validation
```
User: "Test equal-weight strategy across subnets 1, 27, 83 for 48 hours"
Agent: Runs backtest and provides performance metrics, charts, and analysis
```

## Configuration Options

- **netuids**: List of subnet IDs to include in backtest
- **hours_from_end**: Number of hours back from current time to analyze
- **res**: Resolution for OHLC data (1m, 5m, 15m, 1h, 1d)
- **temperature**: LLM temperature (default: 0.0 for consistent results)

## Output Format

- Performance metrics (returns, volatility, Sharpe ratio)
- Chart file paths for visualization
- Database entry confirmations
- Summary statistics and analysis
- Risk assessment results

## Integration Notes

- Designed for orchestrator-driven workflows
- Compatible with strategy and analysis agents
- Outputs suitable for decision-making processes
- Supports multiple time periods and resolutions
- Database integration for result persistence
