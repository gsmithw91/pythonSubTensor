# Database Agent Documentation

## Agent Metadata
- **Name**: Database Agent
- **Module**: database_agent.py
- **Type**: Specialized
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Unified CSV and SQLite database operations agent providing schema management, querying, import/export, and data persistence capabilities. Supports seamless integration between CSV files and SQLite databases with comprehensive data management features.

## Core Capabilities
- **Database Management**: SQLite database creation and schema management
- **Data Import/Export**: Seamless CSV to database and database to CSV operations
- **Query Execution**: SQL query execution with parameter binding and validation
- **Schema Operations**: Table creation, modification, and metadata management
- **Data Validation**: Integrity checks and consistency validation
- **Backup Operations**: Database backup and restoration capabilities
- **Performance Optimization**: Index management and query optimization
- **Transaction Management**: ACID compliance and transaction handling

## Tools Used
### Primary Tools
- `create_database()`: Database initialization and setup
- `execute_query()`: SQL query execution with parameter binding
- `import_csv_to_db()`: CSV to database import operations
- `export_db_to_csv()`: Database to CSV export operations
- `get_table_schema()`: Schema information retrieval
- `list_database_tables()`: Table enumeration and metadata
- `create_table_from_csv()`: Auto-schema generation from CSV
- `update_table_data()`: Record updates and modifications

### Advanced Tools
- `delete_table_records()`: Record deletion with filtering
- `backup_database()`: Database backup operations
- `restore_database()`: Backup restoration and recovery
- `optimize_database()`: Performance optimization and maintenance
- `validate_data_integrity()`: Data consistency validation
- `manage_indexes()`: Index creation and management

## System Prompt Guidelines
The database agent should:
- Prioritize data integrity and ACID compliance in all operations
- Provide clear schema management and validation
- Handle SQL injection prevention through parameter binding
- Optimize query performance through proper indexing
- Maintain comprehensive backup and recovery procedures
- Support both CSV and SQLite data formats seamlessly
- Provide detailed error handling and recovery mechanisms
- Integrate with data loader and analysis agents for data pipeline workflows

## Orchestrator Integration
### Workflow Participation
- **data_persistence_workflow**: Primary database operations and management
- **analysis_data_preparation**: Prepare and structure data for analysis
- **backup_and_recovery**: Database maintenance and backup operations

### Input Types
- `csv_files`: CSV files for database import
- `sql_queries`: SQL queries for execution
- `schema_definitions`: Database schema specifications
- `backup_requests`: Database backup and restoration requests

### Output Types
- `query_results`: SQL query execution results
- `database_status`: Database operation status and metadata
- `export_files`: CSV exports from database tables
- `schema_information`: Database schema and table metadata

## Input/Output Specifications
### Input Format
```json
{
  "operation_type": "query|import|export|schema|backup",
  "parameters": {
    "database_name": "string",
    "table_name": "string",
    "query": "string",
    "csv_path": "string",
    "schema_definition": "object"
  },
  "query_parameters": "array",
  "options": {
    "create_if_not_exists": "boolean",
    "validate_integrity": "boolean",
    "optimize_performance": "boolean"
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
  "agent_name": "database_agent",
  "operation": "string",
  "data": {
    "query_results": "array",
    "affected_rows": "integer",
    "schema_info": "object",
    "export_path": "string"
  },
  "workflow_context": {
    "workflow_id": "string",
    "database_operations": "array",
    "execution_history": "array"
  },
  "metadata": {
    "execution_time": "float",
    "records_processed": "integer",
    "database_size": "string"
  }
}
```

## Dependencies
### Required Libraries
- sqlite3: standard library, SQLite database operations
- pandas: >=1.3.0, CSV processing and data manipulation
- pathlib: standard library, file system operations
- json: standard library, configuration management
- datetime: standard library, timestamp management

### Internal Dependencies
- tools.tools_database: Core database functions
- tools.tools_dataloader: Data loading integration
- logs.logger: Comprehensive logging system
- config.logging_config: Logger configuration

## Configuration
### Environment Variables
- DATABASE_DIR: Database storage directory
- BACKUP_DIR: Database backup location
- MAX_QUERY_TIMEOUT: Query timeout limit
- AUTO_BACKUP_INTERVAL: Automatic backup frequency

### Agent Parameters
- default_database_name: "bittensor_data.db"
- max_records_per_query: 10000
- backup_retention_days: 30
- index_optimization_threshold: 1000 records

## Usage Examples
### Basic Database Operations
```python
# Create database and import CSV
result = database_agent.invoke({
    "operation_type": "import",
    "parameters": {
        "database_name": "portfolio.db",
        "table_name": "stakes",
        "csv_path": "data/stakes.csv"
    }
})
```

### Query Execution
```python
# Execute SQL query with parameters
result = database_agent.invoke({
    "operation_type": "query",
    "parameters": {
        "database_name": "analytics.db",
        "query": "SELECT * FROM performance WHERE subnet_id = ? AND date > ?"
    },
    "query_parameters": [82, "2024-09-01"]
})
```

### Orchestrator Integration
```python
# Multi-agent workflow integration
result = database_agent.invoke({
    "operation_type": "export",
    "parameters": {
        "database_name": "bittensor_data.db",
        "table_name": "subnet_performance",
        "export_format": "csv"
    },
    "workflow_context": {
        "workflow_id": "analysis_pipeline_001",
        "step_number": 1
    }
})
```

## Testing & Validation
### Unit Tests
- SQL query execution accuracy
- CSV import/export validation
- Schema creation and validation
- Transaction handling verification

### Integration Tests
- Multi-agent workflow coordination
- Large dataset import/export
- Backup and recovery procedures
- Performance optimization validation

## Known Issues & Limitations
### Current Limitations
- SQLite-only database support
- Limited concurrent access capabilities
- Basic query optimization
- Simple backup strategies

### Planned Improvements
- PostgreSQL and MySQL support
- Advanced query optimization and caching
- Connection pooling for concurrent access
- Automated backup and recovery systems
- Real-time data synchronization capabilities

## Maintenance Notes
### Last Updated
- Date: 2024-09-08
- Changes: Comprehensive documentation recreation with enhanced capabilities

### Maintenance Schedule
- Daily: Database optimization and cleanup
- Weekly: Backup validation and testing
- Monthly: Performance analysis and tuning
- Quarterly: Database schema review and enhancement

### Contact Information
- Primary maintainer: Database operations team
- Subject matter experts: Data architecture team
- Related documentation: Database schema guides, backup procedures
