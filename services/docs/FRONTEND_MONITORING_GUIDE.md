# Frontend Monitoring & Health/Metrics Integration Guide

This guide documents the backend contracts (endpoints, shapes, services, and metrics) and the related tools that power monitoring. It is intended as the starting point for building the application’s frontend monitoring views and dashboards.

## 1) Overview

- Backend source of truth: `server/app_enhanced.py`
- Health and metrics are standardized across services via a BaseService-style API:
  - `name: str`, `version: str`
  - `status() -> dict`: concise operational state (e.g., `running` flag)
  - `health_check() -> {"status": "ok|degraded|error", "details": {...}}`
  - `get_metrics() -> dict`: numeric counters or key state values
- Documentation for services is updated in:
  - `services/docs/README.md`
  - `services/docs/SERVICE_ARCHITECTURE.md`
  - `services/docs/INDIVIDUAL_SERVICES.md` (now includes Monitoring sections per-service)

## 2) REST Endpoints

- `GET /api/health`
  - Response: `{ success, status, services, env }`
  - `status`: overall status string (`ok|degraded|error`)
  - `services`: map keyed by service id with `{ status, details }`
  - `env`: string (e.g., `development`, `testing`, `production`)

- `GET /api/metrics`
  - Response: `{ success, services }`
  - `services`: map keyed by service id with metrics object (numeric fields)

- `GET /api/health/checklist`
  - Response: `{ success, health: { ok, summary, checks, env } }`
  - `checks`: array of `{ name, ok, enabled, details }`

## 3) Aggregated Services (as they appear in `/api/health` and `/api/metrics`)

Defined in `server/app_enhanced.py` within `_collect_service_health()` and `_collect_service_metrics()`:

- `ohlc_minute` → OHLCMinuteService (monitoring)
- `price_alert` → PriceAlertService (alerts)
- `minute_spike` → MinuteSpikeCollectorService (monitoring)
- `all_subnet_alert` → AllSubnetsAlertService (alerts)
- `portfolio_risk` → PortfolioRiskAlertService (alerts)
- `rebalance_alert` → RebalanceAlertService (alerts)
- `anomaly_detector` → AnomalyDetectorService (monitoring)
- `alerts_router` → AlertsRouterService (alerts routing)
- `rebalance_exec` → RebalanceExecutionService (execution)
- `discord_bot` → DiscordBotService (discord)

Notes:
- If a service instance is `None`, health will be reported as `degraded` with `{ running: false }` in details.
- Optional/background services may be enabled via env flags (see Section 6).

## 4) Per-Service Health Details and Metrics

These are typical fields you can expect in `services[SERVICE_ID]` for `/api/health` and `/api/metrics`.

- `alerts_router` (AlertsRouterService)
  - Health.details: `{ running, cooldown_seconds, per_source_cooldown, quota_limits }`
  - Metrics: `{ sources_tracked }`

- `rebalance_exec` (RebalanceExecutionService)
  - Health.details: `{ running, interval_seconds, stats }`
  - Metrics: `{ cycles, executed_last_cycle }`

- `discord_bot` (DiscordBotService)
  - Health.details: `{ running, ready, guild_count, queue_size, metrics }`
  - Metrics: command/error counters and outbound queue size (implementation-specific)
  - Backward-compatible alias exported: `DiscordBotService = EnhancedDiscordBotService`

- `anomaly_detector` (AnomalyDetectorService)
  - Health.details: service-specific; includes at least `running`
  - Metrics: service-specific numeric counters

- `ohlc_minute` (OHLCMinuteService)
  - Health.details: service-specific; typically includes `running` and `interval`
  - Metrics: service-specific numeric counters

- `price_alert`, `all_subnet_alert`, `portfolio_risk`, `rebalance_alert`
  - Health.details: service-specific; typically include `running`, `interval`
  - Metrics: service-specific counters (e.g., `checks`, `alerts_sent`)

Additional services available (not aggregated by default unless you add them to the collectors):

- `generic_db_service` (GenericDBService)
  - Health.details: `{ db_path, table_count }`
  - Metrics: `{ table_count }`

- `ohlc_db_service` (OHLCDBService)
  - Health.details: `{ db_path, available_intervals }`
  - Metrics: `{ available_intervals_count }`

- `price_snapshot_service` (PriceSnapshotService; optional background loop)
  - Health.details: `{ last_run_ts, last_rows, last_confidence, metrics_file, db_path }`
  - Metrics: `{ last_rows, last_latency_ms, confidence }`
  - Enabled by `ENABLE_PRICE_SNAPSHOT_SERVICE=1`

- `subnet_docs_service` (SubnetDocsService)
  - Health.details: `{ running, last_updated }`
  - Metrics: `{ heartbeat: 1 }`

- `retry_processor` (RetryProcessor)
  - Health.details: `get_status()` payload (running, uptime, pending retries, etc.)
  - Metrics: `{ total_processed, successful_retries, failed_retries, expired_requests, pending_retries }`

## 5) Response Examples

- `/api/health`
```json
{
  "success": true,
  "status": "degraded",
  "services": {
    "alerts_router": {
      "status": "ok",
      "details": {
        "running": true,
        "cooldown_seconds": 300,
        "per_source_cooldown": {},
        "quota_limits": {}
      }
    },
    "rebalance_exec": {
      "status": "degraded",
      "details": {
        "running": false,
        "interval_seconds": 1800,
        "stats": { "cycles": 0, "last_cycle": null, "last_status": null }
      }
    },
    "discord_bot": {
      "status": "degraded",
      "details": { "running": false }
    }
  },
  "env": "development"
}
```

- `/api/metrics`
```json
{
  "success": true,
  "services": {
    "alerts_router": { "sources_tracked": 3 },
    "rebalance_exec": { "cycles": 5, "executed_last_cycle": false }
  }
}
```

- `/api/health/checklist`
```json
{
  "success": true,
  "health": {
    "ok": false,
    "summary": "rebalance_exec_service not healthy",
    "checks": [
      {
        "name": "alerts_router",
        "ok": true,
        "enabled": true,
        "details": { "channels": { "discord": true, "email": false } }
      },
      {
        "name": "rebalance_exec_service",
        "ok": false,
        "enabled": true,
        "details": { "running": false }
      }
    ],
    "env": {
      "ENABLE_DISCORD_BOT": true,
      "ENABLE_PRICE_ALERT_SERVICE": true,
      "ENABLE_ALL_SUBNET_ALERT_SERVICE": true,
      "PRICE_ALERT_INTERVAL_SECONDS": 900,
      "ALL_SUBNET_ALERT_INTERVAL_SECONDS": 3600
    }
  }
}
```

## 6) Environment Flags to Surface in the UI

- `ENABLE_DISCORD_BOT`
- `ENABLE_PRICE_SNAPSHOT_SERVICE`
- `PRICE_SNAPSHOT_INTERVAL_SECONDS`
- `PRICE_SNAPSHOT_DISCORD_NOTIFY`
- `PRICE_ALERT_INTERVAL_SECONDS`
- `ALL_SUBNET_ALERT_INTERVAL_SECONDS`
- `SUBNET_REGISTRY_REFRESH_SECONDS`
- `APP_ENV`

## 7) Frontend UX Guidelines

- **Status semantics**
  - `ok` → green badge
  - `degraded` → amber/orange badge (disabled/optional/not running)
  - `error` → red badge (exception or failure)

- **Suggested layout**
  - Health Summary Card (overall `status`, `env`, last updated)
  - Services Table (Service Name, Status, Key Details, drill-down JSON details)
  - Metrics Grid (per-service numeric cards; click to expand details)
  - Checklist View (list checks with badges and details)

- **Polling**
  - Health: 5–10s during development; adjust in production
  - Metrics: 10–30s depending on load and perceived staleness tolerance

- **Error handling**
  - If a call fails, show a non-blocking toast and a retry option
  - Render last known data with a stale indicator

## 8) Relevant Tools and How They Feed Monitoring

- `tools.tools_alerts_router_db`
  - Used by `AlertsRouterService` for `log_alert()` and `update_delivery()`
  - Frontend impact: delivery status may be reflected in health/checklist (via `alerts_router` checks)

- `tools.api_rate_manager`
  - Used by `RetryProcessor` to track queued requests and API stats
  - Exposed in `RetryProcessor.get_status()` and `get_metrics()` → visible in `/api/health` (details) and `/api/metrics` (counters)

- `tools.tools_subnet` (imported optionally in `RetryProcessor`)
  - Provides network calls used for retries; guarded in tests
  - Frontend impact: not directly, but counters will reflect retry activity

- `tools.tools_orchestrator`, `tools.tools_alerts`, `tools.tools_strategy_automation`, etc.
  - Power core workflows (strategy/alerts/orchestrator)
  - Not directly surfaced in `/api/health` or `/api/metrics` unless their services expose BaseService helpers

- Price Snapshot telemetry
  - `PriceSnapshotService` writes JSON to `data/metrics/price_snapshot.json`
  - Frontend can optionally parse this file via a new endpoint or through `/api/metrics` if aggregated (currently not by default)

## 9) Testing Hooks for Frontend Dev

- Integration tests demonstrate in-process validation without running the server as a separate process:
  - `tests/test_server_health_metrics_integration.py` → `/api/health`, `/api/metrics`, `/api/health/checklist`
  - `tests/test_server_health_metrics_services_running.py` → starts `AlertsRouterService` and `RebalanceExecutionService`; injects stubs for `anomaly_detector` and `discord_bot`; verifies `/api/health` reflects `ok` while running; verifies `/api/metrics` counters update for `rebalance_exec` after `run_now()`

## 10) Roadmap for Frontend Enhancements

- Category filters (alerts, monitoring, execution, discord)
- Timeline/mini-charts for key metrics (e.g., cycles over time)
- Environment badges and feature toggles (reflect runtime flags)
- Optional Prometheus `/metrics` exporter if Grafana dashboards are desired (keep JSON endpoints for UI)

---

This document is the starting point for frontend application monitoring. As additional services adopt the BaseService interface or new endpoints are added, update this guide and the service docs accordingly.

## 11) Agents Overview and Recent Updates (Frontend Context)

While this guide focuses on service health/metrics, the application also exposes powerful agents coordinated by the orchestrator. These agents are central to strategy generation, analysis, decisions, and staking operations. The frontend can surface their capabilities, workflows, and standardized responses alongside monitoring.

### Key Agents and Capabilities

- Strategy Agent (`agents/strategy_agent.py`)
  - Enhanced for orchestrator workflows with state tracking (`workflow_context`, `strategy_results`, `execution_history`).
  - Robust error handling with retries; standardized response format.
  - Tools: strategy generation, backtesting, performance tracking, comparison.

- Stake Agent (`agents/stake_agent.py` / tools_stake_enhanced)
  - Live btcli integration with expect-based password automation; consistent `--yes` handling.
  - Standardized responses with `agent_name`, `operation`, `data`; workflow context included.
  - Portfolio operations: add/remove stake, percentage-based operations, balance detection.

- Analysis Agent (`agents/analysis_agent.py`)
  - Comprehensive dataset analysis (pandas/numpy), correlation, time series, outliers.
  - Graceful handling of optional plotting dependencies.
  - Produces artifacts to `data/analysis/`.

- Subnet Data / Data Loader Agents
  - TAO stats API integration (live subnets, price, history, OHLC windowing).
  - File discovery and dataset combination tooling with robust parameter handling.

- Decision Agent
  - Consumes strategy outputs, validates feasibility and risk; produces execution plans.

### Orchestrator Integration (Server Endpoints)

`server/app_enhanced.py` exposes orchestrator-centric routes used by the frontend to drive multi-step workflows:

- List/execute workflows: `tools.tools_orchestrator` bridging functions (e.g., `list_workflow_templates`, `create_workflow_state_enhanced`, `execute_workflow_step_enhanced`, `get_workflow_status_enhanced`, `get_workflow_progress_stream`).
- Execute agent commands directly: `execute_agent_command` (routes to agent-specific direct functions under the hood).
- Agent registry discovery: `get_agent_registry`, `list_available_agents`.

These are already imported in the server and available through REST handlers (see `app_enhanced.py` for exact routes and payload shapes).

### Standardized Agent Response Format (Frontend Contract)

Agent responses (particularly strategy/stake) follow a consistent envelope the UI can rely on:

```json
{
  "success": true,
  "agent_name": "stake_agent",
  "operation": "stake_add_exec",
  "data": { /* operation-specific payload */ },
  "workflow": {
    "workflow_id": "...",
    "context": { /* arbitrary state for downstream steps */ }
  },
  "errors": []
}
```

Notes for the UI:

- Always check `success`; show errors with actionable context.
- `operation` disambiguates which tool-path was invoked.
- The `workflow` object enables chaining across steps in complex orchestrations.

### Validated Workflows (Frontend UX Hints)

- End-to-end investment pipeline: `subnet_data_agent → analysis_agent → strategy_agent → decision_agent → stake_agent`.
- Strategy development and automated rebalancing templates available.
- The frontend can offer templates to launch these workflows and stream progress.

### Tools Relevant to Frontend Features

- `tools.tools_subnet` → Live subnets, history, OHLC; drive data explorer views.
- `tools.tools_analysis` → Correlations, time series, outliers; render charts/tables.
- `tools.tools_strategy_automation` / `tools.tools_decision` → Trigger orchestration from UI.
- `tools.tools_stake_enhanced` → Perform btcli operations via orchestrator-safe helpers.
- `tools.api_rate_manager` → Exposed via `RetryProcessor` metrics (pending retries, processed counts) for reliability views.

Use these in tandem with the services monitoring to provide a holistic frontend: system health, data insights, and actionable trading workflows.
