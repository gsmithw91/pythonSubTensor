Environment Variables Reference

This document explains the purpose of each environment variable used by the project. Grouped by feature area for clarity.

Backend URLs
- BACKEND_BASE_URL: Base URL for Flask backend (used by scripts/tools).
- FRONTEND_BASE_URL: Base URL for React UI (dev server).
- REACT_APP_BACKEND_BASE_URL: CRA-exposed backend URL; bundled into frontend at build time.
- MCP_GATEWAY_URL: Local MCP gateway endpoint for tools/agents (when enabled).

Discord Bot & Notifications
- ENABLE_DISCORD_BOT: Enable the Discord bot service (1=true, 0=false).
- DISCORD_CLIENT_ID: Bot application client ID (used for commands/registration).
- DISCORD_CREATE_THREADS: Allow bot to create threads for conversations.
- DISCORD_SESSION_PATH: JSON path for persisted bot session state.
- DISCORD_SENSITIVE_DM_ONLY: Restrict sensitive output to DMs if enabled.
- DISCORD_ADMIN_USER_IDS: CSV of Discord user IDs allowed to run admin commands.
- DISCORD_STAKE_WRITE_ADMIN_USER_IDS: CSV of IDs allowed to execute stake-changing commands.
- DISCORD_CHAT_TIMEOUT_SECONDS: Timeout for chat style interactions.
- DISCORD_CHAT_READ_TIMEOUT_BUFFER: Extra time permitted for long operations.
- DISCORD_ALERT_CHANNEL_ID: Default channel ID for general alerts.
- DISCORD_REBALANCE_ALERT_CHANNEL_ID: Channel for rebalance alerts.
- DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID: Channel for "All Subnets" alert output.
- DISCORD_INTERIM_STATUS: Emit in-progress updates (embeds) during long tasks.
- DISCORD_MAX_ATTACHMENT_BYTES: Maximum file attachment size the bot will send.

Rate Limits & Reliability
- COMMAND_RATE_LIMIT_SECONDS: Global per-command throttle to avoid spamming.

Wallet & Models
- COLDKEY_WALLET_NAME: Default coldkey wallet name used by staking tools.
- HOTKEY_WALLET_NAME: Default hotkey name for certain operations.
- OLLAMA_MODEL / OLLAMA_MODEL_SIMPLE / OLLAMA_MODEL_COMPLEX / OLLAMA_VISION_MODEL: Preferred LLM model ids per complexity or vision tasks.

Flask Server
- FLASK_HOST: Interface to bind the Flask server (e.g., 127.0.0.1).
- FLASK_DEBUG: Flask debug flag (do not enable in production environments).

Orchestrator
- ORCHESTRATOR_LOG_LEVEL: Log level for orchestrator components.
- ORCHESTRATOR_CHAT_TIMEOUT_SECONDS: Max time budget for chat-style agent requests.
- ORCHESTRATOR_ALWAYS_RETURN_WORKFLOW_ID: Include workflow_id in responses even for simple calls.
- ORCHESTRATOR_CONTEXT_BUDGET_CHARS: Context length budget for orchestrator planning.

Workflow State
- WORKFLOW_STATE_DIR: Directory to store workflow state JSON artifacts.

Auto Rebalance (legacy triggers)
- AUTO_REBALANCE_ENABLE: Enable post-execution auto-rebalance pipeline hook.
- AUTO_REBALANCE_DELAY_SECONDS: Delay after an execute before running auto-rebalance.
- AUTO_REBALANCE_MIN_DELTA_PCT: Minimum drift to consider for plan.
- AUTO_REBALANCE_EXECUTE: When 1, execute plan automatically (not just dry-run).

OHLC Services
- OHLC_SERVICE_INTERVAL_SECONDS: Interval for the OHLC minute snapshot service.
- OHLC_SERVICE_RES: Resolution string for snapshots (e.g., 1m).
- OHLC_SERVICE_MAX_SUBNET_ID: Upper bound for netuid iterations where applicable.
- OHLC_DB_PATH: Path to market data SQLite database.
- OHLC_SNAPSHOT_DIR: Directory for service snapshots/state.
- OHLC_ALIGN_TO_HOUR: Align cycles to top of hour (1=true).
- OHLC_STATE_PATH: Path to persistent state file for the OHLC service.

Data & Databases
- API_RATE_DB_PATH: Path to API rate limiter DB.
- GENERIC_DB_PATH: Path to the primary system database (alerts, rules, targets, ledger, etc.).
- DATA_HOST_DIR: Host-mapped data directory.
- LOGS_HOST_DIR: Host-mapped logs directory.

Price Alerts
- ENABLE_PRICE_ALERT_SERVICE: Enable/disable price alert background service.
- PRICE_ALERT_INTERVAL_SECONDS: Cycle interval for price alert checks.
- PRICE_ALERT_MIN_CHANGE_PCT: Minimum price change threshold for alert.
- PRICE_ALERT_ENRICH_WITH_ANALYSIS: Add analysis context to alerts if enabled.
- PRICE_ALERT_ANALYSIS_TIMEFRAME: Timeframe used in analysis (e.g., 1h).
- PRICE_ALERT_ANALYSIS_RES: Resolution hint for analysis (e.g., 1m).
- PRICE_ALERT_USE_ALERT_AGENT: Route alert formatting via alert agent when enabled.
- PRICE_ALERT_TRADE_ALERTS: When enabled, include trade-like suggestions.
- PRICE_ALERT_SEVERE_PCT: Threshold for “severe” alerts.
- PRICE_ALERT_SEVERE_BACKFILL_COOLDOWN_S: Cooldown between backfills for severe signals.
- PRICE_ALERT_SEVERE_BACKFILL_HOURS: Hours of data to backfill for severe signals.
- PRICE_ALERT_BUY_SIGNAL_PCT / PRICE_ALERT_SELL_SIGNAL_PCT: Explicit thresholds overriding defaults.
- PRICE_ALERT_TRIGGER_MINUTE_BACKFILL: Trigger 1m backfill when set (1=true).

Minute Spike Collector
- MINUTE_SPIKE_INTERVAL_SECONDS: Interval for hot 1m netuids refresh.
- MINUTE_SPIKE_HOURS_FROM_END: How many hours back to backfill during a cycle.

All Subnets Alert
- ENABLE_ALL_SUBNET_ALERT_SERVICE: Enable/disable the service.
- ALL_SUBNET_ALERT_INTERVAL_SECONDS: Cycle interval.
- ALL_SUBNET_ALERT_TOP_N: Top N movers to include.

Alert Tier Manager
- ALERT_TIERS_ENABLED: Enable tiered alert manager.
- ALERT_ENTRY_15M_RET_PCT / ALERT_ENTRY_5M_RET_PCT / ALERT_ENTRY_1M_RET_PCT: Entry thresholds by timeframe.
- ALERT_MAX_15M_WATCH / ALERT_MAX_5M_WATCH / ALERT_MAX_1M_WATCH: Caps for tracked hot alerts per tier.
- ALERT_DEMOTE_IDLE_WINDOWS: Windows of inactivity before demoting/removing.
- ALERT_MIN_ALERT_INTERVAL_SECONDS: Minimum seconds between alerts per symbol.
- ALERT_TOP_ALERTS_PER_CYCLE: Limit of alerts per cycle.
- ALERT_ACTION_DEFAULT_BUDGET_TAO: Default TAO budget considered for alert-driven actions.

Portfolio Risk Service
- ENABLE_PORTFOLIO_RISK_ALERT_SERVICE: Enable risk monitoring service.
- PORTFOLIO_RISK_INTERVAL_SECONDS: Cycle interval.
- PORTFOLIO_RISK_EXPOSURE_CAP_PCT: Max percent of total balance allowed staked.
- PORTFOLIO_RISK_VAR_CAP_TAO: Max value-at-risk estimate allowed.
- PORTFOLIO_RISK_MAX_WEIGHT_CAP: Cap for any single position weight.
- PORTFOLIO_RISK_COOLDOWN_SECONDS: Cooldown between repeated alerts.
- PORTFOLIO_RISK_ESCALATE_AFTER: Number of cycles before escalation.
- PORTFOLIO_RISK_CHANNELS: Comma-separated channels (e.g., discord,telegram,email).

Subnet Docs Discovery
- SUBNET_DOCS_DISCOVERY_ENABLED: Enable discovery crawler.
- SUBNET_DOCS_DISCOVERY_INTERVAL_SECONDS: Interval for discovery scanning.
- SUBNET_DOCS_DISCOVERY_BATCH: Batch size per discovery cycle.
- SUBNET_DOCS_DISCOVERY_THROTTLE_SECONDS: Throttle between fetches to avoid rate limits.

Anomaly Detector
- ANOMALY_INTERVAL_SECONDS: Background anomaly detection interval.
- ANOMALY_Z_THRESHOLD: Z-score threshold for anomalies.

Backtests
- BACKTEST_MAX_CONCURRENCY: Concurrency cap for backtest operations.

Logging
- LOG_LEVEL: Global log level (e.g., DEBUG, INFO, WARNING).
- LOG_FORMAT: console or json.
- LOG_FILE: Optional JSON log file path; file logging enabled when set.
- LOG_MODULE_LEVELS: Per-module log level overrides (csv key=value list).
- LOG_SQLA_ECHO: Enable SQLAlchemy engine echo (1=true).
- STAKE_EXEC_LOG_FILE: Dedicated stake execution log path (rotating).
- STAKE_EXEC_LOG_LEVEL: Log level for the stake execution handler.

Trading Defaults
- PROFIT_TAKE_PCT: Default take-profit percent used by some workflows.
- REENTRY_PULLBACK_PCT: Default re-entry pullback percent.

Rebalance Alerts
- ENABLE_REBALANCE_ALERT_SERVICE: Enable rebalance alert cycles.
- REBALANCE_ALERT_INTERVAL_SECONDS: Interval for alert checks.

Rebalance Execution Service
- ENABLE_REBALANCE_EXECUTION_SERVICE: Enable scheduled auto-execution of rebalance.
- REBALANCE_EXECUTION_INTERVAL_SECONDS: Execution cycle interval.
- REBALANCE_DRIFT_THRESHOLD_PCT: Default drift threshold when rules are absent.
- REBALANCE_MIN_TRADE_TAO: Advisory minimum trade size; actual enforcement may occur in tools.
- REBALANCE_EXECUTE_AUTO: Default auto-execute when rules absent (1=true).
- REBALANCE_DRY_RUN: Default dry-run when rules absent (1=true).

Miscellaneous
- OHLC_DB_INGEST: Enable ingestion of new OHLC data into DB (1=true).
- TAOSTATS_BASE_URL / TAOSTATS_SUBNET_BASE_URL / TAOSTATS_SUBNET_CHART_URL_TEMPLATE: External URLs for Taostats integration.

Notes
- Many booleans accept 1/true/True as enabled and 0/false/False as disabled.
- Database paths are relative to project root unless set absolute.
- Some defaults are overridden by DB-stored rules (e.g., rebalance rules). When rules exist, service-level environment defaults are ignored.

