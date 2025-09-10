# Tools Analysis Documentation

## Tool Metadata
- **Name**: Analysis Tools
- **Module**: tools_analysis.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Comprehensive data analysis toolkit providing statistical analysis, visualization, correlation analysis, time series analysis, and financial metrics for Bittensor subnet data. Serves as the primary analytical engine for the analysis_agent and supports multi-agent workflows.

## Core Functions
- **load_csv_data**: Load and validate CSV files with automatic data type detection
- **describe_dataset**: Generate comprehensive statistical summaries with missing value analysis
- **correlation_analysis**: Create correlation matrices with heatmap visualization
- **time_series_analysis**: Temporal analysis with trend detection and volatility calculations
- **comparative_analysis**: Group comparisons with performance rankings
- **outlier_detection**: Statistical outlier detection using IQR, Z-score, and Modified Z-score
- **advanced_statistical_analysis**: Normality tests, distribution fitting, and advanced statistics
- **financial_performance_analysis**: Sharpe ratio, VaR, drawdown analysis for financial data
- **data_preprocessing**: Data cleaning, normalization, and feature engineering
- **multi_dataset_comparison**: Cross-dataset analysis and comparison metrics
- **generate_investment_recommendations**: Investment scoring and recommendation generation
- **performance_ranking**: Subnet performance ranking with multiple criteria
- **create_comprehensive_charts**: Multi-plot visualization creation
- **export_analysis_results**: Multi-format export (CSV, JSON, Excel)
- **discover_available_files**: Dynamic file discovery for analysis workflows
- **smart_file_selector**: Intelligent file selection based on analysis requirements

## LangChain Tools
- `load_csv_data()`: Load CSV files with validation and type detection
- `describe_dataset()`: Statistical summaries and data profiling
- `correlation_analysis()`: Correlation matrices with visualization
- `time_series_analysis()`: Temporal analysis and trend detection
- `comparative_analysis()`: Group comparison and ranking
- `outlier_detection()`: Statistical outlier identification
- `advanced_statistical_analysis()`: Advanced statistical tests and metrics
- `financial_performance_analysis()`: Financial metrics and risk analysis
- `data_preprocessing()`: Data cleaning and transformation
- `multi_dataset_comparison()`: Cross-dataset analysis
- `generate_investment_recommendations()`: Investment scoring and recommendations
- `performance_ranking()`: Performance-based ranking systems
- `create_comprehensive_charts()`: Multi-plot visualization
- `export_analysis_results()`: Data export in multiple formats
- `discover_available_files()`: File discovery for analysis
- `smart_file_selector()`: Intelligent file selection

## Function Documentation Guidelines
- Comprehensive parameter descriptions with types and defaults
- Return value specifications with data structure details
- Usage examples for common analysis scenarios
- Error handling for missing data and invalid inputs
- Performance considerations for large datasets
- Visualization output specifications
- Statistical test assumptions and limitations

## Agent Integration
### Used By Agents
- analysis_agent: Primary consumer for all analytical functions
- strategy_agent: Uses investment recommendations and performance rankings
- decision_agent: Consumes analysis results for decision making
- orchestrator_agent: Coordinates multi-step analytical workflows

### Tool Dependencies
- pandas: DataFrame operations and data manipulation
- numpy: Numerical computations and statistical operations
- matplotlib: Visualization and plotting
- seaborn: Advanced statistical visualizations (optional)
- scipy: Statistical tests and distributions
- pathlib: File system operations
- response_formatter: Standardized response formatting

## Configuration
### Environment Variables
- ANALYSIS_OUTPUT_DIR: Default output directory for analysis results
- VISUALIZATION_BACKEND: Matplotlib backend selection
- ANALYSIS_LOG_LEVEL: Logging level for analysis operations

### Parameters
- default_figure_size: (12, 8) for visualization outputs
- correlation_threshold: 0.7 for significant correlations
- outlier_threshold: 2.0 for Z-score outlier detection
- confidence_level: 0.95 for statistical tests
- max_file_size_mb: 100 for CSV file loading limits

## Usage Examples
### Basic Usage
```python
# Load and analyze CSV data
data = load_csv_data("data/combined/subnets_combined.csv")
summary = describe_dataset(data)
correlations = correlation_analysis(data, target_columns=["emission", "incentive"])
```

### Advanced Usage
```python
# Comprehensive financial analysis
financial_metrics = financial_performance_analysis(
    data, 
    return_column="daily_return",
    risk_free_rate=0.02
)
outliers = outlier_detection(data, method="modified_z_score")
recommendations = generate_investment_recommendations(data, top_n=10)
```

### Agent Integration Example
```python
# How analysis_agent uses these tools
from tools.tools_analysis import correlation_analysis
result = correlation_analysis.invoke({
    "csv_file": "data/combined/subnets_combined.csv",
    "target_columns": ["emission", "incentive", "dividends"]
})
```

## Testing & Validation
### Unit Tests
- tests/test_analysis_tools.py: Core function testing
- Mock data generation for consistent testing
- Statistical test validation with known datasets
- Visualization output validation

### Integration Tests
- Multi-agent workflow testing with analysis_agent
- End-to-end data pipeline validation
- Performance testing with large datasets
- Error handling validation

## Performance Considerations
- Memory usage: Efficient pandas operations for large datasets
- Processing time: Vectorized operations for statistical computations
- Scalability: Chunked processing for files >100MB
- Visualization: Optimized plotting for multiple charts
- Caching: Results caching for expensive computations

## Error Handling
### Common Errors
- FileNotFoundError: Missing CSV files or invalid paths
- ValueError: Invalid data types or missing required columns
- MemoryError: Dataset too large for available memory
- StatisticalError: Insufficient data for statistical tests

### Logging
- analysis_logger: Comprehensive operation logging
- Tool call logging with parameters and results
- Error logging with stack traces
- Performance metrics logging

## Dependencies
### Required Libraries
- pandas: >=1.3.0, DataFrame operations
- numpy: >=1.20.0, numerical computations
- matplotlib: >=3.3.0, visualization
- scipy: >=1.7.0, statistical functions
- pathlib: standard library, file operations

### Internal Dependencies
- tools.response_formatter: Standardized response formatting
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Enhancement Opportunities
### Current Limitations
- Large dataset memory limitations
- Limited real-time analysis capabilities
- Basic machine learning integration
- Visualization customization constraints

### Planned Improvements
- Streaming analysis for large datasets
- Advanced ML model integration
- Interactive visualization capabilities
- Real-time data processing
- Enhanced statistical test coverage

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation creation and function cataloging

### Maintenance Schedule
- Monthly review of statistical functions
- Quarterly performance optimization
- Annual dependency updates
- Continuous integration testing

### Contact Information
- Primary maintainer: Analysis team
- Subject matter experts: Data science team
- Related documentation: Agent documentation, workflow guides
