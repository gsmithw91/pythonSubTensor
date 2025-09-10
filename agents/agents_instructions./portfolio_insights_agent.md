# Portfolio Insights Agent

## Agent Metadata
- **Name**: Portfolio Insights Agent
- **Type**: Analysis Agent
- **Purpose**: Portfolio Status and Performance Analysis
- **Model**: Ollama (configurable)
- **Dependencies**: tools_stake_enhanced, tools_analysis, tools_returns_quick

## Purpose & Scope

The Portfolio Insights Agent composes portfolio status, performance analysis, and quick returns data for comprehensive portfolio management. It provides orchestration-friendly entry points and is designed primarily for use via the orchestrator for coordinated portfolio analysis workflows.

This agent focuses on real-time portfolio monitoring, performance evaluation, and quick insights generation.

## Core Capabilities

- **Portfolio Status**: Real-time portfolio composition and allocation analysis
- **Performance Analysis**: Historical performance evaluation and metrics
- **Quick Returns**: Rapid returns analysis and summary generation
- **Risk Assessment**: Portfolio risk metrics and concentration analysis
- **Orchestrator Integration**: Tool-centric design for workflow coordination

## Tools Used

### Primary Tools
- `get_portfolio_status`: Real-time portfolio analytics with risk metrics
- `analyze_portfolio_performance`: Historical performance analysis
- `quick_returns_summary`: Rapid returns analysis and insights

## System Prompt Guidelines

- Provide tool-centric portfolio analysis services
- Route requests through orchestrator for optimal coordination
- Focus on actionable portfolio insights and recommendations
- Generate quick, comprehensive portfolio summaries
- Support real-time monitoring and analysis workflows
- Maintain consistency with other portfolio management agents

## Orchestrator Integration

### Workflow Participation
- **Portfolio Review**: Comprehensive portfolio analysis workflows
- **Performance Monitoring**: Real-time portfolio tracking and alerts
- **Investment Strategy**: Portfolio analysis for strategy development

### Input Types
- Portfolio status requests
- Performance analysis queries
- Quick returns analysis requests
- Risk assessment requirements

### Output Types
- Portfolio status reports with allocation details
- Performance analysis with historical metrics
- Quick returns summaries and insights
- Risk metrics and recommendations

## Usage Examples

### Portfolio Status Check
```
Orchestrator: Calls get_portfolio_status tool
Agent: Returns real-time portfolio composition, allocations, and risk metrics
```

### Performance Analysis
```
Orchestrator: Calls analyze_portfolio_performance tool
Agent: Provides historical performance analysis with key metrics
```

### Quick Returns Summary
```
Orchestrator: Calls quick_returns_summary tool
Agent: Generates rapid returns analysis and market insights
```

## Configuration Options

- Portfolio analysis time periods
- Risk metric calculations
- Performance benchmark comparisons
- Returns analysis parameters
- Recursion limits for orchestrator workflows

## Integration Notes

- Designed for orchestrator-driven workflows
- Tool-centric architecture for optimal coordination
- Compatible with stake_agent and analysis_agent
- Provides fallback functionality when LangGraph unavailable
- Supports both direct tool calls and workflow integration
