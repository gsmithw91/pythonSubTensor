# Bittensor Multi-Agent Investment System Documentation

## System Overview

The Bittensor Multi-Agent Investment System is a sophisticated platform that coordinates six specialized agents to provide comprehensive investment analysis, strategy generation, and execution capabilities for Bittensor subnet staking.

## Agent Architecture

### 🎯 **Orchestrator Agent** - Multi-Agent Coordinator
**Purpose**: Intelligent workflow coordination across all specialized agents

**Core Capabilities**:
- Multi-agent workflow orchestration
- State management and persistence
- Error handling and retry logic
- Workflow template execution
- Agent discovery and capability mapping

**Key Tools**:
- `list_available_agents()` - Show all agents and capabilities
- `execute_agent_command()` - Delegate tasks to specific agents
- `create_workflow_state()` - Initialize multi-step workflows
- `execute_workflow_step()` - Execute workflow steps in sequence

**Usage Examples**:
```
"Find the best performing subnets and invest 5 TAO with backtesting"
"Review my portfolio and optimize with ML recommendations"
"Create a momentum strategy with risk assessment"
```

---

### 💼 **Stake Agent** - Advanced Portfolio Management
**Purpose**: Execute staking operations with sophisticated risk management and portfolio optimization

**Enhanced Capabilities**:
- **Batch Operations**: Execute multiple stakes with risk validation
- **Portfolio Monitoring**: Real-time portfolio analytics and risk metrics
- **Automated Rebalancing**: Dynamic rebalancing with configurable thresholds
- **Risk Controls**: Position limits, concentration limits, stop-losses
- **Portfolio Tracking**: Historical snapshots and performance analytics

**Key Tools**:
- `batch_stake_add()` - Execute multiple stake operations safely
- `get_portfolio_status()` - Real-time portfolio analytics
- `auto_rebalance_portfolio()` - Automated portfolio rebalancing
- `validate_batch_risk_limits()` - Pre-execution risk validation
- `get_risk_config()` / `update_risk_config()` - Risk management settings

**Risk Management Features**:
- Maximum position size: 20% per subnet
- Maximum total exposure: 80% of portfolio
- Minimum cash reserve: 20% liquid
- Daily trading limits: 10 operations max
- Concentration and liquidity risk monitoring

**Usage Examples**:
```
"Add 2 TAO to subnet 82 and 1.5 TAO to subnet 94 with risk validation"
"Show my portfolio status with risk metrics"
"Rebalance my portfolio to target allocations with 5% threshold"
```

---

### 🧠 **Strategy Agent** - ML-Powered Strategy Generation
**Purpose**: Generate, backtest, and optimize investment strategies using machine learning

**Advanced Capabilities**:
- **Strategy Generation**: Multiple strategy types (momentum, mean reversion, risk parity)
- **Backtesting Engine**: Historical performance validation with detailed metrics
- **Performance Tracking**: Real-time strategy monitoring and analytics
- **Strategy Comparison**: Multi-strategy ranking and selection
- **ML Integration**: Random Forest models for adaptive strategy generation
- **Risk Management**: Comprehensive risk assessment and optimization

**Key Tools**:
- `backtest_strategy()` - Historical performance validation
- `track_strategy_performance()` - Real-time strategy monitoring
- `compare_strategies()` - Multi-strategy analysis and ranking
- `generate_dynamic_strategy()` - ML-powered strategy creation
- `optimize_strategy_parameters()` - Parameter optimization via grid search

**Strategy Types**:
- **Momentum**: Trend-following strategies with momentum indicators
- **Mean Reversion**: Contrarian strategies exploiting price reversals
- **Risk Parity**: Equal risk contribution across subnets
- **ML Adaptive**: Machine learning-driven dynamic strategies

**Usage Examples**:
```
"Generate a momentum strategy for 5 TAO investment"
"Backtest my balanced strategy with historical data"
"Compare momentum vs mean reversion strategies"
"Track performance of my current strategy"
```

---

### ⚡ **Decision Agent** - Intelligent Execution Optimization
**Purpose**: Convert strategies into optimized executable actions with ML-powered timing and risk assessment

**Advanced Capabilities**:
- **Real-time Validation**: Market condition monitoring and validation
- **Dynamic Position Sizing**: Kelly criterion and volatility-adjusted sizing
- **ML Timing Optimization**: Predictive models for optimal execution timing
- **Advanced Risk Assessment**: Multi-dimensional risk analysis with stress testing
- **Portfolio Optimization**: Modern portfolio theory with Sharpe ratio maximization

**Key Tools**:
- `real_time_portfolio_validation()` - Current market validation
- `dynamic_position_sizing()` - Optimal position calculation
- `ml_execution_timing_optimizer()` - ML-powered timing optimization
- `advanced_risk_assessment()` - Comprehensive risk analysis
- `portfolio_optimization()` - Modern portfolio theory optimization

**ML Features**:
- **Execution Timing**: Predict optimal execution windows up to 24 hours
- **Risk Prediction**: Multi-scenario stress testing and risk forecasting
- **Position Sizing**: Kelly criterion with ML-enhanced parameters
- **Market Analysis**: Volatility and trend pattern recognition

**Usage Examples**:
```
"Convert my momentum strategy to executable actions with ML timing"
"Optimize position sizes for my strategy with moderate risk tolerance"
"Perform advanced risk assessment with stress testing"
"Optimize my portfolio allocation using Sharpe ratio maximization"
```

---

### 📊 **Subnet Data Agent** - Data Collection & Export
**Purpose**: Fetch and export subnet performance data and TAO price information

**Core Capabilities**:
- **Subnet Data Export**: Historical and current subnet performance
- **TAO Price Data**: Price history and current market data
- **Live Snapshots**: Real-time subnet status and metrics
- **Historical Data**: Time series data for analysis
- **OHLC Data**: Open, high, low, close price data

**Key Tools**:
- `export_subnet_data()` - Export subnet performance data
- `get_tao_price_data()` - Fetch TAO price information
- `create_live_snapshot()` - Current subnet status snapshot

**Usage Examples**:
```
"Export data for subnets 82 and 94"
"Get TAO price data for the last 30 days"
"Create a live snapshot of subnet 1 performance"
```

---

### 🔄 **Data Loader Agent** - Data Processing & Combination
**Purpose**: Process, combine, and prepare datasets for analysis

**Core Capabilities**:
- **Data Combination**: Merge multiple CSV datasets
- **CSV Processing**: Clean and format data files
- **Dataset Creation**: Create analysis-ready datasets
- **File Discovery**: Find and catalog available data files
- **Data Validation**: Ensure data quality and consistency

**Key Tools**:
- `combine_datasets()` - Merge multiple data sources
- `process_csv_files()` - Clean and format CSV data
- `discover_data_files()` - Find available datasets

**Usage Examples**:
```
"Combine subnet data for subnets 1, 27, and 83"
"Process and clean the latest subnet export files"
"Discover all available CSV files in data directory"
```

---

### 📈 **Analysis Agent** - Analytics & Insights
**Purpose**: Perform comprehensive data analysis and generate insights

**Core Capabilities**:
- **Statistical Analysis**: Descriptive and inferential statistics
- **Visualization**: Charts, graphs, and visual reports
- **Correlation Analysis**: Relationship analysis between variables
- **Time Series Analysis**: Trend and pattern analysis
- **Outlier Detection**: Identify anomalies and unusual patterns
- **Report Generation**: Comprehensive analysis reports

**Key Tools**:
- `analyze_data()` - Comprehensive statistical analysis
- `create_visualizations()` - Generate charts and graphs
- `correlation_analysis()` - Analyze relationships between variables
- `time_series_analysis()` - Trend and pattern analysis

**Usage Examples**:
```
"Analyze performance correlation between subnets 82 and 94"
"Create visualizations for subnet performance trends"
"Generate a comprehensive analysis report for my portfolio"
```

---

## Workflow Templates

### 🎯 **complete_analysis**
**Steps**: subnet_data_agent → data_loader_agent → analysis_agent
**Purpose**: Full data pipeline from collection to insights
**Example**: "Analyze subnet performance for subnets 1, 27, 83"

### 💰 **investment_strategy**
**Steps**: subnet_data_agent → analysis_agent → strategy_agent
**Purpose**: Data-driven investment strategy creation
**Example**: "Invest 5 TAO based on current market analysis"

### 📊 **portfolio_review**
**Steps**: stake_agent → subnet_data_agent → analysis_agent → stake_agent
**Purpose**: Comprehensive portfolio analysis and optimization
**Example**: "Review my portfolio with risk metrics and recommendations"

### 🔄 **complete_investment_pipeline**
**Steps**: subnet_data_agent → data_loader_agent → analysis_agent → strategy_agent → decision_agent → stake_agent
**Purpose**: End-to-end investment process with ML optimization
**Example**: "Complete investment analysis with backtesting and execution for 10 TAO"

### 📈 **strategy_development**
**Steps**: analysis_agent → strategy_agent → decision_agent
**Purpose**: Strategy creation with backtesting and optimization
**Example**: "Develop investment strategy with backtesting and risk assessment"

### ⚖️ **automated_rebalancing**
**Steps**: stake_agent → subnet_data_agent → analysis_agent → strategy_agent → decision_agent → stake_agent
**Purpose**: Advanced portfolio rebalancing with ML optimization
**Example**: "Automatically rebalance portfolio with risk controls and ML timing"

---

## Machine Learning Features

### Strategy Agent ML
- **Random Forest Models**: Adaptive strategy generation
- **Backtesting Engine**: Historical performance validation
- **Performance Prediction**: ML-based strategy outcome forecasting
- **Parameter Optimization**: Grid search for optimal strategy parameters

### Decision Agent ML
- **Execution Timing**: Predictive models for optimal timing (up to 24h horizon)
- **Position Sizing**: Kelly criterion with ML enhancement
- **Risk Assessment**: Multi-scenario stress testing
- **Portfolio Optimization**: Modern portfolio theory with ML

### Risk Management ML
- **Risk Scoring**: ML-based portfolio risk assessment
- **Stress Testing**: Monte Carlo simulations for various market scenarios
- **Mitigation Strategies**: ML-suggested risk reduction approaches

---

## Getting Started

### Basic Usage
1. **Single Agent Tasks**: Direct delegation to specialized agents
2. **Multi-Agent Workflows**: Use orchestrator for complex tasks
3. **Workflow Templates**: Pre-built workflows for common tasks

### Example Conversations with Orchestrator
```
User: "Show me my portfolio status"
→ Delegates to stake_agent for portfolio analysis

User: "Find the best performing subnets and invest 3 TAO"
→ Uses investment_strategy workflow across multiple agents

User: "Create and backtest a momentum strategy for 5 TAO"
→ Uses strategy_development workflow with ML backtesting
```

### Configuration
- **Risk Settings**: Configurable via stake_agent risk controls
- **ML Models**: Automatic fallback if scikit-learn unavailable
- **Logging**: Comprehensive logging across all agents
- **Workflow State**: Persistent state management for complex workflows

---

## API Integration

All agents support both:
- **Interactive CLI**: Direct conversation interface
- **Programmatic API**: Function calls for integration
- **Workflow Orchestration**: Multi-agent coordination via orchestrator

The system is designed for both human interaction and programmatic integration, making it suitable for both manual investment management and automated trading systems.
