# Data Agent Documentation

## Agent Metadata
- **Name**: Data Agent
- **Module**: data_agent.py
- **Type**: Core
- **Status**: Production
- **Priority**: High
- **LangChain Integration**: Yes

## Purpose & Scope
Unified data agent that consolidates TAO/subnet data collection, OHLC file management, and OHLC DB operations.

## Core Capabilities
- **CSV Exports**: TAO and Subnet data to `data/` folders
- **OHLC File Management**: Analyze, cleanup, combine, in-memory loading
- **OHLC DB**: Schema init, CSV import, queries
- **Rate Limits**: Configure and probe API limits

## Tools Used
### TAO & Subnet
- `save_tao_history_csv`, `save_tao_ohlc_csv`
- `save_subnets_live_snapshot`, `save_subnet_pool_history_csv`, `save_subnet_ohlc_csv`, `save_subnet_ohlc_last_hours_csv`
- `save_multi_subnet_pool_history_csv`, `save_multi_subnet_ohlc_last_hours_csv`
- `fetch_tao_live`, `fetch_tao_ohlc_last_hours`, `fetch_subnets_live`, `fetch_subnet_ohlc_last_hours`

### OHLC File Management
- `analyze_ohlc_folder_status`, `cleanup_empty_ohlc_files`, `cleanup_old_ohlc_files`
- `find_ohlc_files_by_criteria`, `combine_ohlc_files`, `get_ohlc_dataframe_in_memory`

### OHLC DB
- `ohlc_create_schema`, `ohlc_import_csvs`, `ohlc_upsert_rows`, `ohlc_query`

### Helpers
- `get_api_rate_metrics`, `configure_api_rate_limits`, `probe_api_limits`
- Optional: `btcli_subnet_list`, `btcli_wallet_balance`, `btcli_stake_list`

## System Prompt Guidelines
The data agent should:
- Prefer multi-subnet operations for bulk jobs
- Use `hours_back` consistently for time-bounded requests
- Provide a summary preview before expensive operations
- Keep responses actionable with paths, file counts, and sizes

### Strict Rules for Tool Use
- Always use `.invoke({...})` when available; avoid positional calls
- Do NOT pass placeholder args
- For DB operations, include `db_path` (default to `data/market_data.db` if omitted)
- For CSV operations, include clear filenames or allow tools to auto-name

### Tool Usage Cheatsheet
- Export last 24h OHLC for 83,62 (1m):
  - `save_multi_subnet_ohlc_last_hours_csv.invoke({"netuids":[83,62],"hours_from_end":24,"res":"1m"})`
- Combine OHLC files for 83,62 (past 24h):
  - `combine_ohlc_files.invoke({"subnet_ids":[83,62],"hours_back":24})`
- Load dataframe in memory (6h, 83,62):
  - `get_ohlc_dataframe_in_memory.invoke({"subnet_ids":[83,62],"hours_back":6})`
- Initialize DB schema:
  - `ohlc_create_schema.invoke({"db_path":"data/market_data.db","drop_existing":false})`
- Import CSVs (1m):
  - `ohlc_import_csvs.invoke({"db_path":"data/market_data.db","interval":"1m","csv_files":["data/subnetOHLC/subnet_83_1m.csv"]})`
- Query DB (5m for 83,62):
  - `ohlc_query.invoke({"db_path":"data/market_data.db","interval":"5m","netuids":[83,62],"limit":100})`
