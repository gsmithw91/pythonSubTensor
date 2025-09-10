# Data Manager Agent

## Agent Metadata
- **Name**: Data Manager Agent
- **Type**: Utility Agent
- **Purpose**: Centralized Data Folder Management
- **Model**: Ollama (configurable)
- **Dependencies**: tools_data_manager, tools_file_resolver

## Purpose & Scope

The Data Manager Agent provides centralized data folder management and file operations for the Bittensor ecosystem. It serves as the unified interface for data discovery, metadata management, file organization, and data catalog services across all agents.

This agent eliminates the need for individual agents to manage their own file discovery and provides consistent data access patterns throughout the system.

## Core Capabilities

- **File Discovery**: Complete data folder inventory across all directories
- **Metadata Management**: File sizes, timestamps, content summaries, integrity validation
- **Data Organization**: Categorization by type, directory structure analysis
- **Content Preview**: Safe preview of CSV, JSON, database, and text files
- **Data Catalog**: Searchable catalog of all data assets with descriptions
- **File Validation**: Integrity checks for CSV, JSON, and database files
- **Cleanup Management**: Identify old, large, duplicate, and empty files
- **Backup Services**: Automated backup of critical files with organization

## Tools Used

### Primary Tools
- `discover_all_files`: Complete data folder inventory with metadata
- `get_file_metadata`: Detailed metadata for specific files
- `search_files_by_pattern`: Pattern-based file search
- `get_directory_structure`: Directory hierarchy analysis
- `get_file_content_preview`: Safe content preview without full loading
- `organize_files_by_type`: File categorization and organization
- `create_data_catalog`: Searchable data asset catalog
- `get_data_statistics`: Data folder statistics and summaries

### Enhanced Tools
- `find_related_files`: Relationship mapping between files
- `validate_file_integrity`: File validation and integrity checks
- `suggest_file_cleanup`: Cleanup recommendations
- `backup_important_files`: Automated backup management

### File Resolver Tools
- `resolve_file_reference`: User-friendly file reference resolution
- `resolve_database_reference`: Database alias resolution
- `list_files_by_type`: Type-based file listing
- `list_available_databases`: Database inventory

## System Prompt Guidelines

- Provide comprehensive data folder management services
- Use user-friendly file references instead of raw paths
- Maintain data catalog with searchable metadata
- Suggest optimizations and cleanup opportunities
- Validate file integrity before operations
- Create organized backup strategies
- Support natural language file queries
- Coordinate with other agents for data access

## Orchestrator Integration

### Workflow Participation
- **Data Management Workflow**: Complete data folder maintenance
- **Enhanced Data Pipeline**: Multi-agent pipeline with centralized management
- **File Discovery Services**: Dynamic file discovery for all agents

### Input Types
- File discovery requests
- Metadata queries
- Data organization requests
- Backup and cleanup operations
- File validation requests

### Output Types
- File inventories with metadata
- Data catalogs and statistics
- Cleanup recommendations
- Backup confirmations
- File validation reports

## Usage Examples

### Complete Data Discovery
```
User: "Show me all available data files"
Agent: Discovers 133 files across 21 directories with metadata and statistics
```

### File Organization
```
User: "Organize files by type and suggest cleanup"
Agent: Categorizes files and provides cleanup recommendations for optimization
```

### Data Catalog Creation
```
User: "Create a searchable catalog of all data assets"
Agent: Builds comprehensive catalog with descriptions and metadata
```

### Backup Management
```
User: "Backup important analysis files"
Agent: Creates organized backups with timestamped structure
```

## Data Folder Structure

Manages 20+ directories including:
- alerts/, analysis/, analysis_ready/, backtests/
- combined/, decisions/, execution/, models/
- portfolio/, strategies/, subnetOHLC/, subnetPoolHist/
- subnetPoolHistPaged/, subnetsCurrent/, taoHistory/
- taoOHLC/, workflows/

## Configuration Options

- File discovery depth and scope
- Metadata collection preferences
- Backup retention policies
- Cleanup thresholds and criteria
- Catalog update frequency

## Integration Notes

- Provides services to all other agents
- Maintains user-friendly file reference system
- Compatible with server/app_enhanced.py for frontend
- Coordinates with database_agent for unified management
- Supports orchestrator workflows with context tracking
