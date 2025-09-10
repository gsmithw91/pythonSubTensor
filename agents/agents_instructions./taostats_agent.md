# TaoStats Agent

## Agent Metadata
- **Name**: TaoStats Agent
- **Type**: Web Scraping Agent
- **Purpose**: TaoStats.io Data Scraping and Export
- **Model**: Ollama (configurable)
- **Dependencies**: tools_taostats

## Purpose & Scope

The TaoStats Agent is an Ollama-powered scraping agent specialized in extracting data from taostats.io. It can discover subnet IDs, scrape sidebar metrics, and save data to CSV files. Built in the same style as other agents in the Bittensor ecosystem.

This agent provides automated access to TaoStats.io data for analysis and monitoring purposes.

## Core Capabilities

- **Subnet Discovery**: Discover available subnet IDs from taostats.io
- **Metrics Scraping**: Scrape sidebar metrics and subnet data
- **CSV Export**: Save scraped data to CSV files for analysis
- **Web Navigation**: Navigate taostats.io structure and extract relevant data

## Tools Used

### Primary Tools
- `taostats_discover_subnets`: Discover available subnet IDs from taostats.io
- `taostats_scrape_subnets`: Scrape subnet metrics and sidebar data
- `taostats_write_csv`: Export scraped data to CSV files

## System Prompt Guidelines

- Specialize in scraping https://taostats.io efficiently
- Use tools when users request scraping or data export operations
- Keep outputs concise and focused on data extraction results
- Handle web scraping errors gracefully with retry logic
- Provide clear feedback on scraping success and data availability

## Orchestrator Integration

### Workflow Participation
- **Data Collection**: Automated TaoStats data collection workflows
- **Market Monitoring**: Regular scraping for market data updates
- **Subnet Analysis**: Discover and analyze subnet performance data

### Input Types
- Subnet discovery requests
- Specific subnet scraping commands
- CSV export requests for scraped data
- Bulk data collection operations

### Output Types
- Discovered subnet ID lists
- Scraped metrics and performance data
- CSV files with exported data
- Scraping status and error reports

## Usage Examples

### Subnet Discovery
```
User: "Discover all available subnets on taostats.io"
Agent: Uses taostats_discover_subnets to find and list all subnet IDs
```

### Metrics Scraping
```
User: "Scrape metrics for subnets 18, 82, 94"
Agent: Scrapes sidebar metrics and data for specified subnets
```

### Data Export
```
User: "Export the scraped data to CSV"
Agent: Saves scraped subnet data to CSV files for analysis
```

### Bulk Operations
```
User: "Scrape all subnet data and export to CSV"
Agent: Discovers subnets, scrapes all data, and exports to CSV files
```

## Configuration Options

- Scraping intervals and retry logic
- CSV export formats and file naming
- Subnet filtering and selection criteria
- Error handling and timeout settings
- Data validation and cleaning parameters

## Integration Notes

- Provides alternative data source to TAO stats API
- Compatible with analysis and data loader agents
- Supports both individual and bulk scraping operations
- Maintains data consistency with other data collection agents
- Designed for automated and manual data collection workflows
