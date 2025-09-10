# Risk Agent Documentation

## Agent Metadata
- **Name**: Risk Agent
- **Module**: risk_agent.py
- **Type**: Specialized
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Portfolio risk assessment and management agent providing comprehensive risk metrics, stop-loss calculations, and dynamic position sizing. Serves as a thin orchestration layer over risk tools providing portfolio risk analysis, risk-adjusted recommendations, and automated risk management capabilities.

## Core Capabilities
- **Risk Metrics**: Comprehensive portfolio risk assessment and scoring
- **Stop-Loss Management**: Automated stop-loss level calculations and monitoring
- **Position Sizing**: Dynamic position sizing based on risk parameters
- **Risk Monitoring**: Real-time risk monitoring and alerting
- **Volatility Analysis**: Market volatility assessment and impact analysis
- **Correlation Risk**: Portfolio correlation analysis and diversification metrics
- **Drawdown Analysis**: Maximum drawdown calculations and projections
- **Risk Reporting**: Comprehensive risk reporting and visualization

## Tools Used
### Primary Tools
- `calculate_portfolio_risk_metrics()`: Comprehensive risk assessment
- `determine_stop_loss_levels()`: Stop-loss calculation and management
- `calculate_position_sizes()`: Risk-adjusted position sizing
- `assess_volatility_risk()`: Volatility analysis and assessment
- `analyze_correlation_risk()`: Portfolio correlation analysis
- `monitor_drawdown_risk()`: Drawdown monitoring and analysis
- `generate_risk_report()`: Risk reporting and documentation
- `validate_risk_parameters()`: Risk parameter validation

### Advanced Tools
- `optimize_risk_allocation()`: Risk-based allocation optimization
- `simulate_risk_scenarios()`: Monte Carlo risk simulation
- `track_risk_performance()`: Risk management performance tracking
- `integrate_market_risk()`: Market risk integration and analysis
- `calculate_var_metrics()`: Value at Risk calculations
- `assess_liquidity_risk()`: Liquidity risk assessment

## System Prompt Guidelines
The risk agent should:
- Prioritize comprehensive risk assessment in all portfolio operations
- Provide clear risk metrics with actionable recommendations
- Calculate appropriate stop-loss levels based on volatility and risk tolerance
- Optimize position sizing to maintain portfolio risk within acceptable limits
- Monitor portfolio risk continuously and provide timely alerts
- Integrate with other agents to provide risk-aware decision making
- Maintain detailed risk analysis logs for audit and review
- Focus on downside protection and capital preservation

## Orchestrator Integration
### Workflow Participation
- **risk_assessment_workflow**: Primary risk analysis and assessment
- **portfolio_optimization**: Risk-based portfolio optimization
- **automated_rebalancing**: Risk validation for rebalancing decisions
- **investment_strategy**: Risk assessment for strategy validation

### Input Types
- `portfolio_data`: Current portfolio positions and allocations
- `market_data`: Market conditions and volatility metrics
- `risk_parameters`: Risk tolerance and constraint specifications
- `historical_data`: Historical performance data for risk modeling

### Output Types
- `risk_assessments`: Comprehensive risk analysis and metrics
- `stop_loss_recommendations`: Stop-loss levels and management plans
- `position_sizing_advice`: Risk-adjusted position sizing recommendations
- `risk_reports`: Detailed risk analysis and reporting

## Input/Output Specifications
### Input Format
```json
{
  "risk_analysis_type": "portfolio_risk|stop_loss|position_sizing|scenario_analysis",
  "portfolio_data": {
    "positions": "array",
    "allocations": "object",
    "performance_history": "array"
  },
  "parameters": {
    "risk_tolerance": "conservative|moderate|aggressive",
    "time_horizon": "string",
    "confidence_level": "float"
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
  "agent_name": "risk_agent",
  "operation": "string",
  "data": {
    "risk_metrics": {
      "portfolio_risk_score": "float",
      "var_95": "float",
      "max_drawdown": "float",
      "sharpe_ratio": "float"
    },
    "recommendations": "array",
    "stop_loss_levels": "object",
    "position_sizing": "object"
  },
  "workflow_context": {
    "workflow_id": "string",
    "risk_analysis": "object",
    "execution_history": "array"
  },
  "metadata": {
    "analysis_time": "float",
    "confidence_score": "float",
    "risk_level": "string"
  }
}
```

## Dependencies
### Required Libraries
- pandas: >=1.3.0, portfolio data analysis
- numpy: >=1.20.0, mathematical calculations and statistics
- scipy: >=1.7.0, statistical analysis and optimization
- json: standard library, data serialization
- datetime: standard library, timestamp management

### Internal Dependencies
- tools.tools_risk: Core risk assessment functions
- tools.tools_analysis: Statistical analysis integration
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Configuration
### Environment Variables
- RISK_CONFIG_PATH: Risk assessment configuration file
- RISK_DATA_DIR: Risk analysis data storage
- VAR_CONFIDENCE_LEVEL: Default VaR confidence level
- RISK_LOG_LEVEL: Logging level for risk operations

### Agent Parameters
- default_confidence_level: 0.95
- max_portfolio_risk: 0.15 (15%)
- stop_loss_buffer: 0.02 (2%)
- position_size_limit: 0.20 (20%)

## Usage Examples
### Basic Risk Assessment
```python
# Comprehensive portfolio risk analysis
result = risk_agent.invoke({
    "risk_analysis_type": "portfolio_risk",
    "portfolio_data": {
        "positions": current_positions,
        "allocations": current_allocations
    },
    "parameters": {
        "risk_tolerance": "moderate",
        "confidence_level": 0.95
    }
})
```

### Stop-Loss Calculation
```python
# Calculate stop-loss levels
result = risk_agent.invoke({
    "risk_analysis_type": "stop_loss",
    "portfolio_data": {
        "positions": portfolio_positions,
        "performance_history": historical_data
    },
    "parameters": {
        "risk_tolerance": "conservative"
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = risk_agent.invoke({
    "risk_analysis_type": "scenario_analysis",
    "portfolio_data": portfolio_from_stake_agent,
    "workflow_context": {
        "workflow_id": "risk_assessment_001",
        "step_number": 2
    }
})
```

## Testing & Validation
### Unit Tests
- Risk metric calculation accuracy
- Stop-loss level validation
- Position sizing algorithm testing
- Statistical model verification

### Integration Tests
- Multi-agent workflow coordination
- Risk-based decision validation
- Performance tracking accuracy
- Alert system integration

## Known Issues & Limitations
### Current Limitations
- Basic risk modeling algorithms
- Limited market risk integration
- Simple correlation analysis
- Manual risk parameter optimization

### Planned Improvements
- Advanced risk modeling with machine learning
- Real-time market risk integration
- Enhanced correlation and factor analysis
- Automated risk parameter optimization
- Advanced scenario analysis and stress testing

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Risk monitoring and alert validation
- Weekly: Risk model performance review
- Monthly: Risk parameter optimization
- Quarterly: Risk framework enhancement

### Contact Information
- Primary maintainer: Risk management team
- Subject matter experts: Quantitative risk team
- Related documentation: Risk management frameworks, VaR methodologies
