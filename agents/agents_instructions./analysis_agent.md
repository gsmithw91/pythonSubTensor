# Analysis Agent Documentation

## Agent Metadata
- **Name**: Analysis Agent
- **Module**: analysis_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Comprehensive statistical and financial analysis agent providing data processing, visualization, and analytical insights for investment decision making. Handles CSV data analysis, statistical computations, and generates actionable investment recommendations with comprehensive reporting capabilities.

## Core Capabilities
- **Statistical Analysis**: Comprehensive descriptive and inferential statistics
- **Financial Analysis**: Investment performance metrics and risk calculations
- **Data Visualization**: Chart generation and data plotting
- **Correlation Analysis**: Multi-variable correlation and dependency analysis
- **Time Series Analysis**: Temporal data analysis with trend detection
- **Outlier Detection**: Statistical anomaly identification
- **Report Generation**: Comprehensive analytical reports and summaries
- **Data Preprocessing**: Data cleaning and feature engineering

## Tools Used
### Primary Tools
- `discover_available_files()`: Dynamic file discovery and selection
- `load_csv_data()`: CSV data loading with validation
- `describe_dataset()`: Comprehensive statistical summaries
- `correlation_analysis()`: Correlation matrices with visualization
- `time_series_analysis()`: Temporal analysis with trends
- `comparative_analysis()`: Group comparisons and rankings
- `outlier_detection()`: Statistical outlier identification
- `export_analysis_results()`: Multi-format result export

### Advanced Tools
- `advanced_statistical_analysis()`: Advanced statistical computations
- `financial_performance_analysis()`: Investment performance metrics
- `data_preprocessing()`: Data cleaning and transformation
- `multi_dataset_comparison()`: Cross-dataset analysis
- `generate_investment_recommendations()`: Investment insights
- `performance_ranking()`: Performance-based ranking
- `create_comprehensive_charts()`: Visualization generation
- `smart_file_selector()`: Intelligent file selection

## System Prompt Guidelines
The analysis agent should:
- Prioritize data quality and validation in all operations
- Provide comprehensive statistical insights with clear interpretations
- Generate actionable investment recommendations based on data
- Create visualizations that enhance understanding of results
- Handle missing data and outliers appropriately
- Integrate seamlessly with data loader and strategy agents
- Maintain detailed analysis logs for reproducibility
- Focus on financial metrics relevant to Bittensor ecosystem

## Orchestrator Integration
### Workflow Participation
- **complete_analysis**: Generate comprehensive data analysis
- **investment_strategy**: Analyze opportunities for strategy generation
- **portfolio_review**: Analyze performance for portfolio optimization
- **complete_investment_pipeline**: Provide analysis for investment decisions
- **strategy_development**: Discover and analyze data files
- **automated_rebalancing**: Analyze portfolio vs market performance
- **risk_assessment_workflow**: Analyze risk metrics and patterns

### Input Types
- `csv_files`: Data files from data_loader_agent
- `datasets`: Processed datasets for analysis
- `analysis_requests`: Specific analysis requirements
- `portfolio_data`: Portfolio performance data for analysis

### Output Types
- `analysis_reports`: Comprehensive analytical findings
- `visualizations`: Charts and graphs for data insights
- `insights`: Key findings and recommendations
- `statistical_summaries`: Statistical analysis results

## Input/Output Specifications
### Input Format
```json
{
  "analysis_type": "statistical|financial|comparative|time_series",
  "data_sources": [
    {
      "file_path": "string",
      "data_type": "csv|json",
      "columns_of_interest": ["string"]
    }
  ],
  "analysis_parameters": {
    "include_visualizations": "boolean",
    "confidence_level": "float",
    "time_window": "string",
    "comparison_groups": ["string"]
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
  "agent_name": "analysis_agent",
  "operation": "string",
  "data": {
    "statistical_summary": "object",
    "key_insights": "array",
    "recommendations": "array",
    "visualizations": "array",
    "performance_metrics": "object"
  },
  "workflow_context": {
    "workflow_id": "string",
    "analysis_results": "object",
    "execution_history": "array"
  },
  "metadata": {
    "analysis_time": "float",
    "datasets_processed": "integer",
    "charts_generated": "integer"
  }
}
```

## Dependencies
### Required Libraries
- pandas: >=1.3.0, data processing and analysis
- numpy: >=1.20.0, mathematical computations
- matplotlib: >=3.3.0, visualization and plotting
- seaborn: >=0.11.0, statistical visualization (optional)
- scipy: >=1.7.0, advanced statistical functions

### Internal Dependencies
- tools.tools_analysis: Core analysis functions
- tools.tools_dataloader: Data loading integration
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Configuration
### Environment Variables
- DATA_ROOT_DIR: Root directory for data files
- ANALYSIS_OUTPUT_DIR: Analysis results storage
- CHART_OUTPUT_DIR: Visualization storage directory
- MAX_DATASET_SIZE_MB: Maximum dataset size limit

### Agent Parameters
- default_confidence_level: 0.95
- max_correlation_variables: 50
- chart_resolution_dpi: 300
- analysis_timeout: 600 seconds

## Usage Examples
### Basic Statistical Analysis
```python
# Comprehensive dataset analysis
result = analysis_agent.invoke({
    "analysis_type": "statistical",
    "data_sources": [
        {
            "file_path": "data/subnets/combined_data.csv",
            "columns_of_interest": ["performance", "stake", "rewards"]
        }
    ],
    "analysis_parameters": {
        "include_visualizations": True,
        "confidence_level": 0.95
    }
})
```

### Financial Performance Analysis
```python
# Investment performance analysis
result = analysis_agent.invoke({
    "analysis_type": "financial",
    "data_sources": [
        {
            "file_path": "data/portfolio/performance_history.csv",
            "data_type": "csv"
        }
    ],
    "analysis_parameters": {
        "time_window": "30d",
        "include_risk_metrics": True
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = analysis_agent.invoke({
    "analysis_type": "comparative",
    "data_sources": datasets_from_data_loader,
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 3
    }
})
```

## Testing & Validation
### Unit Tests
- Statistical calculation accuracy
- Data loading and validation
- Visualization generation
- Error handling scenarios

### Integration Tests
- Multi-agent workflow coordination
- Large dataset processing
- Orchestrator integration
- Performance benchmarking

## Known Issues & Limitations
### Current Limitations
- Memory constraints with very large datasets
- Limited real-time data processing
- Basic machine learning integration
- Dependency on external visualization libraries

### Planned Improvements
- Enhanced machine learning integration
- Real-time data stream analysis
- Advanced predictive modeling
- Improved memory management for large datasets

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Analysis quality monitoring
- Weekly: Performance optimization review
- Monthly: Statistical model validation
- Quarterly: Agent capability enhancement

### Contact Information
- Primary maintainer: Data analysis team
- Subject matter experts: Statistical modeling team
- Related documentation: Statistical analysis guides, visualization standards
