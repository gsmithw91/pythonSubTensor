# Frontend API and System Architecture Guide

This document explains how the system is organized, what each part does, and how the frontend should call backend routes. It also covers the business logic behind major features (portfolio, returns, rebalancing, trading advisor, risk, subnets/TAO data, subnet docs, validators, knowledge, and services).

The goal is to give the frontend team an end-to-end view and a complete, ergonomic API surface to build against.

---

## 1) High-Level Architecture

- `agents/` — LLM-driven agents and agent graphs. These perform multi-step reasoning and can call tools. Tests and agent flows deliberately keep `.invoke()` semantics.
- `tools/` — Operational “tools” that implement core capabilities (portfolio, staking, returns, risk analytics, data managers, orchestrator helpers). We standardized calling into tools via lightweight helpers:
  - `tools/tool_invoke.py::call_tool(func, payload)` for functions expecting a payload object
  - `tools/tool_invoke.py::call_tool_noargs(func)` for functions without arguments
- `services/` — Programmatic services for monitoring, alerts, execution, and data. They orchestrate tools and provide business logic.
- `server/` — Flask routes that expose HTTP endpoints for the frontend. Routes group into orchestrator, portfolio, returns, subnets/TAO, subnet docs, validators, risk, rebalance, knowledge, alerts admin, service config/management/advanced, and admin logging.
- `react_ui/` — The React frontend. Centralized API clients live in `src/services/`:
  - `orchestratorApi.js` — ergonomic wrappers for key backend routes used by pages and components
  - `backendRoutesApi.js` — broad coverage of discovered endpoints; useful for admin or exploratory UIs
  - `servicesApi.js`, `realTimeApi.js` — service controls and live updates

Key design principles:
- Pure domain logic resides in `services/*` and `tools/*` (no prints; logging only).
- Side effects (I/O, HTTP, DB) are pushed to edges: `server/*`, `agents/*`, and wrappers.
- All route-bound tool calls are standardized via `call_tool`/`call_tool_noargs` to eliminate signature mismatches.

---

## 2) Primary Data Flows and Business Logic

### Portfolio and Returns
- Portfolio data aggregates wallet balances, stake positions, and valuations. The enhanced stake tools (`tools/tools_stake_enhanced.py`) expose `get_portfolio_status` which normalizes outputs (`portfolio.portfolio_summary`, `positions`, `free_balance`, etc.).
- Returns summaries (`tools/tools_returns_quick.py`) compute short-horizon performance at various resolutions (e.g., 1m/5m/1h) across chosen subnets. The server exposes `/api/returns/summary` which accepts `scope`, `timeframe`, `res_hint`, `top_n`, `mode`, and `netuids`.

### Rebalancing
- Rebalancing rules/targets are stored in a DB via `tools/tools_database.py`. Services read rules and market data to suggest moves.
- The rebalancing execution service (`services/execution/rebalance_execution_service.py` and `services/execution/automated_trading_service.py`) converts strategies and rules into actions using tools in `tools/tools_decision.py` and `tools/tools_stake_enhanced.py`.
- Business logic includes:
  - Validating execution feasibility (wallet balances, fees, min trade threshold)
  - Exposure caps, fee buffers, and sell-to-fund when necessary
  - Dry/live/paper modes for safety and testing

### Trading Advisor
- The Trading Advisor routes (`/api/trading-advisor/*`) provide quick assessments, portfolio analysis, subnet-specific opportunities, risk-adjusted advice, and automated plans. Under the hood, they may call analysis tools, the risk engine, or orchestrator agents where reasoning is valuable.

### Risk Engine
- Risk profiles and portfolio risk analytics live under `tools/tools_risk.py` and are surfaced via `/api/risk/*` and `/api/services/portfolio-risk/config`.
- Core outputs include VaR, volatility metrics, concentration (e.g., Herfindahl), and risk-based allocations/stops.

### Subnets and TAO Data
- Market data: OHLC and live snapshots are persisted in SQLite (`data/market_data.db`) with helpers in `services/data/ohlc_db_service.py` and `services/data/price_snapshot_service.py`.
- Routes expose quick previews and batch CSV persistence for subnets and TAO, supporting UIs like price cards, data exploration, and returns pages.

### Subnet Docs
- Subnet documentation is discovered, refreshed, and stored by a dedicated service (`services/data/subnet_docs_service.py`). Routes under `/api/subnets/docs/*` let the frontend display recent documents, fetch content, and control a crawler.

### Knowledge Base
- The knowledge routes (`/api/docs/knowledge/*`) allow uploading/compiling PDFs, listing documents, searching, and exporting a consolidated context for agents and UI views.

### Orchestrator and Agents
- The orchestrator coordinates workflows and LLM agents. Frontend may:
  - List templates, create workflows, step through them, and fetch status
  - Execute agent commands (`/api/orchestrator/agent/execute`) with JSON parameters
  - Read/write session memory via `/api/sessions/{session_id}`

---

## 3) Standardized Tool Invocation in Routes

To avoid signature errors from LangChain vs plain Python functions, all route-bound calls now use:

```
from tools.tool_invoke import call_tool, call_tool_noargs
result = call_tool(some_tool_fn, payload_dict)
result = call_tool_noargs(some_tool_fn)
```

Agents and tests may still use `.invoke()` by design. Production routes avoid `.invoke()` checks and just call through the helper.

---

## 4) Frontend API Clients and How to Use Them

Preferred client for React: `react_ui/src/services/orchestratorApi.js`
- Centralizes HTTP logic (fetch + JSON + error handling)
- Provides named methods for each domain (orchestrator, returns, portfolio, subnets/TAO, subnet docs, validators, risk, rebalancing, knowledge, alerts admin, services).

Examples:

```js
import orchestratorApi from '../services/orchestratorApi';

// Returns summary
const res = await orchestratorApi.getReturnsSummary({
  scope: 'staked',
  timeframe: '24h',
  res_hint: '1h',
  top_n: 10,
  mode: 'all',
});

// Live portfolio status
const port = await orchestratorApi.getPortfolioLiveStatus('STSCryptoVid');

// Rebalance rules
const rules = await orchestratorApi.getRebalanceRules();
await orchestratorApi.setRebalanceRules({
  wallet_name: 'STSCryptoVid',
  snapshot_id: '',
  drift_threshold_pct: 5.0,
  min_trade_tao: 0.05,
  execute_auto: false,
  dry_run: true,
});

// Execute an agent command
await orchestratorApi.executeAgentCommand({
  agent_name: 'strategy_agent',
  command: 'generate_strategy',
  parameters: { strategy_type: 'momentum', investment_amount: 1.0 },
});
```

For wide coverage and admin screens: `react_ui/src/services/backendRoutesApi.js`.

---

## 5) Route Map and Corresponding Frontend Wrappers

Below is a condensed mapping. All wrappers listed are implemented in `orchestratorApi.js` (unless otherwise noted).

### Orchestrator
- GET `/api/orchestrator/templates` → getWorkflowTemplates()
- POST `/api/orchestrator/workflow` → createWorkflow({ workflow_name, parameters?, output_format?, enable_real_time_updates? })
- POST `/api/orchestrator/workflow/{id}/step` → executeWorkflowStep({ workflow_id, step_number? })
- GET `/api/orchestrator/workflow/{id}/status` → getWorkflowStatus({ workflow_id })
- POST `/api/orchestrator/format` → request('/api/orchestrator/format', ...)
- GET `/api/orchestrator/agents` → request('/api/orchestrator/agents')
- POST `/api/orchestrator/agent/execute` → executeAgentCommand({ agent_name, command, parameters })
- GET `/api/orchestrator/agent/{name}/info` → request(`/api/orchestrator/agent/${name}/info`)
- GET `/api/orchestrator/agents/{name}/health` → request(`/api/orchestrator/agents/${name}/health`)
- GET/POST `/api/sessions/{session_id}` → request

### Trading Advisor
- POST `/api/trading-advisor` → getTradingAdvice({ query, mode })
- GET `/api/trading-advisor/quick-assessment` → getQuickMarketAssessment()
- GET `/api/trading-advisor/portfolio-analysis` → getPortfolioAnalysis()
- POST `/api/trading-advisor/subnet-opportunities` → assessSubnetOpportunities({ subnet_ids })
- POST `/api/trading-advisor/risk-adjusted` → getRiskAdjustedAdvice({ risk_tolerance })
- POST `/api/trading-advisor/automated-plan` → createAutomatedTradingPlan({ investment_amount })
- GET `/api/trading-advisor/history` → getTradingAdviceHistory({ limit })
- POST `/api/trading-advisor/save` → saveTradingAdvice({ advice_data, filename })

### Portfolio
- GET `/api/portfolio/live-status` → getPortfolioLiveStatus(walletName?)
- GET `/api/portfolio/snapshots` → getPortfolioSnapshots()
- GET `/api/portfolio/snapshot/latest` → getLatestPortfolioSnapshot()
- GET `/api/portfolio/snapshot/{filename}` → getPortfolioSnapshot(filename)
- GET `/api/portfolio/positions/active` → request(`/api/portfolio/positions/active`)
- GET `/api/portfolio/trades/recent` → request(`/api/portfolio/trades/recent`)
- POST `/api/portfolio/positions/refresh` → request(`/api/portfolio/positions/refresh`)

### Returns
- GET `/api/returns/summary` → getReturnsSummary({ scope?, timeframe?, res_hint?, top_n?, mode?, netuids?, include_series?, series_points? })

### Subnets & TAO Preview/Batch
- GET `/api/subnets/registry` → getSubnetRegistry()
- POST `/api/subnets/refresh` → refreshSubnetRegistry()
- GET `/api/subnets/ohlc/preview` → getSubnetOhlcPreview({ netuid, hours_from_end?, res? })
- GET `/api/subnets/history/preview` → getSubnetHistoryPreview({ netuid, limit?, before_block? })
- GET `/api/subnets/live/preview` → getSubnetsLivePreview({ limit? })
- GET `/api/tao/ohlc/preview` → getTaoOhlcPreview({ hours_from_end?, period?, limit? })
- GET `/api/tao/live/preview` → getTaoLivePreview()
- POST `/api/subnets/ohlc/batch_last_hours` → batchSaveSubnetsOhlcLastHours({...})
- POST `/api/subnets/history/batch` → batchSaveSubnetsHistory({...})

### Subnet Docs
- GET `/api/subnets/docs/recent` → getSubnetDocsRecent({ limit? })
- GET `/api/subnets/docs/{netuid}` → getSubnetDoc(netuid)
- POST `/api/subnets/docs/refresh` → refreshSubnetDoc({ netuid, source_url? })
- POST `/api/subnets/docs/discover-batch` → discoverSubnetDocs({...})
- GET `/api/subnets/docs/service/status` → getSubnetDocsServiceStatus()
- POST `/api/subnets/docs/service/crawler` → toggleSubnetDocsCrawler({ action, interval?, batch?, throttle? })

### Validators
- POST `/api/validators/snapshot` → createValidatorsSnapshot({ netuid? })
- GET `/api/validators/recent` → getValidatorsRecent({ netuid?, limit? })

### Risk
- GET `/api/risk/config` → getRiskConfig()
- POST `/api/risk/config` → updateRiskConfig(update)
- GET `/api/risk/profiles` → listRiskProfiles()
- POST `/api/risk/profiles/save` → saveRiskProfile(profile)
- POST `/api/risk/profiles/activate` → activateRiskProfile(payload)
- DELETE `/api/risk/profiles/{name}` → deleteRiskProfile(name)

### Rebalance
- GET `/api/rebalance/status` → getRebalanceStatus()
- POST `/api/rebalance/plan` → generateRebalancePlan(config)
- POST `/api/rebalance/execute` → executeRebalancePlan(config)
- POST `/api/rebalance/run-now` → runRebalanceNow({ dry_run?, snapshot_id? })
- GET `/api/rebalance/rules` → getRebalanceRules()
- POST `/api/rebalance/rules` → setRebalanceRules({...})
- GET `/api/rebalance/targets` → getRebalanceTargets({ wallet_name, snapshot_id? })
- POST `/api/rebalance/targets` → setRebalanceTargets({ wallet_name, snapshot_id?, targets })

### Staking
- GET `/api/stake/portfolio-status` → getStakePortfolioStatus({ wallet_name? })
- POST `/api/stake/add-by-identifier` → stakeAddByIdentifier({...})
- POST `/api/stake/remove-by-identifier` → stakeRemoveByIdentifier({...})
- POST `/api/stake/batch/add` → stakeBatchAdd({...})
- POST `/api/stake/batch/remove` → stakeBatchRemove({...})

### Knowledge
- GET `/api/docs/knowledge/list` → getKnowledgeDocuments()
- POST `/api/docs/knowledge/build` → buildKnowledgeFromPdf({...})
- GET `/api/docs/knowledge/search` → searchKnowledge(query)
- GET `/api/docs/knowledge/context` → getKnowledgeContext()

### Alerts Admin (Rules)
- GET `/api/alerts/rules` → listAlertRules({ active_only? })
- POST `/api/alerts/rules` → createAlertRule(rule)
- PATCH `/api/alerts/rules/{rule_id}` → updateAlertRule(rule_id, update)
- DELETE `/api/alerts/rules/{rule_id}` → deleteAlertRule(rule_id)
- GET `/api/alerts/recent` → getRecentAlertsAdmin({ hours? })

### Admin Logging
- GET/POST `/api/admin/logging/level` → getLoggingConfig(), setLoggingLevel(level)
- POST `/api/admin/logging/modules` → setModuleLevels(levels)
- POST `/api/admin/logging/format` → setLoggingFormat(format)
- POST `/api/admin/logging/preset` → applyLoggingPreset({ preset, include_discord_debug? })

### Services Config/Management/Advanced
- See `orchestratorApi.js` for wrappers: `getServiceConfig`, `updateServiceConfig`, `validateServiceConfig`, `getServiceConfigHistory`, `reloadServiceConfig`, `getServiceHealth`, `getAllServicesHealth`, `controlService`, `getServiceDiagnostics`, `batchControlServices`, `autoHealServices`, `getServiceTemplates`, `applyServiceTemplate`, `getServiceDependencyGraph`, `getServiceDependencyImpact`, `getServicePerformanceAnalytics`, `recordServicePerformanceMetric`, `createServiceLogStream`, `getServicePresets`, `saveServicePreset`, `getServiceSchedules`, `createServiceSchedule`.

---

## 6) Operational Notes for Frontend

- Authorization and environment: if credentials or secrets are needed, they are handled server-side via `.env` and `config/environments/*.yaml`. The frontend should not send secrets; use the existing routes.
- Rate limits: Some data calls (subnets/TAO) may enforce rate limits; UI should handle retries/backoff gracefully.
- SSE/WebSockets: `orchestratorApi.initializeSocket()` handles Socket.IO events. For streaming logs, use `createServiceLogStream(serviceName, onMessage, onError)` to open an SSE stream.
- Mock mode: When `REACT_APP_DISABLE_API` is true, `orchestratorApi.request` returns canned mock responses for quick UI dev.

---

## 7) Testing and Diagnostics

- To verify backend behavior locally, use curl examples listed in the commit messages or re-run:
  - Portfolio/returns: `/api/returns/summary`, `/api/portfolio/live-status`
  - Orchestrator & agents: `/api/orchestrator/*`, `/api/sessions/*`
  - Rebalance: `/api/rebalance/*`
  - Subnets/TAO: `/api/subnets/*`, `/api/tao/*`
  - Validators: `/api/validators/*`
  - Knowledge: `/api/docs/knowledge/*`
- Errors and tool invocation mismatches should be greatly reduced due to standardized `call_tool` usage across routes.

---

## 8) Summary

The project is organized around a clear separation of concerns:
- Tools implement capabilities; services orchestrate them into business logic;
- Routes expose stable endpoints for the frontend;
- Agents provide LLM-driven reasoning and can be delegated to via orchestrator APIs;
- Frontend uses `orchestratorApi.js` as the ergonomic gateway to all backend features.

All backend routes referenced here have corresponding wrappers in `react_ui/src/services/orchestratorApi.js` so the frontend team can integrate features with minimal boilerplate.

