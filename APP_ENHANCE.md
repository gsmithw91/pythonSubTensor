> Refactor Summary

  - Goals
      - Reduce server/app_enhanced.py size and cognitive load.
      - Modularize routes, sockets, and services for easier editing and LLM context.
      - Enable runtime logging controls to reduce noise without restarts.
      - Keep all public endpoints and behavior unchanged.
      - Keep all public endpoints and behavior unchanged.
  -
  Key Changes
      - App factory: server/app_factory.py builds the app, registers blueprints, and configures Socket.IO.
      - Service hub: server/service_hub.py holds live service references to avoid circular imports.
      - Bootstrap services: server/bootstrap/services.py starts and registers all background services (Discord, OHLC, Minute Spike, Alerts Router, Anomaly, GenericDB, SubnetDocs, Price
  Snapshot loop, Price/AllSubnets/PortfolioRisk/Rebalance Alerts, Rebalance Exec, Subnet Registry refresher).
      - Socket.IO extraction: server/sockets/events.py registers connect/disconnect, workflow progress streaming.
      - Logging runtime control:
      - Endpoints: /api/admin/logging/level (GET/POST), /api/admin/logging/modules (POST), /api/admin/logging/format (POST).
      - Logging config: update_root_level, update_module_levels, set_console_format, get_current_logging_config.
  - Health/metrics hardening: prefer injected globals before hub; merge cycles from stats for accuracy; keeps tests deterministic.
  - Route blueprints migrated:
      - Health: server/routes/health.py
      - Alerts: server/routes/alerts.py
      - Trading Advisor: server/routes/trading_advisor.py
      - Orchestrator: server/routes/orchestrator.py
      - Knowledge: server/routes/knowledge.py
      - Portfolio: server/routes/portfolio.py
      - Risk: server/routes/risk.py
  -
  Slim wrapper: server/app_enhanced.py now delegates to app_factory (create_app + create_socketio); startup banners and run() preserved.
  -
  Tests
      - Added: tests/test_logging_admin.py, tests/test_health_endpoints.py, tests/test_orchestrator_blueprint.py.
      - Suite result: 125 passed, 18 skipped, 0 failed (warnings are third‑party noise).
      - Health and metrics tests now observe correct service identity and immediate cycle increments.

  What’s Left To Do

  - Remaining Route Migrations
      - Subnets (assets + docs + registry + previews)
      - /api/assets/subnets/check
      - /api/subnets/docs/* (recent, details, refresh, content, missing, discover, crawler/status)
      - /api/subnets/registry/* (registry, name-map, by netuid, refresh)
      - Previews/batch: /api/subnets/ohlc/preview, /history/preview, /live/preview, /ohlc/batch_last_hours (POST), /history/batch (POST)
      - Blueprint target: server/routes/subnets.py
  - Services status + actions (consolidate)
      - Status endpoints for ohlc-minute, minute-spike, anomaly, price-alert, five-minute-alert, all-subnet-alert, rebalance-exec, portfolio-risk (status/config), discord-bot
      - Actions: anomaly/run-now, all-subnet-alert/run-now, minute-spike/run-now, price-alert/run-now, five-minute-alert/run-now, rebalance-exec/run-now, ohlc-minute/run-now, ohlc/backfill(+
  preset/presets)
      - Alerts tiers: snapshot/promote/promote-batch/demote/remove
      - Alerts rules: rules (GET/POST), rules/<id> (PATCH/DELETE), alerts/recent, anomalies/recent
      - Blueprint target: server/routes/services.py
  - Backtests + Agents + Validators
      - Backtests: /api/backtests/* (run/run-async/jobs/recent/detail)
      - Agents: /api/agents
      - Validators: /api/validators/* (snapshot/recent)
      - Blueprint targets: server/routes/backtests.py, server/routes/agents.py, server/routes/validators.py
  - Config + Status + Returns
      - /api/status, /api/config, /api/config/status (move), /api/returns/summary
      - Blueprint target: server/routes/config_status.py
  - DB + Registry helpers
      - DB: /api/db/* (tables/describe/query/create/upsert/insert/create-index)
      - Registry: /api/services/* (registry/status/category/startup-order/info/dependencies)
      - Alerts log: /api/alerts/log*, /indexes (POST), /export (GET)
      - Blueprint targets: server/routes/db_api.py, server/routes/registry.py, server/routes/alerts_log.py
  - Data utilities + Chat
      - Data: /api/data/* (folder-contents/file-info/download)
      - Discord utils: /api/services/discord/send-file (POST)
      - Chat: /api/chat (POST), /api/chat/status/<session_id> (GET)
      - Blueprint targets: server/routes/data.py, server/routes/discord_utils.py, server/routes/chat.py

  - Security/Operations (optional but recommended)
      - Add bearer-token guard for admin logging endpoints using LOG_ADMIN_TOKEN.
      - Add service control endpoints:
      - POST /api/services/start | /stop | /restart with payload {services: [...]} to selectively (re)launch via bootstrap.
  - Add diagnostics endpoint:
      - GET /api/metrics/detail for a high-signal, consolidated service state (last run, errors, counters).

  Rollout Plan

  - Phase by phase migration
      - Extract a cluster (e.g., Subnets), register blueprint in app_factory, remove original routes from app_enhanced, run pytest, repeat.
  - Validation
      - Keep running: pytest -q and ./start_backend.sh to validate runtime logs and WebSocket connectivity.
      - Smoke test key endpoints:
      - /api/health, /api/metrics
      - /api/docs/knowledge/*, /api/portfolio/*
      - /api/orchestrator/*, /api/trading-advisor/*
  - Docs
      - Update docs/WORKFLOWS.md to reflect new modular locations and the app factory entry point.
      - Add a short README in server/routes/ describing blueprint conventions.

  Current File Map (selected)

  - App creation and wrapper
      - server/app_factory.py (create_app, create_socketio)
      - server/app_enhanced.py (thin run wrapper)
  - Services
      - server/bootstrap/services.py (start_all, registry refresher)
      - server/service_hub.py (shared registry)
  - Sockets
      - server/sockets/events.py (Socket.IO handlers)
  - Blueprints
      - server/routes/admin_logging.py
      - server/routes/health.py
      - server/routes/alerts.py
      - server/routes/trading_advisor.py
      - server/routes/orchestrator.py
      - server/routes/knowledge.py
      - server/routes/portfolio.py
      - server/routes/risk.py
      - [Planned] subnets.py, services.py, backtests.py, agents.py, validators.py, config_status.py, db_api.py, registry.py, alerts_log.py, data.py, discord_utils.py, chat.py

  How To Operate

  - Start backend: ./start_backend.sh (reads .env, runs on :5001)
  - Tune logs at runtime:
      - POST /api/admin/logging/level with {"level":"WARNING"}
      - POST /api/admin/logging/modules with {"levels":{"werkzeug":"ERROR"}}
      - POST /api/admin/logging/format with {"format":"json"} or {"format":"console"}
  - Test: pytest -q (125 passed, 18 skipped currently)
  - WebSocket: ws://localhost:5001 (handlers registered by factory)

  If you want, I can begin with Subnets and Services blueprints next, then continue through the remaining groups until app_enhanced is purely a thin shell.


