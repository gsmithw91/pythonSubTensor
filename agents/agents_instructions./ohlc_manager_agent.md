# OHLC Manager Agent

## Agent Metadata
- **Name**: OHLC Manager Agent
- **Type**: Data Management Agent
- **Purpose**: Advanced OHLC Data File Management
- **Model**: gpt-oss:20b
- **Dependencies**: tools_ohlc_manager

## Purpose & Scope

The OHLC Manager Agent provides advanced management capabilities for OHLC data files with natural language commands. It handles cleanup operations, file combining, time-based filtering, and intelligent data management across the OHLC data ecosystem.

This agent serves as the primary interface for maintaining and organizing OHLC data files efficiently.

## Core Capabilities

- **Folder Analysis**: Analyze OHLC folder status and file organization
- **File Cleanup**: Remove empty and old OHLC files with intelligent suggestions
- **Data Combining**: Combine OHLC files from multiple subnets and time periods
- **Criteria-Based Search**: Find OHLC files based on specific criteria
- **Memory Operations**: Load OHLC dataframes into memory for processing
- **Smart Suggestions**: Provide intelligent cleanup and optimization recommendations

## Tools Used

### Primary Tools
- `analyze_ohlc_folder_status`: Analyze OHLC folder organization and statistics
- `cleanup_empty_ohlc_files`: Remove empty or corrupted OHLC files
- `cleanup_old_ohlc_files`: Remove outdated OHLC files based on age criteria
- `find_ohlc_files_by_criteria`: Search OHLC files by subnet, date, or size
- `combine_ohlc_files`: Combine multiple OHLC files into unified datasets
- `get_ohlc_dataframe_in_memory`: Load OHLC data into memory for processing
- `smart_ohlc_cleanup_suggestions`: Generate intelligent cleanup recommendations

## System Prompt Guidelines

- Process OHLC management requests with advanced natural language understanding
- Provide intelligent file cleanup and organization suggestions
- Handle complex data combining operations across multiple criteria
- Support time-based filtering and subnet-specific operations
- Generate comprehensive folder analysis and statistics
- Maintain data integrity during cleanup and combining operations

## Orchestrator Integration

### Workflow Participation
- **Data Maintenance**: OHLC data cleanup and organization workflows
- **Data Preparation**: Prepare OHLC data for analysis and backtesting
- **Storage Optimization**: Optimize OHLC data storage and organization

### Input Types
- OHLC folder analysis requests
- File cleanup commands with criteria
- Data combining requests for multiple subnets
- Search queries for specific OHLC files

### Output Types
- Folder analysis reports with statistics
- Cleanup operation results and suggestions
- Combined OHLC datasets
- Search results with file metadata

## Usage Examples

### Folder Analysis
```
User: "Analyze the OHLC folder status"
Agent: Provides comprehensive analysis of OHLC files, sizes, and organization
```

### Smart Cleanup
```
User: "Clean up old and empty OHLC files"
Agent: Identifies and removes outdated/empty files with safety checks
```

### Data Combining
```
User: "Combine OHLC data for subnets 18, 82, 94 from the last week"
Agent: Combines relevant OHLC files into unified dataset
```

### File Search
```
User: "Find all 1-minute OHLC files larger than 1MB"
Agent: Searches and returns matching files with metadata
```

## Configuration Options

- Cleanup age thresholds for old file removal
- File size criteria for search and cleanup
- Combining parameters for data aggregation
- Memory limits for dataframe operations
- Safety checks for cleanup operations

## Integration Notes

- Advanced natural language processing for complex requests
- Maintains data integrity during all operations
- Compatible with OHLC DB Agent for database operations
- Supports both individual and batch file operations
- Provides detailed logging and operation tracking
