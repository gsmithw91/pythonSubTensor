# Tools Subnet Documentation

## Tool Metadata
- **Name**: Subnet Tools
- **Module**: tools_subnet.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Comprehensive subnet data collection and management toolkit providing live subnet data fetching, historical data retrieval, OHLC candlestick data, TAO price information, and CSV export capabilities. Integrates with TAO stats API for real-time market data and supports multi-subnet operations with rate limiting and concurrent processing.

## Core Functions
- **fetch_subnets_live**: Get live data for all subnets including prices, reserves, and block info
- **fetch_subnet_pool_history**: Retrieve historical pool data for specific subnets
- **fetch_subnet_pool_history_paged**: Paginated historical data with date range filtering
- **fetch_tao_price_history**: Get TAO price history with configurable time ranges
- **fetch_subnet_ohlc**: Retrieve OHLC candlestick data for subnet analysis
- **fetch_tao_ohlc**: Get TAO OHLC data with multiple timeframe support
- **get_stake_unstake_quotes**: Calculate real-time staking and unstaking costs
- **save_subnets_live_snapshot**: Export current subnet data to CSV
- **save_subnet_pool_history_csv**: Export historical subnet data
- **save_subnet_ohlc_csv**: Export OHLC data for technical analysis
- **save_tao_history_csv**: Export TAO price history
- **save_tao_ohlc_csv**: Export TAO OHLC data
- **get_api_configuration**: Retrieve current API settings and rate limits
- **get_api_performance_metrics**: Monitor API response times and success rates

## LangChain Tools
- `fetch_subnets_live()`: Live subnet data with normalization
- `fetch_subnet_pool_history()`: Historical subnet pool data
- `fetch_subnet_pool_history_paged()`: Paginated historical data retrieval
- `fetch_tao_price_history()`: TAO price history with date filtering
- `fetch_subnet_ohlc()`: Subnet OHLC candlestick data
- `fetch_tao_ohlc()`: TAO OHLC data with timeframe options
- `get_stake_unstake_quotes()`: Real-time staking cost calculations
- `save_subnets_live_snapshot()`: CSV export of live subnet data
- `save_subnet_pool_history_csv()`: Historical data CSV export
- `save_subnet_ohlc_csv()`: OHLC data CSV export
- `save_tao_history_csv()`: TAO price history CSV export
- `save_tao_ohlc_csv()`: TAO OHLC CSV export
- `get_api_configuration()`: API settings and configuration
- `get_api_performance_metrics()`: API performance monitoring

## Function Documentation Guidelines
- Clear parameter descriptions with subnet ID formats and date ranges
- Return value specifications with data structure schemas
- Usage examples for common data collection scenarios
- Error handling for API failures and network issues
- Rate limiting considerations and retry logic
- CSV export format specifications
- Performance optimization for large data requests

## Agent Integration
### Used By Agents
- subnet_data_agent: Primary consumer for all subnet data functions
- analysis_agent: Uses exported CSV data for statistical analysis
- strategy_agent: Consumes subnet performance data for investment strategies
- orchestrator_agent: Coordinates multi-subnet data collection workflows

### Tool Dependencies
- subnetTools: Core API interaction and data normalization
- api_rate_manager: Rate limiting and retry logic
- concurrent.futures: Multi-threaded data fetching
- pandas: Data processing and CSV operations
- pathlib: File system operations for data export

## Configuration
### Environment Variables
- TAO_STATS_API_BASE_URL: Base URL for TAO stats API
- API_RATE_LIMIT: Requests per second limit
- DATA_EXPORT_DIR: Default directory for CSV exports
- API_TIMEOUT: Request timeout in seconds

### Parameters
- default_page_size: 100 for paginated requests
- max_concurrent_requests: 5 for parallel processing
- retry_max_attempts: 3 for failed API calls
- default_timeframe: "1d" for OHLC data
- csv_export_format: UTF-8 encoding with headers

## Usage Examples
### Basic Usage
```python
# Fetch live subnet data
live_data = fetch_subnets_live()
subnet_history = fetch_subnet_pool_history(subnet_id=82, days=30)
tao_price = fetch_tao_price_history(days=7)
```

### Advanced Usage
```python
# Multi-subnet OHLC analysis
ohlc_data = fetch_subnet_ohlc(
    subnet_id=82, 
    timeframe="1h", 
    limit=168  # 1 week of hourly data
)
# Export with custom filename
save_subnet_ohlc_csv(
    subnet_id=82,
    timeframe="1h",
    filename="subnet_82_hourly_analysis.csv"
)
```

### Agent Integration Example
```python
# How subnet_data_agent uses these tools
from tools.tools_subnet import fetch_subnets_live
result = fetch_subnets_live.invoke({})
live_subnets = result["data"]
```

## Testing & Validation
### Unit Tests
- tests/test_subnet_tools.py: Core function testing
- Mock API responses for consistent testing
- Data validation and normalization testing
- CSV export format validation

### Integration Tests
- End-to-end API integration testing
- Multi-agent workflow validation
- Performance testing with concurrent requests
- Error handling and retry logic testing

## Performance Considerations
- Memory usage: Efficient data processing for large datasets
- Processing time: Concurrent API requests for multiple subnets
- Scalability: Paginated requests for historical data
- Rate limiting: Intelligent throttling to prevent API overload
- Caching: Response caching for frequently requested data

## Error Handling
### Common Errors
- APIError: TAO stats API failures or timeouts
- NetworkError: Connection issues and network failures
- DataValidationError: Invalid subnet IDs or malformed responses
- RateLimitError: API rate limit exceeded

### Logging
- subnet_logger: Comprehensive API operation logging
- Tool call logging with parameters and results
- API performance metrics logging
- Error logging with retry attempts

## Dependencies
### Required Libraries
- requests: >=2.25.0, HTTP API interactions
- pandas: >=1.3.0, data processing and CSV operations
- concurrent.futures: standard library, parallel processing
- datetime: standard library, date/time handling
- pathlib: standard library, file operations

### Internal Dependencies
- subnetTools: Core subnet API functionality
- tools.api_rate_manager: Rate limiting and retry logic
- logs.logger: Comprehensive logging system
- utils: API metrics and configuration utilities

## Enhancement Opportunities
### Current Limitations
- API rate limiting constraints
- Limited historical data depth
- Basic error recovery mechanisms
- Single API endpoint dependency

### Planned Improvements
- WebSocket integration for real-time data
- Enhanced caching mechanisms
- Advanced retry strategies
- Multiple data source integration
- Improved error recovery and fallback options

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation creation and API integration cataloging

### Maintenance Schedule
- Weekly API endpoint monitoring
- Monthly performance optimization review
- Quarterly dependency updates
- Continuous integration testing

### Contact Information
- Primary maintainer: Subnet data team
- Subject matter experts: API integration team
- Related documentation: TAO stats API docs, agent integration guides
