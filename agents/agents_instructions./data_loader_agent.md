# Data Loader Agent Documentation

## Agent Metadata
- **Name**: Data Loader Agent
- **Module**: data_loader_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Interactive data discovery, loading, and dataset assembly agent providing flexible CSV combination, file resolution, and dataset creation capabilities. Supports dynamic file discovery with smart selection and automated dataset assembly for analysis workflows.

## Core Capabilities
- **Data Discovery**: Dynamic file discovery with filtering and metadata
- **Smart Selection**: Intelligent file selection based on criteria
- **Dataset Assembly**: Automated dataset creation from multiple sources
- **Data Validation**: Quality assessment and integrity checking
- **File Resolution**: Advanced path resolution and validation
- **Batch Processing**: Efficient batch file loading operations
- **Data Transformation**: Preprocessing and feature engineering
- **Export Management**: Multi-format dataset export capabilities

## Tools Used
### Primary Tools
- `discover_available_files()`: File discovery and enumeration
- `smart_file_selector()`: Intelligent file selection
- `load_csv_data()`: CSV data loading with validation
- `combine_csv_files()`: Multi-file CSV combination
- `create_dataset()`: Automated dataset assembly
- `validate_data_quality()`: Data quality assessment
- `preprocess_dataset()`: Data preprocessing operations
- `export_dataset()`: Dataset export in multiple formats

### Advanced Tools
- `get_file_metadata()`: File information retrieval
- `resolve_file_paths()`: Path resolution and validation
- `batch_load_files()`: Batch file loading operations
- `merge_datasets()`: Dataset merging and joining
- `filter_dataset()`: Data filtering and subsetting
- `transform_dataset()`: Data transformation operations

## System Prompt Guidelines
The data loader agent should:
- Prioritize data quality and validation in all operations
- Provide intelligent file discovery and selection recommendations
- Handle various CSV formats and encoding issues gracefully
- Combine datasets with appropriate alignment and join strategies
- Validate data integrity before passing to analysis agents
- Maintain comprehensive metadata about loaded datasets
- Support interactive data exploration and discovery
- Optimize memory usage for large dataset operations

## Orchestrator Integration
### Workflow Participation
- **complete_analysis**: Prepare datasets for analysis agent
- **complete_investment_pipeline**: Load and combine data for analysis
- **data_preparation_workflow**: Primary data loading and preparation

### Input Types
- `file_paths`: Specific file paths for loading
- `discovery_criteria`: File discovery parameters and filters
- `combination_requests`: Dataset combination specifications
- `preprocessing_instructions`: Data transformation requirements

### Output Types
- `datasets`: Processed datasets for analysis_agent
- `csv_files`: Combined CSV files for further processing
- `data_summaries`: Dataset metadata and quality reports
- `file_inventories`: Available file listings and metadata

## Input/Output Specifications
### Input Format
```json
{
  "operation_type": "discover|load|combine|preprocess",
  "parameters": {
    "directory": "string",
    "file_pattern": "string",
    "combination_method": "concat|merge|join",
    "quality_threshold": "float",
    "preprocessing_steps": ["string"]
  },
  "selection_criteria": {
    "size_limits": "object",
    "date_range": "object",
    "file_types": ["string"]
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
  "agent_name": "data_loader_agent",
  "operation": "string",
  "data": {
    "datasets": "array",
    "file_inventory": "array",
    "quality_report": "object",
    "metadata": "object"
  },
  "workflow_context": {
    "workflow_id": "string",
    "loaded_datasets": "array",
    "execution_history": "array"
  },
  "metadata": {
    "files_processed": "integer",
    "total_records": "integer",
    "processing_time": "float"
  }
}
```

## Dependencies
### Required Libraries
- pandas: >=1.3.0, data processing and CSV operations
- pathlib: standard library, file system operations
- glob: standard library, pattern-based file discovery
- os: standard library, operating system interface
- json: standard library, metadata management

### Internal Dependencies
- tools.tools_dataloader: Core data loading functions
- tools.tools_file_resolver: File resolution integration
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Configuration
### Environment Variables
- DATA_ROOT_DIR: Root directory for data files
- TEMP_DATA_DIR: Temporary data processing directory
- MAX_FILE_SIZE_MB: Maximum file size limit
- DEFAULT_CSV_ENCODING: Default CSV encoding

### Agent Parameters
- max_files_per_discovery: 100
- default_combine_method: "concat"
- quality_threshold: 0.8
- chunk_size: 10000 rows

## Usage Examples
### Basic Data Discovery
```python
# Discover and load data files
result = data_loader_agent.invoke({
    "operation_type": "discover",
    "parameters": {
        "directory": "data/subnets/",
        "file_pattern": "*.csv",
        "include_metadata": True
    }
})
```

### Dataset Combination
```python
# Combine multiple CSV files
result = data_loader_agent.invoke({
    "operation_type": "combine",
    "parameters": {
        "file_paths": ["subnet_82.csv", "subnet_94.csv"],
        "combination_method": "outer_join",
        "key_columns": ["timestamp", "subnet_id"]
    }
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = data_loader_agent.invoke({
    "operation_type": "preprocess",
    "parameters": {
        "datasets": discovered_datasets,
        "preprocessing_steps": ["remove_duplicates", "fill_missing"]
    },
    "workflow_context": {
        "workflow_id": "investment_pipeline_001",
        "step_number": 2
    }
})
```

## Testing & Validation
### Unit Tests
- File discovery accuracy
- CSV combination validation
- Data quality assessment
- Error handling scenarios

### Integration Tests
- Multi-agent workflow coordination
- Large dataset processing
- Memory usage optimization
- Performance benchmarking

## Known Issues & Limitations
### Current Limitations
- Memory constraints with very large files
- Limited file format support beyond CSV
- Basic data quality metrics
- Manual optimization for complex joins

### Planned Improvements
- Support for additional file formats (JSON, Parquet, Excel)
- Advanced data profiling and quality assessment
- Streaming data processing for large files
- Machine learning-based data preprocessing

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Data quality monitoring
- Weekly: Performance optimization review
- Monthly: Feature enhancement updates
- Quarterly: Data processing framework review

### Contact Information
- Primary maintainer: Data engineering team
- Subject matter experts: Data quality team
- Related documentation: Data pipeline guides, quality standards
