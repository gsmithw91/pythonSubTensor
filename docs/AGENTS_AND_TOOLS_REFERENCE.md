# Bittensor Multi-Agent Trading System - Agents and Tools Reference

## Overview

This document provides a comprehensive reference for all agents and their associated tools in the Bittensor multi-agent trading system. The system is designed for automated cryptocurrency trading strategy development, analysis, and execution on the Bittensor network.

## System Architecture

The system follows a multi-agent architecture where specialized agents handle different aspects of the trading workflow:

1. **Data Collection & Management** → **Analysis** → **Strategy Generation** → **Decision Making** → **Execution**
2. **Orchestrator Agent** coordinates all other agents
3. **Database Agent** provides persistent storage
4. **Data Manager Agent** handles file operations and metadata

---

## Agent Detailed Reference

### 1. Orchestrator Agent
**File**: `agents/orchestrator_agent.py`  
**Purpose**: Central coordinator that manages multi-agent workflows and delegates tasks to specialized agents.

#### Key Features:
- **Multi-agent coordination** with timeout protection
- **Smart tool interception** to optimize performance
- **Workflow state management** across agent interactions
- **Error handling and validation** for tool calls

#### Tools (`tools/tools_orchestrator.py`):
- `list_available_agents` - Discover agents and capabilities
- `get_agent_capabilities` - Detailed interface for a single agent
- `list_workflow_templates` - Built-in workflow blueprints
- `execute_agent_command` - Direct, fast agent invocation
- `create_workflow_state_enhanced` - Initialize tracked workflows
- `execute_workflow_step_enhanced` - Run a step with progress + JSON
- `get_workflow_status_enhanced` - Rich status and metrics
- `get_workflow_progress_stream` - Real-time progress for UI
- `format_output_for_frontend` - Normalize payloads for React UI

#### Recent Optimizations:
- Threading-based timeout protection (60 seconds)
- Intercepts slow folder scans → routes to `tools_data_fast`
- Enhanced JSON validation for tool calls
- Direct agent execution bypassing slow recursive calls

---

### 2. Data Loader Agent
**File**: `agents/data_loader_agent.py`  
**Purpose**: Handles data discovery, loading, and combination operations for trading analysis.

#### Key Features:
- **Fast file discovery** using system commands
- **CSV combination** for multi-subnet data
- **User-friendly file references** with natural language support
- **Data validation** and integrity checking

#### Tools (`tools/tools_dataloader.py`):
- `list_available_data` - Discover all available data files
- `list_data_folder_contents` - Browse data directory structure
- `load_file_data` - Load CSV/JSON files into memory
- `combine_subnet_histories` - Merge historical subnet data
- `combine_tao_subnet_data` - Combine TAO and subnet datasets
- `create_custom_dataset` - Generate custom data combinations
- `convert_file_format` - Convert between data formats
- `combine_csv_files` - Generic CSV combination tool
- `find_subnet_ohlc_files` - **NEW**: Direct subnet OHLC file search

#### File Resolver Tools (`tools/tools_file_resolver.py`):
- `resolve_file_reference` - Convert natural language to file paths
- `list_files_by_type` - Filter files by extension/type
- `suggest_files_for_query` - AI-powered file suggestions

#### Performance Improvements:
- **6.57 seconds** for subnet OHLC search (vs 57+ seconds before)
- System command-based file discovery
- Optimized CSV combination workflows

---

### 3. Data Manager Agent
**File**: `agents/data_manager_agent.py`  
**Purpose**: Centralized data folder management, file operations, and metadata cataloging.

#### Key Features:
- **Unified data access** across all agents
- **File metadata management** and cataloging
- **Data integrity validation** and cleanup suggestions
- **Backup and organization** tools

#### Tools (`tools/tools_data_manager.py`):
- `discover_all_files` - Comprehensive file discovery
- `get_file_metadata` - Extract file information and statistics
- `search_files_by_pattern` - Pattern-based file searching
- `get_directory_structure` - Generate directory trees
- `get_file_content_preview` - Preview file contents
- `organize_files_by_type` - Automatic file organization
- `create_data_catalog` - Generate data inventory
- `get_data_statistics` - Analyze data folder metrics
- `find_related_files` - Discover related datasets
- `validate_file_integrity` - Check file health
- `suggest_file_cleanup` - Recommend cleanup actions
- `backup_important_files` - Create data backups

#### Fast Data Tools (`tools/tools_data_fast.py`):
- `fast_directory_summary` - Instant folder overview using `tree`
- `fast_file_search` - Pattern search using `find`
- `fast_file_count` - Quick file counting using `wc`
- `fast_recent_files` - Recent file discovery using `find`

---

### 4. Analysis Agent
**File**: `agents/analysis_agent.py`  
**Purpose**: Performs statistical analysis, correlation studies, and generates insights from trading data.

#### Key Features:
- **Statistical analysis** with correlation matrices
- **Time series analysis** for trend identification
- **Outlier detection** and data quality assessment
- **Financial performance analysis** with investment metrics

#### Tools (`tools/tools_analysis.py`):
- `load_csv_data` - Load and validate CSV datasets
- `describe_dataset` - Generate statistical summaries
- `correlation_analysis` - Calculate correlation matrices
- `time_series_analysis` - Trend and seasonality analysis
- `comparative_analysis` - Compare multiple datasets
- `outlier_detection` - Identify anomalous data points
- `export_analysis_results` - Save analysis outputs
- `advanced_statistical_analysis` - Complex statistical tests
- `financial_performance_analysis` - Investment metrics calculation
- `data_preprocessing` - Clean and prepare data
- `multi_dataset_comparison` - Cross-dataset analysis
- `generate_investment_recommendations` - AI-powered recommendations
- `performance_ranking` - Rank assets by performance
- `discover_available_files` - Find analysis-ready files
- `smart_file_selector` - Intelligent file selection
- `create_comprehensive_charts` - Generate visualization charts

---

### 5. Strategy Agent
**File**: `agents/strategy_agent.py`  
**Purpose**: Generates actionable investment strategies based on analysis results.

#### Key Features:
- **Strategy generation** from analysis outputs
- **Strategy persistence** and versioning
- **Performance evaluation** and comparison
- **Parameter optimization** and backtesting

#### Tools (`tools/tools_strategy.py`):
- `load_analysis_summary` - Import analysis results
- `generate_investment_strategy` - Create trading strategies
- `save_strategy` - Persist strategy configurations
- `load_strategy` - Retrieve saved strategies
- `list_available_strategies` - Browse strategy library
- `evaluate_strategy_performance` - Assess strategy effectiveness
- `discover_analysis_files` - Find analysis inputs
- `get_latest_analysis_summary` - Get most recent analysis
- `update_strategy_params` - Modify strategy parameters
- `save_strategy_as` - Create strategy variants

#### Enhanced Strategy Tools (`tools/tools_strategy_enhanced.py`):
- `backtest_strategy` - Historical performance testing
- `track_strategy_performance` - Real-time monitoring
- `compare_strategies` - Side-by-side strategy comparison

---

### 6. Decision Agent
**File**: `agents/decision_agent.py`  
**Purpose**: Bridges strategy outputs with execution by converting strategies into actionable decisions.

#### Key Features:
- **Strategy-to-action conversion** for execution
- **Portfolio rebalancing** calculations
- **Execution feasibility** validation
- **Real-time portfolio** status monitoring

#### Tools (`tools/tools_decision.py`):
- `load_strategy_for_execution` - Import executable strategies
- `convert_strategy_to_staking_actions` - Generate staking commands
- `get_current_portfolio_status` - Current position analysis
- `calculate_rebalancing_needs` - Rebalancing calculations
- `save_execution_plan` - Persist execution plans
- `list_available_strategies` - Browse executable strategies
- `validate_execution_feasibility` - Check execution viability

#### Enhanced Decision Tools (`tools/tools_decision_enhanced.py`):
- `real_time_portfolio_validation` - Live portfolio checks
- `dynamic_position_sizing` - Adaptive position management
- `ml_execution_timing_optimizer` - ML-powered timing
- `advanced_risk_assessment` - Comprehensive risk analysis
- `portfolio_optimization` - Mathematical optimization

---

### 7. Stake Agent
**File**: `agents/stake_agent.py`  
**Purpose**: Executes actual staking operations on the Bittensor network using btcli commands.

#### Key Features:
- **Direct btcli integration** for network operations
- **Wallet management** and balance checking
- **Stake operations** (add, remove, move, transfer)
- **Subnet information** retrieval and monitoring

#### BTCLI Tools (`tools/tools_btcli.py`):
- `btcli_wallet_balance` - Check wallet TAO balance
- `btcli_subnet_list` - List all available subnets
- `btcli_subnet_show` - Detailed subnet information
- `btcli_stake_list` - Current staking positions
- `btcli_stake_add` - Add stake to subnet
- `btcli_stake_remove` - Remove stake from subnet
- `btcli_stake_move` - Move stake between subnets
- `btcli_stake_transfer` - Transfer stake to another wallet

#### Stake Decision Tools (`tools/tools_stake_decisions.py`):
- `list_pending_stake_decisions` - View pending actions
- `load_stake_decision` - Load decision details
- `get_immediate_stake_actions` - Get urgent actions
- `execute_stake_decision` - Execute staking decision
- `validate_stake_decision` - Validate before execution
- `save_stake_decision` - Persist decisions
- `get_stake_decision_history` - View execution history

#### Enhanced Stake Tools (`tools/tools_stake_enhanced.py`):
- Advanced staking strategies and risk management tools

---

### 8. Subnet Data Agent
**File**: `agents/subnet_data_agent.py`  
**Purpose**: Fetches live and historical data from Bittensor subnets and TAO markets.

#### Key Features:
- **Live data fetching** from Bittensor APIs
- **Historical data** retrieval and storage
- **OHLC data generation** for technical analysis
- **Multi-subnet data** collection and aggregation

#### TAO Tools (`tools/tools_tao.py`):
- `fetch_tao_live` - Current TAO market data
- `fetch_tao_history` - Historical TAO price data
- `fetch_tao_ohlc` - TAO OHLC candlestick data
- `fetch_tao_ohlc_last_hours` - Recent TAO OHLC data
- `save_tao_history_csv` - Export TAO history to CSV
- `save_tao_ohlc_csv` - Export TAO OHLC to CSV

#### Subnet Tools (`tools/tools_subnet.py`):
- `fetch_subnets_live` - Current subnet metrics
- `fetch_subnet_pool_history` - Historical subnet data
- `fetch_subnet_ohlc` - Subnet OHLC data generation
- `fetch_subnet_ohlc_last_hours` - Recent subnet OHLC
- `save_subnet_pool_history_csv` - Export subnet history
- `save_subnet_ohlc_csv` - Export subnet OHLC
- `save_subnet_ohlc_last_hours_csv` - Export recent OHLC
- `save_multi_subnet_pool_history_csv` - Multi-subnet export
- `save_multi_subnet_ohlc_last_hours_csv` - Multi-subnet OHLC

---

### 9. Database Agent
**File**: `agents/database_agent.py`  
**Purpose**: Provides persistent storage, data warehousing, and database operations.

#### Key Features:
- **Database creation** and schema management
- **CSV-to-database** import/export operations
- **Query execution** and data retrieval
- **Database optimization** and maintenance

#### Database Tools (`tools/tools_database.py`):
- `create_database_table` - Create new database tables
- `insert_csv_to_database` - Import CSV data to database
- `export_table_to_csv` - Export database tables to CSV
- `query_database` - Execute SQL queries
- `describe_database_schema` - View database structure
- `list_database_tables` - List all tables
- `create_database_index` - Create performance indexes
- `backup_database` - Create database backups
- `analyze_table_data` - Table statistics and analysis
- `merge_csv_files_to_database` - Bulk CSV import
- `get_table_statistics` - Table metrics and info
- `execute_custom_query` - Run custom SQL
- `optimize_database` - Performance optimization
- `create_view` - Create database views
- `drop_table_or_view` - Remove database objects

---

## System Integration and Workflows

### Typical Trading Workflow:
1. **Subnet Data Agent** fetches current market data
2. **Data Loader Agent** combines with historical data
3. **Analysis Agent** performs statistical analysis
4. **Strategy Agent** generates trading strategies
5. **Decision Agent** converts to executable actions
6. **Stake Agent** executes on Bittensor network
7. **Database Agent** persists all results
8. **Orchestrator Agent** coordinates the entire process

### Performance Optimizations:
- **Fast data tools** using system commands (tree, find, du, wc)
- **Direct tool interception** to avoid slow recursive calls
- **Threading-based timeouts** to prevent hanging
- **Smart caching** and file discovery optimization
- **Efficient CSV combination** workflows

### Error Handling and Reliability:
- **Comprehensive logging** across all agents
- **Timeout protection** for long-running operations
- **JSON validation** for tool calls
- **Graceful error recovery** and fallback mechanisms
- **Workflow state persistence** for resumption

---

## Configuration and Dependencies

### Core Technologies:
- **LangGraph**: Agent orchestration and state management
- **LangChain**: Tool integration and LLM interactions
- **Ollama**: Local LLM for agent decision making
- **SQLite**: Local database storage
- **Pandas**: Data manipulation and analysis
- **Flask**: Web API and user interface

### Environment Requirements:
- Python 3.9+
- Bittensor CLI (btcli) installed and configured
- Ollama running locally
- Required Python packages (see pyproject.toml)

### Configuration Files:
- `config/config.py` - Central configuration management
- `config/tools_config.py` - Tool-specific settings
- `.env` - Environment variables and API keys

---

## Recent Enhancements (September 2025)

### Performance Improvements:
- **89% faster** subnet OHLC file discovery (6.57s vs 57s)
- **Fast data folder tools** using native system commands
- **Threading-based timeout protection** for orchestrator requests
- **Direct agent execution** bypassing slow recursive workflows

### New Tools Added:
- `find_subnet_ohlc_files` - Direct subnet OHLC file search
- `combine_csv_files` - Generic CSV combination utility
- Fast data tools (`tools_data_fast.py`) for instant folder operations

### Reliability Enhancements:
- **Enhanced error handling** for malformed JSON tool calls
- **WebSocket error mitigation** for Flask development server
- **Comprehensive logging** with detailed error tracking
- **User-friendly error messages** for timeout and parsing errors

---

## Usage Examples

### Finding Subnet OHLC Files:
```python
from tools.tools_orchestrator import execute_agent_command

result = execute_agent_command.invoke({
    'agent_name': 'data_loader_agent',
    'command': 'find_subnet_ohlc_files',
    'parameters': {
        'subnet_ids': [62, 93, 83, 36, 18],
        'base_dir': 'data'
    }
})
```

### Generating Trading Strategy:
```python
result = execute_agent_command.invoke({
    'agent_name': 'strategy_agent',
    'command': 'generate_investment_strategy',
    'parameters': {
        'analysis_file': 'latest_analysis.json',
        'risk_tolerance': 'moderate'
    }
})
```

### Executing Stake Operations:
```python
result = execute_agent_command.invoke({
    'agent_name': 'stake_agent',
    'command': 'btcli_stake_add',
    'parameters': {
        'subnet_id': 36,
        'amount': 100.0,
        'wallet_name': 'default'
    }
})
```

---

## Monitoring and Logging

### Log Files:
- `logs/orchestrator.log` - Orchestrator operations
- `logs/data_loader.log` - Data loading operations
- `logs/analysis.log` - Analysis results
- `logs/strategy.log` - Strategy generation
- `logs/stake.log` - Staking operations
- `logs/backend.log` - API server operations

### Performance Metrics:
- Tool execution times
- Agent response times
- File operation performance
- Database query performance
- Network request latencies

---

This reference document provides a comprehensive overview of the Bittensor multi-agent trading system's architecture, capabilities, and recent optimizations. For specific implementation details, refer to the individual agent and tool files in the codebase.
