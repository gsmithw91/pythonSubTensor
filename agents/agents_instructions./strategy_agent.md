# Strategy Agent Documentation

## Agent Metadata
- **Name**: Strategy Agent
- **Module**: strategy_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Investment strategy generation and management agent providing comprehensive strategy creation, backtesting, performance tracking, and ML integration. Converts analysis results into actionable investment strategies with risk-adjusted position sizing and comprehensive evaluation metrics.

## Core Capabilities
- **Strategy Generation**: Multi-type investment strategy creation from analysis data
- **Backtesting**: Historical strategy performance validation
- **Performance Tracking**: Real-time strategy performance monitoring
- **Risk Assessment**: Strategy risk analysis and optimization
- **ML Integration**: Machine learning-powered strategy enhancement
- **Strategy Comparison**: Multi-strategy evaluation and ranking
- **Portfolio Optimization**: Advanced portfolio construction algorithms
- **Strategy Persistence**: Strategy storage and version management

## Tools Used
### Primary Tools
- `discover_analysis_files()`: Analysis file discovery and selection
- `load_analysis_summary()`: Analysis data loading and processing
- `generate_investment_strategy()`: Strategy generation from analysis
- `save_strategy()`: Strategy persistence with metadata
- `load_strategy()`: Strategy retrieval by reference
- `list_available_strategies()`: Available strategy enumeration
- `evaluate_strategy_performance()`: Performance metrics calculation

### Advanced Tools
- `backtest_strategy()`: Historical strategy backtesting
- `track_strategy_performance()`: Real-time performance tracking
- `compare_strategies()`: Multi-strategy comparison
- `generate_returns_strategy()`: Returns-based strategy creation
- `optimize_strategy_parameters()`: ML-based parameter optimization
- `calculate_risk_metrics()`: Risk assessment and analysis
- `export_strategy_report()`: Strategy documentation export

## System Prompt Guidelines
The strategy agent should:
- Generate strategies based on comprehensive analysis results
- Consider multiple strategy types (Conservative, Balanced, Aggressive, Momentum, Contrarian)
- Apply appropriate risk-adjusted position sizing
- Provide clear rationale for strategy recommendations
- Include backtesting results when available
- Integrate with decision agent for execution planning
- Maintain strategy version history and performance tracking
- Focus on Bittensor ecosystem-specific opportunities

## Orchestrator Integration
### Workflow Participation
- **complete_investment_pipeline**: Generate investment strategy from analysis
- **strategy_development**: Load analysis and generate strategy
- **automated_rebalancing**: Generate rebalancing strategy

### Input Types
- `analysis_reports`: Analysis results from analysis_agent
- `market_data`: Current market conditions and trends
- `portfolio_context`: Current portfolio status for strategy adjustment
- `strategy_requests`: Specific strategy generation requirements

### Output Types
- `investment_strategies`: Generated investment strategies for decision_agent
- `strategy_reports`: Comprehensive strategy documentation
- `performance_analysis`: Strategy performance metrics and comparisons
- `risk_assessments`: Strategy risk analysis and recommendations

## Input/Output Specifications
### Input Format
```json
{
  "strategy_type": "conservative|balanced|aggressive|momentum|contrarian|custom",
  "analysis_data": {
    "source_files": ["string"],
    "key_insights": ["string"],
    "performance_metrics": "object",
    "recommendations": ["string"]
  },
  "parameters": {
    "investment_amount": "float",
    "risk_tolerance": "string",
    "time_horizon": "string",
    "rebalance_frequency": "string"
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
  "agent_name": "strategy_agent",
  "operation": "string",
  "data": {
    "strategy": {
      "name": "string",
      "type": "string",
      "allocations": "object",
      "rationale": "string",
      "expected_return": "float",
      "risk_score": "float"
    },
    "backtesting_results": "object",
    "performance_projections": "object",
    "risk_analysis": "object"
  },
  "workflow_context": {
    "workflow_id": "string",
    "strategy_results": "object",
    "execution_history": "array"
  },
  "metadata": {
    "generation_time": "float",
    "strategies_compared": "integer",
    "confidence_score": "float"
  }
}
```

## Dependencies
### Required Libraries
- pandas: >=1.3.0, strategy data processing
- numpy: >=1.20.0, mathematical calculations
- scikit-learn: >=0.24.0, ML optimization models
- json: standard library, strategy serialization
- datetime: standard library, timestamp management

### Internal Dependencies
- tools.tools_strategy: Core strategy functions
- tools.tools_analysis: Analysis data integration
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Configuration
### Environment Variables
- STRATEGY_DATA_DIR: Strategy storage directory
- BACKTEST_DATA_DIR: Backtesting data location
- ML_MODELS_DIR: Machine learning model storage
- STRATEGY_LOG_LEVEL: Logging level for strategy operations

### Agent Parameters
- default_risk_tolerance: "moderate"
- max_position_size: 0.2 (20%)
- rebalance_frequency: "weekly"
- performance_window: 30 days

## Usage Examples
### Basic Strategy Generation
```python
# Generate investment strategy from analysis
result = strategy_agent.invoke({
    "strategy_type": "balanced",
    "analysis_data": {
        "source_files": ["subnet_analysis.csv"],
        "key_insights": ["Subnet 82 showing strong performance"],
        "recommendations": ["Increase allocation to high-performing subnets"]
    },
    "parameters": {
        "investment_amount": 25.0,
        "risk_tolerance": "moderate",
        "time_horizon": "medium"
    }
})
```

### Advanced Strategy with Backtesting
```python
# Comprehensive strategy generation with backtesting
result = strategy_agent.invoke({
    "strategy_type": "momentum",
    "analysis_data": analysis_results_from_analysis_agent,
    "parameters": {
        "investment_amount": 50.0,
        "risk_tolerance": "aggressive",
        "include_backtesting": True,
        "optimization_method": "ml_enhanced"
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = strategy_agent.invoke({
    "strategy_type": "adaptive",
    "analysis_data": upstream_analysis_results,
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 4
    }
})
```

## Testing & Validation
### Unit Tests
- Strategy generation accuracy
- Risk calculation validation
- Backtesting algorithm verification
- ML model integration testing

### Integration Tests
- Multi-agent workflow coordination
- Strategy-to-execution pipeline
- Performance tracking accuracy
- Orchestrator integration

## Known Issues & Limitations
### Current Limitations
- Basic ML model integration
- Limited real-time market data integration
- Simple optimization algorithms
- Manual parameter tuning requirements

### Planned Improvements
- Advanced ML strategy generation
- Real-time market data integration
- Enhanced optimization algorithms
- Automated parameter optimization
- Multi-objective strategy optimization

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Strategy performance monitoring
- Weekly: Backtesting validation
- Monthly: ML model updates
- Quarterly: Strategy framework enhancement

### Contact Information
- Primary maintainer: Strategy development team
- Subject matter experts: Quantitative analysis team
- Related documentation: Investment frameworks, backtesting guides
