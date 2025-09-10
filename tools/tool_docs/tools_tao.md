# Tools TAO Documentation

## Tool Metadata
- **Name**: TAO Tools
- **Module**: tools_tao.py
- **Type**: Core
- **Status**: Production
- **Priority**: Medium
- **LangChain Integration**: Yes

## Purpose & Scope
TAO-specific data collection and processing toolkit providing TAO price history, OHLC data, market metrics, and price analysis functionality. Complements subnet tools by focusing specifically on TAO token data and market analysis.

## Core Functions
- **fetch_tao_price_history**: Retrieve historical TAO price data with date filtering
- **fetch_tao_ohlc**: Get TAO OHLC candlestick data with multiple timeframes
- **get_tao_market_metrics**: Current TAO market statistics and metrics
- **calculate_tao_returns**: Calculate price returns and volatility metrics
- **export_tao_data**: Export TAO data in various formats

## LangChain Tools
- `fetch_tao_price_history()`: Historical TAO price data retrieval
- `fetch_tao_ohlc()`: TAO OHLC candlestick data
- `get_tao_market_metrics()`: Current market statistics
- `calculate_tao_returns()`: Price return calculations
- `export_tao_data()`: Data export functionality

## Function Documentation Guidelines
- Clear parameter descriptions with date ranges and timeframe options
- Return value specifications with price data structures
- Usage examples for market analysis scenarios
- Error handling for API failures and data validation
- Performance considerations for large historical datasets
- Integration patterns with analysis tools

## Agent Integration
### Used By Agents
- subnet_data_agent: Uses TAO data for market context
- analysis_agent: Incorporates TAO metrics in financial analysis
- strategy_agent: Uses TAO price data for investment strategies

### Tool Dependencies
- taoTools: Core TAO API functionality
- pandas: Data processing and analysis
- datetime: Date/time handling
- pathlib: File operations

## Configuration
### Environment Variables
- TAO_API_ENDPOINT: TAO data API endpoint
- TAO_DATA_DIR: Directory for TAO data exports

### Parameters
- default_timeframe: "1d" for OHLC data
- price_precision: 4 decimal places
- export_format: "csv" default format

## Usage Examples
### Basic Usage
```python
# Get TAO price history
price_data = fetch_tao_price_history(days=30)
ohlc_data = fetch_tao_ohlc(timeframe="1h", limit=168)
```

### Advanced Usage
```python
# Market analysis with returns
market_metrics = get_tao_market_metrics()
returns = calculate_tao_returns(price_data, period="daily")
```

### Agent Integration Example
```python
# How agents use TAO tools
from tools.tools_tao import fetch_tao_price_history
result = fetch_tao_price_history.invoke({"days": 7})
```

## Testing & Validation
### Unit Tests
- tests/test_tao_tools.py: Core function testing
- Price data validation testing
- Market metrics calculation testing

### Integration Tests
- API integration testing
- Multi-agent workflow validation
- Data export format validation

## Performance Considerations
- Memory usage: Efficient processing of price data
- Processing time: Optimized calculations for returns
- API rate limiting: Coordinated with subnet tools

## Error Handling
### Common Errors
- APIError: TAO API failures
- DataValidationError: Invalid price data
- NetworkError: Connection issues

### Logging
- tao_logger: TAO-specific operation logging
- Tool call logging with parameters
- Error logging with context

## Dependencies
### Required Libraries
- requests: HTTP API interactions
- pandas: Data processing
- datetime: Date/time operations

### Internal Dependencies
- taoTools: Core TAO functionality
- logs.logger: Logging system
- config.logging_config: Logger configuration

## Enhancement Opportunities
### Current Limitations
- Limited market data sources
- Basic price analysis functions
- Simple export formats

### Planned Improvements
- Advanced technical indicators
- Multiple data source integration
- Enhanced market analysis
- Real-time price streaming

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Documentation creation and function cataloging

### Maintenance Schedule
- Monthly API endpoint review
- Quarterly performance optimization
- Annual dependency updates

### Contact Information
- Primary maintainer: TAO data team
- Subject matter experts: Market analysis team
- Related documentation: API integration guides
