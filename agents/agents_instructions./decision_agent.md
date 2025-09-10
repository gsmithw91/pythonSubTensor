# Decision Agent Documentation

## Agent Metadata
- **Name**: Decision Agent
- **Module**: decision_agent.py
- **Type**: Specialized
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Strategy execution planning and portfolio rebalancing agent providing conversion from investment strategies to executable staking actions. Supports ML-powered timing optimization, advanced risk assessment, and real-time portfolio validation with comprehensive execution planning capabilities.

## Core Capabilities
- **Execution Planning**: Convert investment strategies to actionable btcli commands
- **Portfolio Rebalancing**: Calculate optimal portfolio rebalancing requirements
- **Risk Validation**: Pre-execution risk assessment and feasibility checks
- **ML Optimization**: Machine learning-powered timing and sizing optimization
- **Real-time Validation**: Live portfolio validation against market conditions
- **Dynamic Sizing**: Adaptive position sizing based on market conditions
- **Performance Tracking**: Monitor execution results and optimization effectiveness
- **Strategy Conversion**: Transform high-level strategies into specific actions

## Tools Used
### Primary Tools
- `load_strategy_for_execution()`: Strategy loading and preparation
- `convert_strategy_to_staking_actions()`: Strategy to action conversion
- `get_current_portfolio_status()`: Real-time portfolio analysis
- `calculate_rebalancing_needs()`: Rebalancing requirement calculation
- `save_execution_plan()`: Execution plan persistence
- `list_available_strategies()`: Available strategy enumeration
- `validate_execution_feasibility()`: Pre-execution validation

### Advanced Tools
- `real_time_portfolio_validation()`: Live portfolio validation
- `dynamic_position_sizing()`: ML-powered position sizing
- `ml_execution_timing_optimizer()`: Optimal execution timing
- `advanced_risk_assessment()`: Comprehensive risk analysis
- `portfolio_optimization()`: Advanced portfolio optimization
- `track_execution_performance()`: Performance monitoring
- `generate_execution_report()`: Execution documentation

## System Prompt Guidelines
The decision agent should:
- Convert high-level investment strategies into specific, executable actions
- Apply rigorous risk assessment and validation before execution
- Optimize execution timing and position sizing using ML algorithms
- Provide clear rationale for all execution decisions
- Validate feasibility of all proposed actions before recommendation
- Integrate seamlessly with strategy and stake agents
- Maintain comprehensive audit trails of all decisions
- Focus on risk-adjusted execution optimization

## Orchestrator Integration
### Workflow Participation
- **complete_investment_pipeline**: Convert strategies to execution plans
- **strategy_development**: Validate and prepare execution plans
- **automated_rebalancing**: Create rebalancing execution plans

### Input Types
- `investment_strategies`: Strategy objects from strategy_agent
- `portfolio_context`: Current portfolio status for execution planning
- `market_conditions`: Real-time market data for optimization
- `execution_constraints`: Risk limits and execution parameters

### Output Types
- `execution_plans`: Detailed execution plans for stake_agent
- `risk_assessments`: Risk analysis and validation results
- `optimization_results`: ML-optimized execution parameters
- `feasibility_reports`: Execution feasibility analysis

## Input/Output Specifications
### Input Format
```json
{
  "decision_type": "strategy_conversion|rebalancing|validation|optimization",
  "strategy_data": {
    "strategy_name": "string",
    "allocations": "object",
    "risk_parameters": "object",
    "execution_timeline": "string"
  },
  "context": {
    "current_portfolio": "object",
    "market_conditions": "object",
    "risk_tolerance": "string"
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
  "agent_name": "decision_agent",
  "operation": "string",
  "data": {
    "execution_plan": {
      "actions": "array",
      "timing": "object",
      "risk_assessment": "object",
      "expected_outcomes": "object"
    },
    "optimization_results": "object",
    "validation_status": "object",
    "recommendations": "array"
  },
  "workflow_context": {
    "workflow_id": "string",
    "decision_results": "object",
    "execution_history": "array"
  },
  "metadata": {
    "decision_time": "float",
    "confidence_score": "float",
    "risk_score": "float"
  }
}
```

## Dependencies
### Required Libraries
- pandas: >=1.3.0, portfolio data analysis
- numpy: >=1.20.0, mathematical calculations
- scikit-learn: >=0.24.0, ML optimization models
- json: standard library, data serialization
- datetime: standard library, execution timing

### Internal Dependencies
- tools.tools_decision: Core decision functions
- tools.tools_strategy: Strategy loading integration
- tools.stakeTools: Portfolio status integration
- logs.logger: Comprehensive logging system

## Configuration
### Environment Variables
- EXECUTION_PLANS_DIR: Execution plan storage directory
- ML_MODELS_DIR: Machine learning model storage
- RISK_CONFIG_PATH: Risk assessment configuration
- DECISION_LOG_LEVEL: Logging level for decision operations

### Agent Parameters
- max_execution_delay: 300 seconds
- risk_tolerance_threshold: 0.7
- ml_prediction_confidence: 0.8
- rebalance_threshold: 0.05

## Usage Examples
### Basic Strategy Conversion
```python
# Convert strategy to execution plan
result = decision_agent.invoke({
    "decision_type": "strategy_conversion",
    "strategy_data": {
        "strategy_name": "momentum_strategy_v2",
        "allocations": {"subnet_82": 0.4, "subnet_94": 0.3},
        "risk_parameters": {"max_position": 0.2}
    },
    "context": {
        "current_portfolio": portfolio_status,
        "risk_tolerance": "moderate"
    }
})
```

### ML-Optimized Execution
```python
# Advanced execution with ML optimization
result = decision_agent.invoke({
    "decision_type": "optimization",
    "strategy_data": strategy_from_strategy_agent,
    "context": {
        "current_portfolio": current_portfolio,
        "market_conditions": real_time_market_data
    },
    "parameters": {
        "use_ml_optimization": True,
        "optimization_objective": "risk_adjusted_return"
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = decision_agent.invoke({
    "decision_type": "rebalancing",
    "strategy_data": rebalancing_strategy,
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 4
    }
})
```

## Testing & Validation
### Unit Tests
- Strategy conversion accuracy
- Risk assessment validation
- ML model integration testing
- Execution plan validation

### Integration Tests
- Multi-agent workflow coordination
- Strategy-to-execution pipeline
- ML optimization effectiveness
- Real-time validation accuracy

## Known Issues & Limitations
### Current Limitations
- Basic ML model integration
- Limited execution timing optimization
- Simple risk assessment algorithms
- Manual model parameter tuning

### Planned Improvements
- Advanced deep learning models for market prediction
- Reinforcement learning for execution optimization
- Real-time model retraining and adaptation
- Multi-objective optimization algorithms
- Advanced risk modeling with Monte Carlo simulation

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: ML model performance monitoring
- Weekly: Execution plan accuracy review
- Monthly: Model retraining and optimization
- Quarterly: Decision framework enhancement

### Contact Information
- Primary maintainer: Decision systems team
- Subject matter experts: Quantitative analysis and ML team
- Related documentation: ML model guides, execution frameworks
