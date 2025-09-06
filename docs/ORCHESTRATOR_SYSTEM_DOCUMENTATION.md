# Bittensor Multi-Agent Orchestrator System Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture](#architecture)
3. [Agent Descriptions](#agent-descriptions)
4. [Configuration Management](#configuration-management)
5. [Orchestrator Agent](#orchestrator-agent)
6. [Individual Agents](#individual-agents)
7. [Tool System](#tool-system)
8. [Workflow Management](#workflow-management)
9. [State Management](#state-management)
10. [Usage Examples](#usage-examples)
11. [Development Guide](#development-guide)
12. [Troubleshooting](#troubleshooting)

## System Overview

The Bittensor Multi-Agent Orchestrator System is a sophisticated framework designed for automated cryptocurrency trading and portfolio management within the Bittensor ecosystem. The system consists of specialized agents that work together to collect data, analyze markets, generate strategies, and execute trades.

### Key Features
- **Multi-Agent Coordination**: Orchestrated workflows across specialized agents
- **Centralized Configuration**: Unified model and wallet configuration management
- **Real-time Data Processing**: Live market data collection and analysis
- **Automated Trading**: Stake management and portfolio optimization
- **Comprehensive Analytics**: Statistical analysis and performance tracking
- **Extensible Architecture**: Modular design for easy enhancement

### System Components
- **Orchestrator Agent**: Central coordinator for multi-agent workflows
- **Stake Agent**: Portfolio management and trading execution
- **Subnet Data Agent**: Market data collection and export
- **Data Loader Agent**: Data combination and preprocessing
- **Analysis Agent**: Statistical analysis and visualization
- **Strategy Agent**: Investment strategy generation and backtesting
- **Decision Agent**: Trade decision making and execution planning

## Architecture

### High-Level Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    Orchestrator Agent                       │
│                 (Central Coordinator)                       │
└─────────────────────┬───────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│ Data Agents │ │ Analysis    │ │ Trading     │
│             │ │ Agents      │ │ Agents      │
│ • Subnet    │ │ • Analysis  │ │ • Stake     │
│ • Data      │ │ • Strategy  │ │ • Decision  │
│   Loader    │ │             │ │             │
└─────────────┘ └─────────────┘ └─────────────┘
```

### Technical Stack
- **Framework**: LangGraph for state management and agent coordination
- **AI Models**: Ollama with configurable model selection (llama3.1:latest, gpt-oss:20b)
- **Data Storage**: CSV files, JSON state persistence
- **External APIs**: Bittensor CLI (btcli) for blockchain interactions
- **Logging**: Structured logging with agent-specific loggers
- **Configuration**: Environment-based configuration management

## Agent Descriptions

### Agent Complexity Classification
Agents are classified by complexity to optimize resource usage:

**Simple Agents** (use `llama3.1:latest`):
- `orchestrator_agent`: Delegates tasks, minimal processing
- `subnet_data_agent`: Data collection operations
- `data_loader_agent`: File operations and data combination

**Complex Agents** (use `gpt-oss:20b`):
- `analysis_agent`: Statistical analysis and machine learning
- `strategy_agent`: Investment strategy generation
- `decision_agent`: Complex decision making
- `stake_agent`: Portfolio management (upgraded for complexity)

## Configuration Management

### Centralized Configuration (`config/config.py`)

The system uses a centralized configuration approach with the following key functions:

```python
def get_ollama_llm(agent_name: str = None) -> ChatOllama:
    """Get Ollama LLM instance with agent-specific model selection"""
    
def get_agent_model(agent_name: str) -> str:
    """Get the appropriate model for a specific agent"""
    
def get_default_wallet_name() -> str:
    """Get the default wallet name from environment configuration"""
```

### Environment Variables (`.env`)
```bash
# Model Configuration
OLLAMA_MODEL_SIMPLE=llama3.1:latest
OLLAMA_MODEL_COMPLEX=gpt-oss:20b

# Wallet Configuration
BTCLI_WALLET_NAME=STSCryptoVid
BTCLI_HOTKEY_NAME=TestHotKey
BTCLI_PASSWORD=your_password

# API Configuration
OLLAMA_BASE_URL=http://localhost:11434
```

### Agent Complexity Mapping
```python
AGENT_COMPLEXITY = {
    "orchestrator_agent": "simple",
    "subnet_data_agent": "simple", 
    "data_loader_agent": "simple",
    "analysis_agent": "complex",
    "strategy_agent": "complex",
    "decision_agent": "complex",
    "stake_agent": "complex"  # Upgraded for portfolio complexity
}
```

## Orchestrator Agent

### Purpose
The Orchestrator Agent serves as the central coordinator for multi-agent workflows. It manages agent discovery, workflow execution, and state coordination across the entire system.

### Key Capabilities
- **Agent Registry Management**: Maintains registry of available agents and their capabilities
- **Workflow Orchestration**: Executes complex multi-step workflows
- **State Management**: Coordinates state between agents
- **Error Handling**: Manages failures and retries across agent interactions

### Core Tools (`tools/tools_orchestrator.py`)

#### Agent Management
```python
@tool
def list_available_agents() -> Dict[str, Any]:
    """List all available agents and their capabilities"""

@tool  
def get_agent_capabilities(agent_name: str) -> Dict[str, Any]:
    """Get detailed capabilities for a specific agent"""
```

#### Workflow Management
```python
@tool
def create_workflow_state(workflow_name: str, description: str) -> Dict[str, Any]:
    """Create a new workflow state for tracking multi-agent processes"""

@tool
def execute_workflow_step(workflow_id: str, step_name: str, agent_name: str, command: str) -> Dict[str, Any]:
    """Execute a single step in a workflow"""
```

#### Agent Execution
```python
@tool
def execute_agent_command(agent_name: str, command: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute a command on a specific agent"""
```

### Agent Registry
The orchestrator maintains a comprehensive registry of all agents:

```python
AGENT_REGISTRY = {
    "stake_agent": {
        "description": "Portfolio management and staking operations",
        "capabilities": [
            "portfolio_analysis", "stake_management", "wallet_operations",
            "balance_checking", "transaction_execution", "risk_assessment",
            "performance_tracking", "batch_operations", "decision_execution"
        ]
    },
    "subnet_data_agent": {
        "description": "Bittensor network data collection and export",
        "capabilities": [
            "data_collection", "csv_export", "live_snapshots", 
            "historical_data", "subnet_monitoring", "tao_price_data"
        ]
    },
    # ... additional agents
}
```

### Pre-built Workflow Templates
```python
WORKFLOW_TEMPLATES = {
    "complete_analysis": {
        "description": "Complete data collection and analysis pipeline",
        "steps": [
            {"agent": "subnet_data_agent", "action": "collect_subnet_data"},
            {"agent": "data_loader_agent", "action": "combine_datasets"},
            {"agent": "analysis_agent", "action": "generate_analysis"}
        ]
    },
    "investment_strategy": {
        "description": "Generate and execute investment strategy",
        "steps": [
            {"agent": "subnet_data_agent", "action": "collect_market_data"},
            {"agent": "analysis_agent", "action": "analyze_opportunities"},
            {"agent": "strategy_agent", "action": "generate_strategy"},
            {"agent": "stake_agent", "action": "execute_trades"}
        ]
    }
}
```

## Individual Agents

### Stake Agent (`agents/stake_agent.py`)

**Purpose**: Portfolio management, wallet operations, and trade execution

**State Structure**:
```python
class StakeState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    portfolio_data: Optional[Dict[str, Any]]
    wallet_config: Optional[Dict[str, Any]]
    execution_history: Optional[List[Dict[str, Any]]]
```

**Key Tools**:
- `btcli_stake_list`: List current stakes
- `btcli_wallet_balance`: Get wallet balance
- `btcli_stake_add`: Add stake to subnet
- `btcli_stake_remove`: Remove stake from subnet
- `get_portfolio_status`: Comprehensive portfolio analysis

**Capabilities**:
- Real-time portfolio tracking
- Automated staking/unstaking operations
- Risk assessment and position sizing
- Performance analytics
- Batch operation execution

### Subnet Data Agent (`agents/subnet_data_agent.py`)

**Purpose**: Collect and export Bittensor network data

**Key Tools**:
- `save_subnet_pool_history_csv`: Export subnet historical data
- `save_subnets_live_snapshot`: Export current subnet states
- `save_subnet_ohlc_csv`: Export OHLC candlestick data
- `save_tao_history_csv`: Export TAO price history
- `save_tao_ohlc_csv`: Export TAO OHLC data

**Data Outputs**:
- `data/subnetPoolHistPaged/`: Historical subnet performance
- `data/subnetsCurrent/`: Live subnet snapshots
- `data/taoHistory/`: TAO price history
- `data/taoOHLC/`: TAO OHLC data

### Data Loader Agent (`agents/data_loader_agent.py`)

**Purpose**: Data combination, preprocessing, and dataset creation

**Key Tools**:
- `combine_subnet_histories`: Combine multiple subnet datasets
- `combine_tao_subnet_data`: Create TAO-subnet correlation datasets
- `create_custom_dataset`: Flexible dataset creation
- `list_available_data`: Data discovery across directories

**Capabilities**:
- Flexible subnet data combination
- Custom output directory creation
- Data validation and preprocessing
- Analysis-ready dataset generation

### Analysis Agent (`agents/analysis_agent.py`)

**Purpose**: Statistical analysis, visualization, and report generation

**State Structure**:
```python
class AnalysisState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    analysis_results: Optional[Dict[str, Any]]
    workflow_context: Optional[Dict[str, Any]]
    execution_history: Optional[List[Dict[str, Any]]]
```

**Key Tools**:
- `load_csv_data`: Load and parse CSV datasets
- `describe_dataset`: Statistical summaries
- `correlation_analysis`: Correlation matrices with visualization
- `time_series_analysis`: Temporal analysis and trends
- `outlier_detection`: Statistical outlier identification
- `export_analysis_results`: Multi-format result export

### Strategy Agent (`agents/strategy_agent.py`)

**Purpose**: Investment strategy generation and backtesting

**Key Tools**:
- `generate_investment_strategy`: Create investment strategies
- `backtest_strategy`: Historical strategy testing
- `evaluate_strategy_performance`: Performance metrics
- `save_strategy`/`load_strategy`: Strategy persistence

**Strategy Types**:
- Conservative: Low-risk, stable returns
- Balanced: Moderate risk-reward balance
- Aggressive: High-risk, high-reward
- Momentum: Trend-following strategies
- Contrarian: Counter-trend strategies

### Decision Agent (`agents/decision_agent.py`)

**Purpose**: Trade decision making and execution planning

**Capabilities**:
- Multi-factor decision analysis
- Risk-adjusted position sizing
- Execution timing optimization
- Trade validation and approval

## Tool System

### Tool Architecture
All tools follow LangChain's tool pattern with consistent structure:

```python
@tool
def tool_name(parameter: type) -> Dict[str, Any]:
    """Tool description
    
    Args:
        parameter: Parameter description
        
    Returns:
        Standardized response dictionary
    """
```

### Tool Categories

#### Data Collection Tools
- Subnet data export tools
- Market data collection
- Historical data retrieval

#### Analysis Tools
- Statistical analysis functions
- Visualization generators
- Performance calculators

#### Trading Tools
- Wallet operations
- Staking management
- Transaction execution

#### Orchestration Tools
- Agent coordination
- Workflow management
- State synchronization

## Workflow Management

### Workflow State Structure
```python
{
    "workflow_id": "unique_identifier",
    "workflow_name": "descriptive_name",
    "status": "active|completed|failed",
    "created_at": "timestamp",
    "steps": [
        {
            "step_id": "step_identifier",
            "agent": "agent_name",
            "command": "command_string",
            "status": "pending|running|completed|failed",
            "result": "execution_result",
            "timestamp": "execution_time"
        }
    ],
    "context": {
        "shared_data": "cross_agent_data",
        "parameters": "workflow_parameters"
    }
}
```

### Workflow Execution Flow
1. **Initialization**: Create workflow state with unique ID
2. **Step Execution**: Execute each step sequentially or in parallel
3. **State Updates**: Update workflow state after each step
4. **Error Handling**: Manage failures with retry logic
5. **Completion**: Finalize workflow and store results

## State Management

### Agent State Pattern
All agents follow a consistent state management pattern using LangGraph:

```python
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    # Agent-specific state fields
    agent_data: Optional[Dict[str, Any]]
    workflow_context: Optional[Dict[str, Any]]
    execution_history: Optional[List[Dict[str, Any]]]
```

### State Flow
1. **Input Processing**: Parse incoming messages and parameters
2. **Tool Execution**: Execute appropriate tools based on input
3. **State Updates**: Update agent state with results
4. **Response Generation**: Generate structured response
5. **State Persistence**: Save state for future interactions

## Usage Examples

### Basic Wallet Balance Check
```python
from agents.orchestrator_agent import build_orchestrator_agent
from langchain_core.messages import HumanMessage

# Build orchestrator
agent = build_orchestrator_agent()

# Execute wallet balance check
result = agent.invoke({
    "messages": [HumanMessage(content="get wallet balance")]
})

print(result["messages"][-1].content)
```

### Complete Analysis Workflow
```python
# Execute complete analysis pipeline
result = agent.invoke({
    "messages": [HumanMessage(content="run complete analysis for subnets 82 and 94")]
})
```

### Investment Strategy Generation
```python
# Generate investment strategy
result = agent.invoke({
    "messages": [HumanMessage(content="analyze market data and generate conservative investment strategy")]
})
```

### Portfolio Management
```python
# Portfolio operations
result = agent.invoke({
    "messages": [HumanMessage(content="show portfolio status and rebalance if needed")]
})
```

## Development Guide

### Adding New Agents

1. **Create Agent File**: `agents/new_agent.py`
```python
from langgraph.graph import StateGraph, END
from config.config import get_ollama_llm

def build_new_agent():
    # Define state
    # Create tools
    # Build graph
    # Return compiled graph
```

2. **Create Tools**: `tools/tools_new_agent.py`
```python
from langchain.tools import tool

@tool
def new_tool(parameter: str) -> Dict[str, Any]:
    """Tool description"""
    # Tool implementation
```

3. **Register Agent**: Update orchestrator registry
```python
AGENT_REGISTRY["new_agent"] = {
    "description": "Agent description",
    "capabilities": ["capability1", "capability2"]
}
```

4. **Add Complexity Classification**:
```python
AGENT_COMPLEXITY["new_agent"] = "simple"  # or "complex"
```

### Adding New Tools

1. **Define Tool Function**:
```python
@tool
def new_tool(param1: str, param2: int) -> Dict[str, Any]:
    """Tool description
    
    Args:
        param1: Parameter 1 description
        param2: Parameter 2 description
        
    Returns:
        Dict with success, data, and message fields
    """
    try:
        # Tool implementation
        return {
            "success": True,
            "data": result_data,
            "message": "Operation completed successfully"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "Operation failed"
        }
```

2. **Add to Agent Tools List**:
```python
tools = [existing_tool1, existing_tool2, new_tool]
```

### Testing Agents

1. **Unit Testing**:
```python
def test_agent():
    agent = build_agent()
    result = agent.invoke(test_input)
    assert result["success"] == True
```

2. **Integration Testing**:
```python
def test_orchestrator_integration():
    orchestrator = build_orchestrator_agent()
    result = orchestrator.invoke({
        "messages": [HumanMessage(content="test agent command")]
    })
    # Verify result
```

## Troubleshooting

### Common Issues

#### Agent Build Failures
**Symptom**: Agent fails to build or initialize
**Solution**: 
- Check model configuration in `.env`
- Verify tool imports
- Check state type definitions

#### Tool Execution Errors
**Symptom**: Tools return error responses
**Solution**:
- Verify parameter types and values
- Check external dependencies (btcli, APIs)
- Review tool-specific logs

#### Orchestrator Communication Issues
**Symptom**: Agents not responding to orchestrator
**Solution**:
- Verify agent registration in `AGENT_REGISTRY`
- Check direct execution functions
- Review workflow state management

#### Configuration Problems
**Symptom**: Wrong models or wallets being used
**Solution**:
- Verify `.env` file configuration
- Check `get_default_wallet_name()` function
- Ensure centralized config imports

### Debugging Tips

1. **Enable Detailed Logging**:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

2. **Check Agent State**:
```python
print(f"Agent state: {agent_state}")
```

3. **Verify Tool Responses**:
```python
tool_result = tool.invoke(parameters)
print(f"Tool result: {tool_result}")
```

4. **Test Individual Components**:
```python
# Test tool directly
from tools.tool_name import specific_tool
result = specific_tool.invoke(test_params)
```

### Performance Optimization

1. **Model Selection**: Use appropriate complexity models for agents
2. **Caching**: Implement result caching for expensive operations
3. **Parallel Execution**: Use async operations where possible
4. **Resource Management**: Monitor memory and CPU usage

## System Monitoring

### Logging Structure
- **Agent Logs**: Individual agent operation logs
- **Tool Logs**: Detailed tool execution logs  
- **Orchestrator Logs**: Workflow coordination logs
- **Error Logs**: Centralized error tracking

### Key Metrics
- Agent response times
- Tool success rates
- Workflow completion rates
- Resource utilization
- Error frequencies

### Health Checks
- Agent availability
- External service connectivity (btcli, Ollama)
- Data pipeline integrity
- Configuration validation

This documentation provides a comprehensive overview of the Bittensor Multi-Agent Orchestrator System. For specific implementation details, refer to the individual agent and tool files in the codebase.
