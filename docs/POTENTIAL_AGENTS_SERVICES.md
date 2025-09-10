# Potential Agents & Services

Repo-wide setup and contribution rules: `docs/SINGLE_SOURCE_OF_TRUTH.md`.

Purpose: Capture well-scoped ideas for new agents/services with enough detail to evaluate, estimate, and implement incrementally.

Note: Always scaffold appropriate DB tables first (via `services/generic_db_service.py` + a small `tools/*_db.py`), then wire service → DB → API → UI to ensure end-to-end integration.

---

## Delivery Tracker (Current Status)
- Alerts Router: DONE (DB, cooldown, Discord delivery, APIs, UI badge/panel). Next: rules UI, multi-channel.
- Backtest Agent (Phase 1): DONE – strategies `equal_weight`, `momentum_topk`, `risk_parity_inv_vol` + DB/APIs + React panel.
- Backtests Async Jobs: DONE – job queue with statuses; UI polling; env `BACKTEST_MAX_CONCURRENCY`.
- Anomaly Detector: DONE – z-score on 1h returns, DB, emits via Alerts Router; APIs + React panel.
- Subnet Registry: DONE – btcli → DB (registry + names), APIs, React panel; background refresher present.
- Knowledge/Docs Sync: IN PROGRESS – DB/service/APIs/UI; MCP-first discovery + TaoStats parsing; env-gated crawler; hover tooltips with Open link.
- Knowledge/Docs Sync (Phase 2): MOSTLY DONE – default TaoStats chart fallback, AI summaries (Ollama or heuristic), batch discover, content modal, “missing only” view, crawler start/stop from UI.
- Price Snapshot: DONE (MVP) – `/api/metrics/price-snapshot` + React panel; service script exists; scheduling optional.
- Assets Serving: DONE – centralized to `/assets/*` from repo-root. React uses `/assets/subnets/<id>.png`.
- Validator Insights: DONE – snapshot tool + DB + APIs + React panel.
- Chat UX: DONE – suggested commands + Run/Copy; more to expand later.
- Alerts Rules UI: DONE – rules list/create/enable/disable/delete; maps to existing alerts service APIs.
- Strategy Leaderboard: DONE – UI panel renders `/api/leaderboard/latest` with sorting + top‑N.
- Portfolio Rebalance Agent: DONE – knowledge‑aware (prefer documented subnets), dry‑run plan + execute, React Rebalance panel.
- Invest With Confirmation Workflow: DONE – “Create + Run to Plan” (steps 1..5), Plan & Approval view, Approve & Execute (step 6).
- Logs Agent + UI + Discord: DONE – deterministic `logs_agent` with tools `logs_recent_summary`, `logs_startup_issues`, `logs_search`; Discord `/logs_recent`, `/logs_startup`, `/logs_search`; React “Logs” panel to summarize issues with suggestions and search.

Open items (short list)
- Add default subnet icons (`assets/subnets/coin.png`, `assets/subnets/default.png`) to prevent 404s.
- Knowledge/Docs Sync Phase 2+: embed snippets across Returns/Portfolio, improve summarizer prompt per subnet; schedule crawler with guardrails.
- Alerts Router: rules UI + multi-channel via MCP notifiers (email/Slack) with per-source quotas.
- Backtests: artifacts gallery, CSV/PNG download; optional DB persistence for jobs.
- Broaden chat suggestions and unify structured commands.
- Add Alerts Overview panel (Discord/Router): filter by source/severity, last N, quick rule links; export CSV.
- Per‑service health on UI: surface `/api/health/checklist` in a compact widget with drill‑downs.

---

## Portfolio Rebalance Agent
- Problem & Outcome: Compute a knowledge‑aware rebalance plan (prefers documented subnets), present for approval, and execute via btcli.
- Inputs/Tools: quick_returns_summary, risk_dynamic_position_sizing, subnet_docs DB, btcli stake add/remove.
- Data Model: Uses existing portfolio/trades logs; no new DB tables required for core flow.
- APIs/Events: via orchestrator execute_agent_command (rebalance_agent → rebalance). UI calls this directly.
- UI Impact: Rebalance panel with Plan/Execute and doc status; dry‑run default.
- Status: DONE.

## Strategy Leaderboard Panel
- Problem & Outcome: Summarize backtest performance and surface best strategies quickly.
- Inputs/Tools: tools_leaderboard over data/backtests JSONs.
- APIs/Events: GET `/api/leaderboard/latest?sort_by=...&top_n=...`.
- UI Impact: Leaderboard panel with sort and top‑N controls.
- Status: DONE (MVP). Next: link artifacts (chart/CSV), “Run Async” quick actions.

## Alerts Rules UI
- Problem & Outcome: Manage alert rules visually to tune the system without CLI.
- Inputs/Tools: tools_alerts (create/list/update/delete presets).
- APIs/Events: `/api/alerts/rules` endpoints.
- UI Impact: Alert Rules panel with create/enable/disable/delete.
- Status: DONE.

---

## Checkpoint: Start Here
- Verify Alerts Router
  - API smoke test: `POST /api/alerts/emit { source:"manual", severity:"info", message:"hello" }`
  - Recent: `GET /api/alerts/router/recent?limit=20`
  - Expect: Row in `alerts` table and Discord embed (if configured).
- Try Backtests Panel
  - UI: Open Backtests tab; run `equal_weight` or `momentum_topk` for a small netuid set.
  - API: `POST /api/backtests/run { netuids:[62,83,93], strategy_name:"equal_weight", hours_from_end:24, res:"1h" }`
  - Browse: `GET /api/backtests/recent` and `GET /api/backtests/{id}`.
- Trigger Anomaly Detector
  - Status: `GET /api/services/anomaly/status`
  - Manual run: `POST /api/services/anomaly/run-now`
  - Browse: `GET /api/anomalies/recent`
- Check Subnet Registry
  - Refresh: `POST /api/subnets/refresh`
  - Names: `GET /api/subnets/names` and `GET /api/subnets`
- Assets
  - Check icons: `GET /api/assets/subnets/check?netuids=62,83,93`
  - If missing, drop default PNGs into `assets/subnets/`.
- Logs
  - Discord: `/logs_recent` (last 180m), `/logs_startup`, `/logs_search pattern:"ERROR|Failed to start"`
  - React “Logs”: explore issues, suggestions, and search matches
  - API via agent: `POST /api/orchestrator/agent/execute { agent_name:"logs_agent", command:"recent_errors", parameters:{lookback_minutes:180} }`

Next priorities (proposed)
- Backtests async jobs (queue + status) and persist artifacts (charts/CSV) for browsing.
- Knowledge/Docs Sync MVP: crawl one page per subnet to populate `subnet_docs` and add UI tooltips.
- Default subnet icons to reduce noise in browser console/network.
- Add simple Price Snapshot panel wired to `/api/metrics/price-snapshot`.
- Continue risk/portfolio UX: surface VaR and concentration badges in Portfolio Dashboard.

## Evaluation Criteria (use for each proposal)
- Problem & Outcome: What user-visible result improves?
- Inputs/Tools: Existing tools, MCPs, new deps required
- Data Model: Tables/fields, retention, indexes
- APIs/Events: New endpoints, background schedulers, webhooks
- UI Impact: New views/cards, small tweaks
- Risks & Mitigations: Rate limits, privacy, compute, ops
- Effort & Phasing: S, M, L; phase 1/2/3 breakdown
- Acceptance Tests: What proves it works end-to-end

---

## Alerts Router Agent
- Problem & Outcome: Unify alerts from risk, minute spikes, strategies; route to channels (Discord/email/Slack) with dedupe and cooldown.
- Inputs/Tools: PortfolioRiskAlertService, MinuteSpikeCollectorService, strategy triggers; MCP notifiers (Discord/email/Slack); existing logs.
- Data Model: `alerts(id PK, ts, source, severity, message, payload_json, delivered_channels, status)` with index `(ts, source, severity)`.
- APIs/Events: `POST /api/alerts/emit`, `GET /api/alerts/router/recent`, hourly dedupe job.
- UI Impact: Alerts panel + filter (severity/source), badge count.
- Status: DONE (DB + Discord + cooldown + APIs). Next: rules UI, multi-channel.
- Risks: Spam/flooding → cooldown, per-source quotas.
- Effort: M → Start with Discord-only; add email/Slack later.
- Acceptance: Trigger test alerts; verify DB rows and Discord delivery.

## Backtest Agent
- Problem & Outcome: Validate simple allocation strategies on historical subnet OHLC; output metrics and charts for decisions.
- Inputs/Tools: `fetch_subnet_ohlc_last_hours`, CSV utils, Matplotlib/Altair (PNG). Optional caching.
- Data Model: `backtests(id PK, ts, strategy_name, params_json, metrics_json, artifacts_paths)`; store charts in `data/backtests/`.
- APIs/Events: `POST /api/backtests/run`, `GET /api/backtests/{id}`, `GET /api/backtests/recent`.
- UI Impact: Backtest card + gallery; link from Strategy panel.
- Risks: Long runs → limit scope/window; async jobs.
- Effort: M; Phase 1 implemented (eq-weight/momentum/risk-parity). Async added.
- Acceptance: Deterministic result on fixed seed/window; PNG saved (to be added).
- Status: DONE (Phase 1 + async jobs). Next: artifacts gallery + downloads; persist jobs.

## Anomaly Detector Service
- Problem & Outcome: Detect price/emission spikes and correlation regime shifts; raise actionable alerts.
- Inputs/Tools: returns summary, correlation matrix; rolling z-scores, MAD.
- Data Model: `anomalies(id PK, ts, netuid, type, score, window, details_json)`; index `(ts, netuid)`.
- APIs/Events: `GET /api/anomalies/recent`; emits to Alerts Router.
- UI Impact: Anomalies ribbon on dashboard; per-subnet badges.
- Risks: Noise → thresholds + suppression windows.
- Effort: M; Phase 1 implemented (1h z-score). Threshold configurable.
- Acceptance: Seeded replay produces expected flags.
- Status: DONE. Next: multi-metric and per-subnet cooldowns.

## Knowledge/Docs Sync
- Problem & Outcome: Surface official subnet names/docs for tooltips and agent context.
- Inputs/Tools: MCP Web/PDF; existing knowledge tools; subnet_registry as seed; taostats subnet pages.
- Data Model: `subnet_docs(netuid, source_url, title, snippet, last_fetched)`; index `netuid`.
- APIs/Events: `POST /api/subnets/docs/refresh?netuid=…`, `POST /api/subnets/docs/discover` (MCP web search + taostats link extraction); optional hourly crawler.
- UI Impact: Hover tooltips; “Docs” drawer for a subnet.
- Risks: Crawl ethics; robots; rate limits.
- Effort: M; Phase 1 single-page scrape per subnet.
- Acceptance: Docs exist for a sample set; UI tooltips populated.
- Status: MOSTLY DONE. DB + service + APIs + Subnet Docs panel; hover tooltips w/ Open link; discovery via MCP search + TaoStats parsing; env‑gated crawler with UI toggle; default TaoStats chart fallback; AI summaries; batch discover; content modal.

---

## New/Proposed Agents & Services

### Alerts Escalation Agent (Proposed)
- Outcome: Escalate repeated/high‑severity alerts to email/Slack with cooldowns; auto‑open issues with template.
- Tools: Alerts Router DB, MCP notifiers (email/slack), rules engine; integrates with `alerts_router_service` quotas.
- UI: “Alerts Overview” with escalate/snooze; per‑source quotas + cooldowns.

### Strategy Watchdog Service (Proposed)
- Outcome: Monitor strategy runs; alert on misses, stale returns, or drift; suggest re‑runs.
- Tools: backtests DB, recent returns; emits via Alerts Router; admin `/watchdog_run_now`.
- UI: “Strategy Tracking” additions: last run, freshness, next actions.

### Portfolio Risk Service v2 (Proposed)
- Outcome: Multi‑metric risk alerts (VaR/vol, concentration, drawdown) with per‑signal cooldowns.
- Tools: existing risk tools; logs to alerts DB; Discord embeds with “Open Returns” and “Paper Trade” buttons.

### UI Enhancements (Proposed)
- Alerts Overview Panel: paginated, filters, CSV export.
- Health Widget: embed `/api/health/checklist` on dashboard; color badges + deep links.
- Returns + Docs: inline doc snippets for subnets in returns cards.

---

## Subnet Registry Service
- Problem & Outcome: Persist live subnet metadata (names/pricing) for UI and agents.
- Inputs/Tools: btcli subnet list; generic DB service.
- Data Model: `subnet_registry(netuid PK, name, price_tau_per_alpha, emission_tau, market_cap_tau, updated_at)`.
- APIs/Events: `GET /api/subnets/registry`, `GET /api/subnets/name-map`, `POST /api/subnets/refresh`; periodic refresher thread.
- UI Impact: Subnet Registry panel with reload/refresh controls; name map loaded on app start.
- Status: DONE.

## Validator Insights Service
- Problem & Outcome: Snapshot validator details for selected subnet to inform staking.
- Inputs/Tools: btcli subnet show; parsing helpers.
- Data Model: `validator_insights` table (see tools/tools_validator_insights_db.py).
- APIs/Events: `POST /api/validators/snapshot`, `GET /api/validators/recent`.
- UI Impact: Validator Insights panel.
- Status: DONE.

## Price Snapshot Service
- Problem & Outcome: Periodically snapshot subnet prices for quick health check and Discord summary.
- Inputs/Tools: tools_subnet.fetch_subnets_live; optional Discord webhook.
- Data Model: SQLite `price_snapshots` (netuid, price_tao_per_alpha, ts, source, latency_ms) + metrics JSON.
- APIs/Events: `GET /api/metrics/price-snapshot`; optional loop via services/price_snapshot_service.py.
- UI Impact: Price Snapshot panel in sidebar.
- Status: DONE (MVP). Next: schedule loop and Discord summarization toggle.

---
Last reviewed: 2025-09-08

