# Rebalance Agent

## Agent Metadata
- **Name**: Rebalance Agent
- **Type**: Portfolio Management Agent
- **Purpose**: Portfolio Rebalancing Planning and Execution
- **Model**: Ollama (configurable)
- **Dependencies**: tools_database, tools_stake_enhanced

## Purpose & Scope

The Rebalance Agent plans and executes portfolio rebalancing using targets stored in the database. It provides simple tools to compute drift versus targets, report rebalancing summaries, and execute automated rebalancing operations with safety controls.

This agent focuses on maintaining optimal portfolio allocations based on predefined targets and market conditions.

## Core Capabilities

- **Rebalancing Status**: Compute drift versus targets and provide summary reports
- **Automated Execution**: Execute auto_rebalance_portfolio with dry-run safety defaults
- **Target Management**: Load and manage rebalancing targets from database
- **Drift Analysis**: Analyze portfolio drift and recommend rebalancing actions
- **Safety Controls**: Built-in dry-run mode and validation checks

## Tools Used

### Primary Tools
- `rebalance_status`: Compute drift vs targets and report summary
- `rebalance_now`: Execute auto_rebalance_portfolio (dry_run by default)
- `list_rebalance_targets`: Load rebalancing targets from database
- `get_alert_settings`: Retrieve alert settings for target snapshots

## System Prompt Guidelines

- Focus on portfolio rebalancing planning and execution
- Always use dry-run mode by default for safety
- Provide clear drift analysis and rebalancing recommendations
- Load targets from database with proper wallet and snapshot handling
- Execute rebalancing operations with comprehensive validation
- Report detailed results of rebalancing actions

## Orchestrator Integration

### Workflow Participation
- **Automated Rebalancing**: Execute scheduled portfolio rebalancing
- **Portfolio Review**: Analyze drift and recommend rebalancing actions
- **Risk Management**: Maintain optimal portfolio allocations

### Input Types
- Rebalancing status requests
- Portfolio drift analysis queries
- Automated rebalancing execution commands
- Target management operations

### Output Types
- Drift analysis reports
- Rebalancing execution results
- Target loading confirmations
- Portfolio allocation recommendations

## Usage Examples

### Rebalancing Status Check
```
User: "Check my portfolio rebalancing status"
Agent: Computes drift vs targets and provides comprehensive summary
```

### Execute Rebalancing
```
User: "Rebalance my portfolio now"
Agent: Executes auto_rebalance_portfolio with safety checks and validation
```

### Drift Analysis
```
User: "Show me how far my portfolio has drifted from targets"
Agent: Analyzes current allocations vs targets and recommends actions
```

## Configuration Options

- Default wallet name from environment/config
- Snapshot ID for target retrieval
- Dry-run mode settings (default: enabled)
- Rebalancing thresholds and limits
- Safety validation parameters

## Integration Notes

- Integrates with database agent for target management
- Compatible with stake agent for execution operations
- Uses alert settings for snapshot management
- Provides safety controls with dry-run defaults
- Supports both manual and automated rebalancing workflows
