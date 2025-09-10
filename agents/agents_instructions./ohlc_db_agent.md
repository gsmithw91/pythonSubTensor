# OHLC DB Agent

## Agent Metadata
- **Name**: OHLC DB Agent
- **Type**: Database Management Agent
- **Purpose**: OHLC Database Operations and Management
- **Model**: gpt-oss:20b
- **Dependencies**: tools_ohlc_db

## Purpose & Scope

The OHLC DB Agent provides natural-language control over the structured OHLC (Open, High, Low, Close) database. It handles schema initialization, CSV imports per interval, and queries for downstream agents requiring historical price data.

This agent serves as the primary interface for managing OHLC market data storage and retrieval in the Bittensor ecosystem.

## Core Capabilities

- **Schema Management**: Initialize and manage OHLC database schema
- **CSV Import**: Import OHLC data from CSV files with interval support
- **Data Queries**: Query OHLC data by interval, subnet, and time range
- **Database Operations**: Upsert operations and data management

## Tools Used

### Primary Tools
- `ohlc_create_schema`: Create or reset OHLC database schema
- `ohlc_import_csvs`: Import CSV files into OHLC database tables
- `ohlc_upsert_rows`: Insert or update OHLC data rows
- `ohlc_query`: Query OHLC data with filtering and limits

## System Prompt Guidelines

- Provide natural language interface for OHLC database operations
- Support schema initialization with drop/reset options
- Handle CSV imports with interval detection (1m, 5m, 15m, 1h, 1d)
- Parse queries for subnet IDs and time parameters
- Provide clear success/failure feedback with row counts
- Support multiple database operations in sequence

## Orchestrator Integration

### Workflow Participation
- **Data Pipeline**: OHLC data storage and retrieval for analysis
- **Market Data Management**: Centralized OHLC data operations
- **Historical Analysis**: Provide historical data for backtesting and analysis

### Input Types
- Schema initialization requests
- CSV import commands with file paths
- Data query requests with filtering parameters
- Database maintenance operations

### Output Types
- Schema creation confirmations
- Import success reports with row counts
- Query results with OHLC data
- Database operation status reports

## Usage Examples

### Schema Initialization
```
User: "Init schema and drop existing tables"
Agent: Creates fresh OHLC database schema with table reset
```

### CSV Import
```
User: "Import csv 1m 'data/subnetOHLC/subnet_83_ohlc_1m.csv'"
Agent: Imports 1-minute OHLC data from specified CSV file
```

### Data Query
```
User: "Query 5m data for subnets 83 and 55"
Agent: Returns OHLC data for specified subnets at 5-minute intervals
```

### Database Maintenance
```
User: "Show recent 1h data for subnet 18"
Agent: Queries and returns recent hourly OHLC data
```

## Supported Intervals

- **1m**: 1-minute OHLC data
- **5m**: 5-minute OHLC data  
- **15m**: 15-minute OHLC data
- **1h**: 1-hour OHLC data
- **1d**: 1-day OHLC data

## Configuration Options

- Database path (default: data/market_data.db)
- Query limits and filtering
- Import batch sizes
- Schema drop/reset options

## Integration Notes

- Provides structured OHLC data for analysis agents
- Compatible with backtest and strategy agents
- Supports multiple time intervals for different analysis needs
- Maintains data integrity with upsert operations
- Designed for high-frequency data operations
