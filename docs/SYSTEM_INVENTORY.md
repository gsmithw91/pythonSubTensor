Bittensor Quant System Inventory

This document inventories the current agents, tools, and API routes so you can port the functionality into a fresh, end‑to‑end system (Discord + React UI + CLI) for quant trading on the Bittensor network.

Interaction Channels
- CLI: unified and orchestrator CLIs for direct use and debugging
- React UI: calls backend API for health/status, workflows, agent commands, data panels
- Discord: backend can dispatch alerts and send files via a Discord route

Agents
- agents/unified_bittensor_agent.py → build_unified_bittensor_agent()
  - Single agent that binds most tools across data collection, staking, strategy, decision, risk, DB, and utilities.
  - CLI fast‑path for natural OHLC requests.
- agents/orchestrator_agent.py → build_orchestrator_agent()
  - Delegates to multiple specialized agents and workflow tools; optional extra tools via env.
- Specialized agents (thin wrappers around tool sets):
  - agents/subnet_data_agent.py → build_subnet_data_agent()
  - agents/data_agent.py → build_data_agent()
  - agents/stake_agent.py → build_stake_agent()
  - agents/strategy_agent.py → build_strategy_agent()
  - agents/decision_agent.py → build_decision_agent()
  - agents/analysis_agent.py → build_analysis_agent()
  - agents/alert_agent.py → build_alert_agent()
  - agents/backtest_agent.py → build_backtest_agent()
  - agents/portfolio_insights_agent.py → build_portfolio_insights_agent()
  - agents/risk_agent.py → build_risk_agent()
  - agents/knowledge_agent.py → build_knowledge_agent()
  - agents/trading_advisor_agent.py → build_trading_advisor_agent()
  - agents/simple_stake_agent.py → build_minimal_agent()
  - agents/taostats_agent.py → build_taostats_agent()

Tools (by module)

- tools/tools_subnet.py
  - fetch_subnets_live, fetch_subnet_pool_history
  - fetch_subnet_ohlc, fetch_subnet_ohlc_last_hours
  - save_subnet_ohlc_csv, save_subnet_ohlc_last_hours_csv
  - save_multi_subnet_pool_history_csv, save_multi_subnet_ohlc_last_hours_csv
  - save_subnets_live_snapshot
  - upsert_subnet_ohlc_last_hours_to_db, upsert_multi_subnet_ohlc_last_hours_to_db
  - upsert_subnet_ohlc_window_to_db, upsert_subnet_ohlc_natural_time_to_db
  - handle_ohlc_request (natural language OHLC upsert/preview)
  - calculate_stake_quote, calculate_unstake_quote
  - get_api_rate_metrics, configure_api_rate_limits, probe_api_limits

- tools/tools_tao.py
  - fetch_tao_history, fetch_tao_ohlc, fetch_tao_ohlc_last_hours
  - save_tao_history_csv, save_tao_ohlc_csv

- tools/tools_services_client.py (backend service routes)
  - server_health_tool, server_health_checklist_tool, server_status_tool
  - ohlc_run_now_tool
  - ohlc_backfill_tool(hours_from_end, res, ...)
  - ohlc_backfill_preset_tool(preset)
  - ohlc_list_presets_tool
  - discord_send_file_tool

- tools/tools_stake_enhanced.py
  - get_portfolio_status
  - batch_stake_operations, batch_stake_add, batch_stake_remove
  - stake_add_by_identifier, stake_remove_by_identifier
  - validate_batch_risk_limits, auto_rebalance_portfolio
  - get_risk_config, update_risk_config

- tools/tools_btcli.py
  - btcli_stake_list, btcli_wallet_balance, btcli_stake_add, btcli_stake_remove

- tools/tools_strategy.py
  - generate_investment_strategy (LangChain wrapper: generate_investment_strategy_tool)
  - save_strategy, load_strategy, list_available_strategies
  - evaluate_strategy_performance
  - load_analysis_summary, discover_analysis_files

- tools/tools_analysis.py
  - load_csv_data, describe_dataset
  - correlation_analysis, time_series_analysis, comparative_analysis, outlier_detection
  - export_analysis_results

- tools/tools_decision.py
  - evaluate_investment_opportunity, generate_decision_report
  - validate_decision_criteria, execute_investment_decision

- tools/tools_risk.py
  - assess_portfolio_risk, calculate_risk_metrics, generate_risk_report
  - risk_dynamic_position_sizing, risk_stop_loss_levels, risk_portfolio_metrics

- tools/tools_subnet_registry_db.py
  - upsert_subnet_rows
  - get_subnet_registry, get_subnet_by_netuid, get_subnet_name_map
  - refresh_subnet_registry_from_live

- tools/tools_database.py
  - execute_sql_query, get_table_schema, backup_database

- tools/tools_ohlc_db.py
  - ohlc_upsert_rows, ohlc_create_schema, ohlc_query

- tools/tools_orchestrator.py (delegation + workflows + file helpers)
  - list_available_agents, get_agent_capabilities, list_workflow_templates
  - execute_agent_command
  - create_workflow_state_enhanced, execute_workflow_step_enhanced, get_workflow_status_enhanced
  - get_workflow_progress_stream, format_output_for_frontend
  - list_active_workflows
  - explore_directory, find_files_by_pattern, check_file_exists

- tools/tools_file_resolver.py
  - discover_available_files, smart_file_selector, resolve_file_reference

- tools/tools_timeparse.py
  - parse_time_window

- tools/tools_alerts.py, tools/tools_retry_manager.py, tools/tools_api_rate_manager.py
  - Alerts ingest/formatting, retry management, and API rate metrics

Backend API Routes (current and referenced)

- Health/Status
  - GET /api/health → overall health
  - GET /api/health/checklist → detailed checks
  - GET /api/status → system status aggregate

- Orchestrator
  - GET /api/orchestrator/templates → list workflow templates
  - GET /api/orchestrator/agents → list available agents/capabilities
  - POST /api/orchestrator/workflow/create → initialize workflow
  - POST /api/orchestrator/workflow/execute-step → run step by number
  - GET /api/orchestrator/workflow/{workflow_id}/status → current status
  - POST /api/orchestrator/agent/execute → call an agent command
  - POST /api/chat → general chat endpoint (used by UI quick actions)

- Services: OHLC and Discord
  - POST /api/services/ohlc-minute/run-now
  - POST /api/services/ohlc/backfill
  - GET  /api/services/ohlc/backfill/presets
  - POST /api/services/discord/send-file

- Alerts/Insights/Leaderboard (as referenced in UI code)
  - GET  /api/alerts/recent (or similar) → recent alerts
  - GET  /api/alerts/tiers/snapshot → alert tiers snapshot
  - POST /api/alerts/tiers/promote
  - POST /api/alerts/tiers/demote
  - POST /api/alerts/tiers/remove
  - GET  /api/validators/recent → recent validator stats
  - POST /api/validators/snapshot → create snapshot
  - GET  /api/leaderboard → strategy/performance leaderboard

Front‑end Integration (React)

- Use a centralized API client (e.g., react_ui/src/services/orchestratorApi.js) that exposes:
  - getSystemStatus(), getRiskConfig(), executeWorkflow(), executeAgentCommand(), runAnomalyNow(), etc.
  - WebSocket (optional) for real‑time workflow progress.
- Components call orchestratorApi only; no ad‑hoc fetches.
- Surface more tools via UI by mapping buttons/inputs to agent/execute payloads.

Discord Integration

- Use POST /api/services/discord/send-file (via tools_services_client.discord_send_file_tool) to send artifacts from data/ to Discord.
- Alerts pipeline can publish summaries formatted for Discord embeds.

CLI

- Unified agent CLI (agents/unified_bittensor_agent.py):
  - Type tools to list capabilities and bound tools
  - Natural language OHLC handling (sync/async messages)
- Orchestrator CLI (agents/orchestrator_agent.py):
  - tools to list orchestrator tools (toggle extras via ORCHESTRATOR_INCLUDE_EXTRA_TOOLS=1)

Key Environment Variables

- BACKEND_BASE_URL: base URL for service tools (default http://127.0.0.1:5001)
- GENERIC_DB_PATH: path to generic/system SQLite DB (e.g., data/system.db)
- ORCHESTRATOR_INCLUDE_EXTRA_TOOLS: include more orchestrator tools when true
- MOCK_STAKE_EXEC: enables test‑friendly strategy fallback behavior
- APP_ENV: environment mode (development/production)

Inclusion Checklist (for a new project)

- Agents to include
  - Unified agent (single entrypoint) or Orchestrator + specialized agents
- Core tools
  - Data collection (subnets/TAO/OHLC), staking, strategy/decision/risk, DB, utilities
- Services + API routes
  - Health/status, orchestrator (templates/agents/workflows/execute), services (OHLC/Discord), alerts/leaderboard/validators
- UI
  - Central API client; components for status, alerts, validators, strategies
- Discord
  - Route for file send; optional alert publisher
- Data stores
  - SQLite DB paths, OHLC tables, CSV export directories
- Logging & security
  - Structured logs, rotated; strict input validation; no secrets in logs

Notes for Porting

- Favor LangChain tool wrappers (@tool) for agent bindings; keep business logic in plain functions.
- Validate tool schemas early (convert_to_openai_tool) and log skips.
- For long‑running ops, expose server routes and call them from tools (services_client); return task IDs for UI.
- Maintain consistent, structured returns from tools: {success: bool, ...}.

