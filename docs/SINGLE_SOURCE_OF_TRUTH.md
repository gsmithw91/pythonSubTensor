# System Catalog (Single Source of Truth)

Authoritative overview of the automated trading stack: architecture, agents, tools, services, routes, Discord, React, and data artifacts. Use this doc to navigate, test, and extend the system.

## TL;DR
- Auto‑Trader supports multiple instances (dry/paper/live), receipts + PnL, insights, and WS live updates.
- Control via REST, Discord DM commands, and the React panel.
- Key docs:
  - docs/AUTOMATED_ARBITRAGE_QUICK_START.md
  - docs/PNL_EXPLANATION.md

---

## Architecture & Directories
- server/ — Flask API + Socket.IO
- services/ — Background services and orchestration logic
  - execution/ — auto‑trader, rebalancer, retry
  - monitoring/ — ohlc minute, spikes, anomaly
  - alerts/ — routers, strategy alerts, tiers
  - core/ — generic DB service
  - data/ — OHLC DB service, snapshot, subnet docs
  - discord/ — enhanced bot + DM commands
- tools/ — Agent tools (returns, stake, ohlc DB, orchestrator, etc.)
- react_ui/ — React frontend (Services Dashboard + panels)
- docs/ — Documentation (this file, quick starts, PnL)
- tests/ — Pytest

Data files
- data/market_data.db — OHLC + service tables
- data/system.db (default) — generic DB (service configs, etc.)
- data/servicesnapshots — runtime snapshots

---

## Core Services (from services/service_registry.py)
- alerts
  - price_alert_service — price‑based alerting
  - all_subnets_alert_service — full subnet alerting
  - portfolio_risk_alert_service — risk monitors
  - rebalance_alert_service — rebalance opportunities
  - five_minute_alert_service — 5m alert cadence
  - multi_timeframe_alert_manager — multi‑TF coordination
  - strategy_alert_handler — strategy‑linked alerts
  - alert_tier_manager — escalation tiers
  - alerts_router_service — routes alerts to Discord/Slack/Email
- discord
  - discord_bot_service_enhanced — bot + cogs
- notify
  - email_notifier, slack_notifier
- core
  - generic_db_service — SQLite helper
- data
  - ohlc_db_service — OHLC DB utils
  - price_snapshot_service — metrics snapshots
  - subnet_docs_service — docs discovery
- monitoring
  - ohlc_minute_service — minute OHLC cycles
  - minute_spike_service — spike collector
  - anomaly_detector_service — anomaly detection
- execution
  - automated_trading_service — per‑instance trader (used by manager)
  - rebalance_execution_service — portfolio rebalancer
  - retry_processor — retries
- testing
  - paper_trading_service — paper trading API

---

## Auto‑Trader: Manager & Service
- Manager (services/execution/automated_trader_manager.py)
  - Multi‑instance registry & persistence (DB)
  - Events → auto_trader_events
  - Receipts → auto_trader_receipts
  - Runtime → auto_trader_runtime
  - PnL (realized/unrealized), Sharpe/DD, WS emits, Discord alerts
- Trader service (services/execution/automated_trading_service.py)
  - execution_mode: dry | live | paper
  - Guardrails: max per cycle, total budget, fees/slippage
  - Risk: live_enabled flag (safety), auto_duration_hours
  - Strategies: arbitrage, rebalance, balanced/momentum/contrarian via strategy tools

Key data tables
- auto_trader_events (id, service_id, ts, level, kind, message, payload)
- auto_trader_receipts (id, service_id, ts, mode, side, netuid, amount_tao, price_close, fee_bps, slippage_bps, strategy)
- auto_trader_runtime (service_id, budget_spent, last_cycle, live_enabled, auto_duration_end_ts)

---

## REST API (Auto‑Trader Manager)
Base: `/api/auto-trader`

Instances
- GET `/instances`
- POST `/instances` {service_id, config}
- POST `/instances/propose-from-text` {text}
- GET `/instances/<id>/status`
- POST `/instances/<id>/(start|stop|run-now)`
- GET/POST `/instances/<id>/config`

Events & Receipts & Returns
- GET `/instances/<id>/events?limit=50`
- GET `/instances/<id>/receipts?limit=100`
- GET `/instances/<id>/returns` (basic cycle/action counts)
- GET `/instances/<id>/returns-detailed?mode=realized|unrealized` (FIFO PnL)
- GET `/instances/<id>/returns/export?format=csv|png[&type=bar|equity]`

Insights & Performance & Leaderboard
- GET `/instances/<id>/insight`
- GET `/instances/<id>/performance?timeframe=24h&interval=1h`
- GET `/leaderboard?timeframe=24h&interval=1h`
- GET `/strategies/presets` (balanced/momentum/contrarian from DB context)

Related services routes
- POST `/api/services/ohlc_minute_service/run-now`
- POST `/api/services/ohlc/backfill`
- GET `/api/services/ohlc/backfill/presets`

---

## Discord Commands
- Auto‑Trader (service‑oriented):
  - `/auto_trader_status`, `/auto_trader_start`, `/auto_trader_stop`, `/auto_trader_run_now`
- Auto‑Trader Manager (DM‑only):
  - `/auto_list`, `/auto_create`, `/auto_select`, `/auto_status`, `/auto_start`, `/auto_stop`, `/auto_run`, `/auto_config`
  - Insight/Reason: `/auto_reason`, `/auto_insight`
  - NL proposal: `/auto_propose` (returns proposed config card)

Notifications
- AlertsRouter posts receipts summaries to the alert channel with CSV/PNG links.

---

## React (Services Dashboard)
- Component: `react_ui/src/components/services/ServicesDashboard.jsx`
  - “Automated Trading” panel injected under dashboard
- Component: `react_ui/src/components/services/AutoTraderPanel.jsx`
  - Lists instances; select → status, events, returns (WS updates)
  - Create + Update config (strategies, interval, max per cycle, live_enabled, auto_duration_hours)
  - “Run Now”, “Start”, “Stop”, “Insight”
  - Next: performance mini‑chart and CSV/PNG downloads (exports implemented server‑side)

WebSocket
- Channel: `auto_trader:<service_id>`
- Events: `auto_trader_event`, `auto_trader_receipts`

---

## Agents & Tools (selected)
- Orchestrator Agent
  - `tools/tools_orchestrator.py` → `execute_agent_command` (routes to analysis/strategy/decision/stake/etc.)
- Analysis Agent
  - Generates insights; supports `summarize_payload` and can propose auto‑trader configs
- Strategy Agent / Strategy Tools
  - `tools/tools_strategy.py` → `generate_investment_strategy` (balanced/momentum/contrarian, etc.)
  - Uses returns/risk/ML features to build allocations + reasoning
- Decision Tools
  - `tools/tools_decision.py` → convert strategy → staking actions; feasibility validation
- Stake Tools
  - `tools/tools_stake_enhanced.py` → portfolio status, batch operations (add/remove)
- Returns Tools
  - `tools/tools_returns_quick.py` → quick returns summary by timeframe
- OHLC DB Tools
  - `tools/tools_ohlc_db.py` → query/import OHLC to SQLite
- OHLC Service Client
  - `tools/tools_services_client.py` → run/batch backfills, list presets; Discord send message/file
- Paper Trading Agent/Tools
  - `agents/paper_trading_agent.py`, `tools/tools_paper_trading_client.py`

(Also present in repo: rebalance agent, data loader, subnet data tools, etc.)

---

## Data & PnL
- See docs/PNL_EXPLANATION.md for realized/unrealized PnL model and receipts format.
- Realized (FIFO) and unrealized PnL available via REST and exportable as CSV/PNG.

---

## Workflows
- Arbitrage quick start: docs/AUTOMATED_ARBITRAGE_QUICK_START.md
- Balanced/momentum run:
  1) Create with strategies [balanced,momentum], dry‑run
  2) Run one cycle → Insight for reasoning
  3) Flip to live with live_enabled + wallet_name; set budget_tao + per‑cycle cap
- 24h run:
  - Set `auto_duration_hours: 24`; the instance will auto‑stop

---

## Environment Reference (selected)
- Generic DB: `GENERIC_DB_PATH` (default data/system.db)
- OHLC DB: `OHLC_DB_PATH` (default data/market_data.db)
- Auto‑Trader (service defaults)
  - `AUTO_TRADER_INTERVAL_SECONDS`, `AUTO_TRADER_DEFAULT_STRATEGIES`, `AUTO_TRADER_DRY_RUN`, `AUTO_TRADER_MAX_TAO_PER_CYCLE`
  - Extended: `AUTO_TRADER_EXECUTION_MODE`, `AUTO_TRADER_WALLET_NAME`, `AUTO_TRADER_PAPER_USER_ID`, `AUTO_TRADER_BUDGET_TAO`, `AUTO_TRADER_FEE_BPS`, `AUTO_TRADER_SLIPPAGE_BPS`, `AUTO_TRADER_LIVE_ENABLED`, `AUTO_TRADER_AUTO_DURATION_HOURS`
- Discord
  - `DISCORD_BOT_TOKEN`, `DISCORD_CHANNEL_ID` (or `DISCORD_ALERTS_CHANNEL_ID`), optional allowlists

---

## Testing & Validation Tips
- Use `/api/auto-trader/instances` to confirm instance creation
- Trigger `/run-now` then read `/events` and `/receipts`
- Use `/returns-detailed` and exports for PnL reports
- Leaderboard/performance routes accept timeframe/interval (24h/1h recommended)
- If metrics return `no_ohlc`, re‑run after a minute (auto‑backfill + retry) or call backfill presets

---

## Next Steps (Roadmap)
- Discord: upload CSV/PNG attachments directly for each receipt alert
- React: performance chart + downloads; history view of receipts
- Leaderboard: live vs paper splits, show wallet details
- Orchestrator text flow: DM “Create/Adjust” buttons and React modal
