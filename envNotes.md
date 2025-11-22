
  Discord

  - ENABLE_DISCORD_BOT (default 1): Starts Discord bot if a token is present. Adjust: set 0/1 and restart. server/bootstrap/services.py:131
  - DISCORD_CHANNEL_ID: Fallback channel for general bot messages and alerts when a specific alerts channel isn’t set. Adjust: update ID and restart.
  - DISCORD_ALERTS_CHANNEL_ID: Primary alerts channel used by alert/rebalance/price snapshot services. Adjust: update ID and restart. server/bootstrap/services.py:371, 393, 439
  - DISCORD_PAPER_TRADING_CHANNEL_ID: Locks paper-trading slash commands to a specific channel. Adjust: update ID and restart. services/discord/discord_bot_service_enhanced.py:541
  - ANOMALY_PORTFOLIO_ONLY (default 0): If 1, anomaly detector only examines your portfolio subnets. services/monitoring/anomaly_detector_service.py:34
  - DISCORD_ANOMALY_PORTFOLIO_CHANNEL_ID, DISCORD_ANOMALY_MARKET_CHANNEL_ID: Channels for anomaly reports by scope. services/monitoring/anomaly_detector_service.py:37, 41
  - ALL_SUBNET_ALERT_PORTFOLIO_ONLY (default 0): If 1, “All Subnets Alert” includes only your staked subnets. services/alerts/all_subnets_alert_service.py:54

  Wallet
  
  - DISCORD_ALLOWED_GUILDS, DISCORD_ALLOWED_CHANNELS, DISCORD_ALLOWED_ROLES: Access control for where the bot will respond. services/discord/discord_bot_service.py
  - DISCORD_ADMIN_ROLE, DISCORD_ADMIN_USER_IDS: Admin gating for sensitive commands. services/discord/discord_bot_service.py
  - DISCORD_LOG_CHANNEL_ID, DISCORD_ALERT_DM_USER_ID: Optional logging and DM alerts. services/discord/discord_bot_service.py
  - DISCORD_SENSITIVE_DM_ONLY (default 1): Restrict sensitive outputs to DMs. services/discord/discord_bot_service.py
  - COMMAND_RATE_LIMIT_SECONDS (default 2): Global per-user command rate limit. services/discord/discord_bot_service.py
  - DISCORD_CHAT_TIMEOUT_SECONDS (fallback ORCHESTRATOR_CHAT_TIMEOUT_SECONDS): Chat relay timeout. services/discord/discord_bot_service.py
  - DISCORD_SESSION_PATH (default data/bot_sessions.json): Persist chat sessions. services/discord/discord_bot_service.py
  - DISCORD_INTERIM_STATUS (default 1): Show interim status messages on long ops. services/discord/discord_bot_service.py
  - DISCORD_MAX_ATTACHMENT_BYTES (default 8 MiB): Upload cap for files. services/discord/discord_bot_service.py

  - PORTFOLIO_WALLET_NAME: Optional wallet hint for services (alerts/anomaly). Adjust: set to your coldkey. services/alerts/price_alert_service.py:98
  - COLDKEY_WALLET_NAME: Primary default wallet name across tools and routes. Adjust: set to your wallet and restart. tools/stakeTools.py:28–33
  - TAO_WALLET_PASSWORD, BTCLI_PASSWORD: Optional non-interactive credentials for staking CLI actions. tools/stakeTools.py:51, 75
  - DEFAULT_WALLET_HOTKEY: Optional default hotkey name for staking ops. tools/tools_stake_enhanced.py
  - MAX_CONCURRENT_STAKE_OPS: Cap concurrent btcli operations. tools/tools_stake_enhanced.py
  - STAKE_EXPECT_TIMEOUT, STAKE_CMD_TIMEOUT, STAKE_BALANCE_TIMEOUT, STAKE_STAKE_LIST_TIMEOUT: CLI expect/cmd timeouts. tools/stakeTools.py
  - STAKE_MIN_ALPHA_STEP: Minimum alpha size for removals (e.g., 0.005). tools/tools_stake_enhanced.py

  Environment & Logging

  - APP_ENV (default development): Selects config/environments/*.yaml; env always wins. Set to testing for tests. conftest.py:25
  - LOG_PRESET: quiet|normal|debug; start script applies via API. Adjust live: POST /api/admin/logging/preset. start_backend.sh:244
  - LOG_LEVEL (default INFO): Root log level. Adjust live: POST /api/admin/logging/level. config/logging_config.py:100
  - LOG_FORMAT (console|json): Console log format. Adjust live: POST /api/admin/logging/format. config/logging_config.py:109
  - LOG_MODULE_LEVELS: CSV per-module levels, e.g., discord=WARNING,werkzeug=WARNING. config/logging_config.py:220
  - DISCORD_CONVO_LOG_FILE, DISCORD_CONVO_LOG_LEVEL: Dedicated Discord conversation log. config/logging_config.py:147–176
  - STAKE_EXEC_LOG_FILE, STAKE_EXEC_LOG_LEVEL: Separate log for stake execution traces. config/logging_config.py:181–217
  - LOG_SQLA_ECHO (default 0): Enables SQLAlchemy engine echo when 1. config/logging_config.py:231
  - LOG_FILE (optional): Root log file path when file logging is enabled. config/logging_config.py
  - FRONTEND_ORIGIN (default *): CORS origin for API/socket routes in dev. server/app_factory.py
  - SOCKETIO_ASYNC_MODE (default threading), SOCKETIO_CORS_ORIGINS (default *), SOCKETIO_MESSAGE_QUEUE (optional): Flask‑Socket.IO settings. server/app_factory.py

  How to adjust logging live

  - GET current: curl -s http://127.0.0.1:5001/api/admin/logging/level
  - POST level: curl -X POST -H 'Content-Type: application/json' -d '{"level":"DEBUG"}' http://127.0.0.1:5001/api/admin/logging/level
  - POST preset: curl -X POST -H 'Content-Type: application/json' -d '{"preset":"debug"}' http://127.0.0.1:5001/api/admin/logging/preset

  Base URLs

  - BACKEND_BASE_URL (default http://127.0.0.1:5001): Tooling and Discord bot use it to call the API. tools/tools_services_client.py:34
  - FRONTEND_BASE_URL (default http://127.0.0.1:3000): Used by UI/tools documentation and links.

  Database & State Paths

  - GENERIC_DB_PATH (default data/system.db): Primary SQLite for targets, rules, plan history. server/app_enhanced.py:326
  - OHLC_DB_PATH (default data/market_data.db): OHLC storage for market data. server/bootstrap/services.py:155
  - API_RATE_DB_PATH (default data/api_rate_manager.db): API rate-limiter DB. tools/api_rate_manager.py:59
  - WORKFLOW_STATE_DIR (default data/workflows): Orchestrator workflow artifacts. tools/tools_orchestrator.py:1188

  OHLC Collection

  - OHLC_SERVICE_INTERVAL_SECONDS (default 3600), OHLC_SERVICE_HOURS_FROM_END (1), OHLC_SERVICE_RES (1m), OHLC_SERVICE_MAX_SUBNET_ID (128), OHLC_ALIGN_TO_HOUR (1), OHLC_SNAPSHOT_DIR,
    OHLC_STATE_PATH: Control minute OHLC collector. server/bootstrap/services.py:151–176
  - ENABLE_OHLC_MULTI_INTERVAL (default 1): Enables multi-interval scheduler (staked 15m, all 1h). STAKED_INTERVAL_SECONDS (900), STAKED_HOURS_FROM_END (24), ALL_INTERVAL_SECONDS (3600),
    ALL_HOURS_FROM_END (48). server/bootstrap/services.py:188–197

  Price Alerts

  - PRICE_ALERT_INTERVAL_SECONDS (default 900): Service cycle interval. server/bootstrap/services.py:367
  - PRICE_ALERT_TIMEFRAME (default 1h), PRICE_ALERT_RET_RES (15m): Data windows for checks. services/alerts/price_alert_service.py:452–453
  - PRICE_ALERT_CHANGE_PCT: Baseline threshold; subnet-specific targets may override.
  - Severe events: PRICE_ALERT_SEVERE_PCT (10), PRICE_ALERT_SEVERE_BACKFILL_HOURS (2), PRICE_ALERT_SEVERE_BACKFILL_COOLDOWN_S (1800), PRICE_ALERT_SEVERE_BACKFILL_RES (1m),
    PRICE_ALERT_TRIGGER_MINUTE_BACKFILL (1). services/alerts/price_alert_service.py:698–713, 884–900
  - Enrichment: PRICE_ALERT_ENRICH_WITH_ANALYSIS (0), PRICE_ALERT_ANALYSIS_TIMEFRAME (1h), PRICE_ALERT_ANALYSIS_RES (1m). services/alerts/price_alert_service.py:670–677
  - Buy/sell display: PRICE_ALERT_BUY_SIGNAL_PCT, PRICE_ALERT_SELL_SIGNAL_PCT (both default ~3). services/alerts/price_alert_service.py:503–504
  - PRICE_ALERT_TRADE_ALERTS (default 1): Enable per‑cycle trade alert messages (budgeted). services/alerts/price_alert_service.py
  - Channel selection favors DISCORD_ALERTS_CHANNEL_ID over DISCORD_CHANNEL_ID. server/bootstrap/services.py:371

  Alert System & Budgets

  - ALERTS_DB_ENABLE (default 1): Persist alerts to DB/log. services/alerts/price_alert_service.py:721
  - ALERT_TOP_ALERTS_PER_CYCLE (default 3): Limit per cycle. services/alerts/price_alert_service.py:731
  - ALERT_ACTION_DEFAULT_BUDGET_TAO (default 0.5): Default TAO budget for alert-driven actions. services/alerts/price_alert_service.py:734
  - ALERT_TIERS_ENABLED (default 1): Tiered alert manager. services/alerts/alert_tier_manager.py:110
  - ALERT_REACTIVE_ENABLE (default 1): Enables reactive alert actions where supported. services/alerts/strategy_alert_handler.py:187

  Profit Targets

  - PROFIT_TAKE_PCT (default 10), REENTRY_PULLBACK_PCT (5): Global targets; per-subnet targets in DB override.

  Rebalance Services

  - ENABLE_REBALANCE_EXECUTION_SERVICE (default 0): Starts performance/draft rebalancing service. server/bootstrap/services.py:454–462
  - REBALANCE_EXECUTION_INTERVAL_SECONDS (1800), REBALANCE_DEFAULT_STRATEGY (moderate): Service loop cadence and default strategy. server/bootstrap/services.py:456
  - REBALANCE_DRIFT_THRESHOLD_PCT, REBALANCE_MIN_TRADE_TAO: Drift sensitivity and minimum trade size. services/execution/rebalance_execution_service.py
  - REBALANCE_EXECUTE_AUTO (default 0), REBALANCE_DRY_RUN (default 1): Control auto‑execution vs plan‑only. services/execution/rebalance_execution_service.py
  - Run/manual: POST /api/services/rebalance-exec/run-now

  Price Snapshot

  - ENABLE_PRICE_SNAPSHOT_SERVICE (0), PRICE_SNAPSHOT_INTERVAL_SECONDS (900), PRICE_SNAPSHOT_DISCORD_NOTIFY (0): Periodic price snapshots and optional notifications. server/bootstrap/
    services.py:337–340

  Portfolio Risk Monitoring

  - ENABLE_PORTFOLIO_RISK_ALERT_SERVICE (0), PORTFOLIO_RISK_ALERT_INTERVAL_SECONDS (3600), PORTFOLIO_RISK_EXPOSURE_CAP_PCT (50): Exposure alerts. server/bootstrap/services.py:411–415

  Rebalance Alerts

  - ENABLE_REBALANCE_ALERT_SERVICE (0), REBALANCE_ALERT_INTERVAL_SECONDS (1800): Rebalance alert cadence. server/bootstrap/services.py:436–439

  Portfolio Guards

  - GUARD_MIN_FREE_TAO (default 0.0–0.1 typical): Minimum free TAO to maintain. services/alerts/strategy_alert_handler.py:417
  - GUARD_DRAWDOWN_WARN_PCT (default 10.0): Warn on portfolio drawdown beyond this threshold. services/alerts/strategy_alert_handler.py:418

  Auto-Rebalance Hooks

  - AUTO_REBALANCE_ENABLE (default 0): Enables auto-rebalance after executions. services/alerts/strategy_alert_handler.py:419
  - AUTO_REBALANCE_DELAY_SECONDS (default 300): Delay before auto-rebalance. services/discord/discord_bot_service_enhanced.py:2171

  Testing & Dev

  - MOCK_STAKE_EXEC (default 0, tests set 1): Enables safe mock stake execution/fallback behavior. tools/stakeTools.py:448

  MCP (Model Context Protocol)

  - MCP_AGENT_MODEL (default llama3.2), MCP_GATEWAY_URL (default http://127.0.0.1:8010/sse): Model and gateway. tools/tools_orchestrator.py:3402, 3406

  Orchestrator

  - ORCHESTRATOR_INCLUDE_EXTRA_TOOLS (default 1): Enable extra tools in agent. agents/orchestrator_agent.py:277
  - ORCHESTRATOR_CONTEXT_BUDGET_CHARS (default 4000): Planning/context budget. tools/tools_orchestrator.py:1996
  - ORCHESTRATOR_COMPACT (default 0): Compact prompt formatting for some agents. tools/agent_template_loader.py:509
  - ORCHESTRATOR_CHAT_TIMEOUT_SECONDS (typical 120–1200 depending on component): End-to-end chat/action timeout. server/app_enhanced.py:1573
  - OLLAMA_MODEL (default gpt-oss:20b), OLLAMA_BASE_URL or OLLAMA_HOST (optional): Local LLM overrides for agents. config/config.py

  Stake Operation Limits

  - MAX_PREPARED_OPS (default 0): Cap on batch staking ops prepared. tools/tools_orchestrator.py:2692
  - MIN_OP_TAO (default 0.001): Minimum op amount to avoid dust. tools/tools_orchestrator.py:2714

  Data Loader

  - DATA_LOADER_DEFAULT_ANALYSIS_READY (default 0): When set, combined outputs are flagged analysis-ready. tools/tools_dataloader.py:173

  TaoStats API

  - TAOSTATS_API_KEY (preferred) or TAOSTATS_AUTH (legacy): Auth token for Taostats API.
  - TAOSTATS_HEADER_NAME (default Authorization), TAOSTATS_API_SCHEME (optional Bearer or tao-): Header wiring. config/config.py:183–205

  Automated Trader

  - ENABLE_AUTOMATED_TRADER_SERVICE (0): Start the auto-trader service. server/bootstrap/services.py:468
  - Core: AUTO_TRADER_INTERVAL_SECONDS (300), AUTO_TRADER_DEFAULT_STRATEGIES (balanced,momentum), AUTO_TRADER_DRY_RUN (1), AUTO_TRADER_MAX_TAO_PER_CYCLE (0.25)
  - Exec: AUTO_TRADER_EXECUTION_MODE (dry|live), AUTO_TRADER_LIVE_ENABLED (0/1), AUTO_TRADER_USE_AGENT (0/1), AUTO_TRADER_MIN_TAO_PER_TRADE, AUTO_TRADER_FEE_BPS, AUTO_TRADER_SLIPPAGE_BPS, AUTO_TRADER_PAPER_USER_ID
  - Budget: AUTO_TRADER_BUDGET_TAO, AUTO_TRADER_FEE_BUFFER_TAO (headroom to avoid 100% exposure)
  - Scope: AUTO_TRADER_ARBITRAGE_SCOPE (portfolio|hybrid|all), AUTO_TRADER_ARBITRAGE_TOP_N
  - Behavior: AUTO_TRADER_SELL_TO_FUND_ENABLE, AUTO_TRADER_SELL_TO_FUND_MAX_FRAC, AUTO_TRADER_SELL_TO_FUND_MIN_ALPHA, AUTO_TRADER_VALIDATE_BEFORE_EXECUTION, AUTO_TRADER_AUTO_DURATION_HOURS
  - Identifiers: AUTO_TRADER_SERVICE_ID, AUTO_TRADER_WALLET_NAME
  - Fine risk tolerances used by staking ops: RISK_EXPOSURE_TOL_PCT (0.0001), RISK_CASH_TOL_TAO (0.000001). services/execution/automated_trading_service.py:63–111, 130












Suggestion

 Great question. Here are the defaults I recommend enabling (and a few to dial back) for a safe, useful setup. I’ve grouped them by usage profile so you can choose what matches your intent.

  Safe Baseline (Dev/Test)

  - APP_ENV=development — Uses local YAML and .env overrides; friendliest logs/runtime.
  - LOG_PRESET=normal and LOG_LEVEL=INFO — Balanced logging. Use debug only while diagnosing.
  - ALERTS_DB_ENABLE=1 — Persist alerts for review/triage.
  - ENABLE_OHLC_MULTI_INTERVAL=1 — Keeps OHLC fresh (15m staked, 1h all).
  - PRICE_ALERT_INTERVAL_SECONDS=900 — Good default cadence; fast enough without spamming.
  - PRICE_ALERT_CHANGE_PCT=5 — Reduce noise vs. 3. Keep buy/sell signal thresholds at 3% (they’re just display hints).
  - ENABLE_PRICE_SNAPSHOT_SERVICE=1, PRICE_SNAPSHOT_INTERVAL_SECONDS=900, PRICE_SNAPSHOT_DISCORD_NOTIFY=0 — Snapshots on; discord notify off unless you want chatter.
  - ENABLE_REBALANCE_EXECUTION_SERVICE=1 — On for planning; keep auto‑exec off (default). Use the API to plan/confirm.
  - GUARD_MIN_FREE_TAO=0.1, GUARD_DRAWDOWN_WARN_PCT=10.0 — Keep a cash buffer and warn on drawdowns.
  - MAX_PREPARED_OPS=10, MIN_OP_TAO=0.001 — Prevent huge batches; avoid dust ops.
  - ORCHESTRATOR_INCLUDE_EXTRA_TOOLS=1 — Helpful during dev.
  - Discord: enable only if you actually use it
      - ENABLE_DISCORD_BOT=0 unless you’ve set a token and channels.
      - If enabling: set DISCORD_ALERTS_CHANNEL_ID and DISCORD_PAPER_TRADING_CHANNEL_ID to your channels.
  - Auto‑Trader: keep off or dry-run in dev
      - ENABLE_AUTOMATED_TRADER_SERVICE=1, AUTO_TRADER_DRY_RUN=1, AUTO_TRADER_EXECUTION_MODE=dry, AUTO_TRADER_LIVE_ENABLED=0
  - Taostats (recommended)
      - TAOSTATS_API_KEY=<your key> — Improves data reliability and rate limits.

  Paper/Staging (Discord + Human-in-the-loop)

  - All safe-baseline items, plus:
  - ENABLE_DISCORD_BOT=1 — With valid token.
  - DISCORD_PAPER_TRADING_CHANNEL_ID=<id> — Lock paper commands to a single channel.
  - PRICE_SNAPSHOT_DISCORD_NOTIFY=1 — Publish snapshots to Discord.
  - ENABLE_REBALANCE_ALERT_SERVICE=1, REBALANCE_ALERT_INTERVAL_SECONDS=1800 — Useful heads-up without being noisy.
  - ALL_SUBNET_ALERT_PORTFOLIO_ONLY=1 — Keep “All Subnets” alert scoped to your portfolio.
  - Auto‑Trader stays dry-run in staging.

  Live (only when you’re ready)

  - Start here from “Paper/Staging”, then explicitly flip these:
  - Auto‑Trader (intentional):
      - AUTO_TRADER_LIVE_ENABLED=1, AUTO_TRADER_DRY_RUN=0, AUTO_TRADER_EXECUTION_MODE=live
      - Set budgets carefully: AUTO_TRADER_BUDGET_TAO, AUTO_TRADER_MAX_TAO_PER_CYCLE, AUTO_TRADER_MIN_TAO_PER_TRADE
      - Add AUTO_TRADER_FEE_BUFFER_TAO (e.g., 0.00002) to avoid 100% exposure/fees edge cases.
  - Rebalance Execution Service:
      - Keep auto-exec off unless you specifically want fully automated drift rebalancing:
          - Only set REBALANCE_EXECUTE_AUTO=1 if you have your rule in DB and want unattended execution. Otherwise, use POST /api/rebalance/plan + /api/rebalance/execute to confirm actions
            first.

  Notes and minor tweaks

  - If you want richer alert messages, set PRICE_ALERT_ENRICH_WITH_ANALYSIS=1 (slightly more work per cycle).
  - If Discord noise is high, keep LOG_MODULE_LEVELS with discord libs at WARNING and consider raising PRICE_ALERT_CHANGE_PCT to 6–7.
  - For rebalancing, defaults are safe: the service plans by default; it does not auto‑execute unless you enable rules/flags.

  Quick apply

  - Edit .env, then restart the backend: APP_ENV=development ./start_backend.sh
  - Logging can be changed live:
      - Set preset: curl -X POST http://127.0.0.1:5001/api/admin/logging/preset -H 'Content-Type: application/json' -d '{"preset":"normal"}'
      - Set level: curl -X POST http://127.0.0.1:5001/api/admin/logging/level -H 'Content-Type: application/json' -d '{"level":"INFO"}'

  Recommended default .env (safe baseline)

  Paste the following into your .env and then selectively enable services. Secrets are placeholders; fill with your values.

  ```env
  # Core
  APP_ENV=development
  FLASK_SECRET_KEY=change-me
  FRONTEND_ORIGIN=*

  # Wallet / staking
  COLDKEY_WALLET_NAME=STSCryptoVid
  HOTKEY_WALLET_NAME=
  BTCLI_PASSWORD=

  # Agents / LLM (optional)
  OPENAI_API_KEY=
  GEMINI_API_KEY=

  # Discord (optional)
  DISCORD_TOKEN=
  DISCORD_ALERTS_CHANNEL_ID=
  DISCORD_CHANNEL_ID=

  # Data (optional)
  TAOSTATS_API_KEY=

  # Automated Trader (safe defaults)
  AUTO_TRADER_DEFAULT_STRATEGIES=arbitrage
  AUTO_TRADER_INTERVAL_SECONDS=60
  AUTO_TRADER_DRY_RUN=1
  AUTO_TRADER_EXECUTION_MODE=dry
  AUTO_TRADER_LIVE_ENABLED=0
  AUTO_TRADER_WALLET_NAME=STSCryptoVid
  AUTO_TRADER_MAX_TAO_PER_CYCLE=0.05
  AUTO_TRADER_MIN_TAO_PER_TRADE=0.02
  AUTO_TRADER_USE_AGENT=0
  AUTO_TRADER_ARBITRAGE_SCOPE=hybrid
  AUTO_TRADER_ARBITRAGE_TOP_N=30
  AUTO_TRADER_FEE_BUFFER_TAO=0.0004
  AUTO_TRADER_VALIDATE_BEFORE_EXECUTION=1
  AUTO_TRADER_SERVICE_ID=007

  # Risk tolerances
  RISK_EXPOSURE_TOL_PCT=0.0001
  RISK_CASH_TOL_TAO=0.000001

  # Logging (can be changed live via API)
  LOG_PRESET=normal
  LOG_LEVEL=INFO
  LOG_FORMAT=console

  # Socket.IO
  SOCKETIO_ASYNC_MODE=threading
  SOCKETIO_CORS_ORIGINS=*
  ```

  Want me to generate a minimal .env for your current setup (safe-baseline or staging) and apply the changes?

No how can i save my progress and resume this codex later?



To continue this session, run codex resume 0199d5fb-db4d-7c23-9f52-f0ddceedd689

