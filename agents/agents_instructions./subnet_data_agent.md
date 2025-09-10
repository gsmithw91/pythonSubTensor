# Subnet Data Agent Documentation

## Agent Metadata
- **Name**: Subnet Data Agent
- **Module**: subnet_data_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
TAO and subnet data collection agent providing comprehensive data fetching, CSV export, and live snapshot capabilities. Integrates with TAO stats API for real-time market data, historical analysis, and automated data collection workflows with rate limiting and performance optimization.

## Core Capabilities
- **Live Data Collection**: Real-time subnet and TAO market data fetching
- **Historical Data**: Historical subnet performance and TAO price data
- **CSV Export**: Automated CSV generation with timestamped filenames
- **Batch Operations**: Concurrent processing of multiple subnets
- **API Integration**: TAO stats API integration with rate limiting
- **Performance Monitoring**: API response time and throughput tracking
- **Data Validation**: Quality checks and data integrity validation
- **Automated Scheduling**: Scheduled data collection workflows

## Tools Used
### Primary Tools
- `save_subnet_pool_history_csv()`: Subnet historical data export
- `save_subnets_live_snapshot()`: Current subnet data snapshot
- `save_subnet_ohlc_csv()`: Subnet OHLC candlestick data
- `save_tao_history_csv()`: TAO price history export
- `save_tao_ohlc_csv()`: TAO OHLC data export
- `get_subnet_data()`: Individual subnet data retrieval
- `get_tao_price_data()`: TAO market data fetching
- `validate_api_response()`: API response validation

### Advanced Tools
- `batch_subnet_operations()`: Concurrent multi-subnet processing
- `monitor_api_performance()`: API performance tracking
- `schedule_data_collection()`: Automated collection scheduling
- `export_combined_datasets()`: Multi-source data combination
- `analyze_data_quality()`: Data quality assessment
- `optimize_api_calls()`: API call optimization and caching

## System Prompt Guidelines
The subnet data agent should:
- Prioritize data accuracy and completeness in all operations
- Handle API rate limits gracefully with intelligent retry mechanisms
- Generate timestamped filenames for all CSV exports
- Validate data quality before export operations
- Provide clear status updates on data collection progress
- Integrate with analysis and strategy agents for data pipeline workflows
- Maintain comprehensive logs of all API interactions
- Focus on Bittensor ecosystem data requirements

## Orchestrator Integration
### Workflow Participation
- **complete_analysis**: Provide data for analysis agent
- **investment_strategy**: Supply market data for strategy generation
- **portfolio_review**: Collect current market data for portfolio analysis
- **complete_investment_pipeline**: Primary data collection for investment workflows
- **automated_rebalancing**: Market data for rebalancing decisions

### Input Types
- `data_collection_requests`: Specific data collection requirements
- `subnet_lists`: Target subnets for data collection
- `time_ranges`: Historical data collection periods
- `export_specifications`: CSV export format and location requirements

### Output Types
- `csv_files`: Generated CSV files for analysis_agent
- `market_data`: Real-time market data for strategy_agent
- `data_summaries`: Collection status and metadata
- `api_metrics`: Performance and usage statistics

## Input/Output Specifications
### Input Format
```json
{
  "collection_type": "live_snapshot|historical|ohlc|combined",
  "parameters": {
    "subnet_ids": ["integer"],
    "time_period": "string",
    "data_format": "csv|json",
    "include_metadata": "boolean"
  },
  "export_options": {
    "output_directory": "string",
    "filename_prefix": "string",
    "timestamp_format": "string"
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
  "agent_name": "subnet_data_agent",
  "operation": "string",
  "data": {
    "exported_files": "array",
    "records_collected": "integer",
    "api_calls_made": "integer",
    "data_quality_score": "float"
  },
  "workflow_context": {
    "workflow_id": "string",
    "collected_data": "array",
    "execution_history": "array"
  },
  "metadata": {
    "collection_time": "float",
    "api_response_time": "float",
    "data_freshness": "string"
  }
}
```

## Dependencies
### Required Libraries
- requests: >=2.25.0, HTTP API integration
- pandas: >=1.3.0, data processing and CSV operations
- json: standard library, API response processing
- datetime: standard library, timestamp management
- pathlib: standard library, file operations

### Internal Dependencies
- tools.tools_subnet: Subnet data collection functions
- tools.tools_tao: TAO market data functions
- tools.api_rate_manager: API rate limiting integration
- logs.logger: Comprehensive logging system

## Configuration
### Environment Variables
- TAO_STATS_API_URL: TAO stats API base URL
- DATA_OUTPUT_DIR: Data export directory
- API_RATE_LIMIT: API requests per minute limit
- DATA_COLLECTION_LOG_LEVEL: Logging level for data operations

### Agent Parameters
- default_time_period: "24h"
- max_concurrent_requests: 5
- api_timeout: 30 seconds
- retry_attempts: 3

## Usage Examples
### Basic Data Collection
```python
# Collect live subnet snapshot
result = subnet_data_agent.invoke({
    "collection_type": "live_snapshot",
    "parameters": {
        "subnet_ids": [82, 94, 18],
        "include_metadata": True
    }
})
```

### Historical Data Export
```python
# Export historical subnet data
result = subnet_data_agent.invoke({
    "collection_type": "historical",
    "parameters": {
        "subnet_ids": [82],
        "time_period": "7d"
    },
    "export_options": {
        "output_directory": "data/historical/",
        "filename_prefix": "subnet_82_history"
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = subnet_data_agent.invoke({
    "collection_type": "combined",
    "parameters": {
        "subnet_ids": [82, 94, 18, 36],
        "data_format": "csv"
    },
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 1
    }
})
```

## Testing & Validation
### Unit Tests
- API integration accuracy
- CSV export format validation
- Data quality assessment
- Rate limiting compliance

### Integration Tests
- Multi-agent workflow coordination
- Large-scale data collection
- API performance under load
- Error handling and recovery

## Known Issues & Limitations
### Current Limitations
- Dependency on external TAO stats API
- Rate limiting constraints on data collection speed
- Limited offline data processing capabilities
- Basic data validation mechanisms

### Planned Improvements
- Enhanced data caching and offline capabilities
- Advanced data quality assessment algorithms
- Real-time data streaming integration
- Improved error recovery and resilience mechanisms

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: API performance monitoring
- Weekly: Data quality assessment
- Monthly: Rate limiting optimization
- Quarterly: API integration enhancement

### Contact Information
- Primary maintainer: Data collection team
- Subject matter experts: API integration team
- Related documentation: TAO stats API guides, data collection procedures
