# Workflows Guide

Repo-wide commands, style, and testing: `docs/SINGLE_SOURCE_OF_TRUTH.md`.

This repo includes an enhanced orchestrator with reusable, parameterized workflows that coordinate multiple agents and tools. This guide explains how to discover, run, and monitor them via the backend API, the React UI, and Discord.

## Discovering Workflows
- List templates (API): GET `${BACKEND_BASE_URL}/api/orchestrator/templates`
- Inspect agents and commands (API): GET `${BACKEND_BASE_URL}/api/orchestrator/agents`
- Common templates:
  - `taostats_scrape_to_csv`: Scrape taostats.io sidebar metrics to CSV.
  - `portfolio_review`: Portfolio status → performance analysis → rebalance dry-run.
  - `stake_by_timeframe_returns`: Backfill OHLC → generate returns strategy → validate.
  - `complete_investment_pipeline`: End-to-end data → insights → strategy → execute plan.

## Running Workflows (UI)
- Start backend `./start_backend.sh` and frontend `./start_frontend.sh`.
- In the right sidebar, use cards for: Returns Summary, Alerts Watchlist, TaoStats Scrape, and Stake.
- To run a template end‑to‑end: use chat quick actions or call `executeWorkflow` from UI components (they post to `/api/orchestrator/workflow/create` then `/execute-step`).

Note: The UI builds links and API calls using `REACT_APP_BACKEND_BASE_URL` via `src/utils/backendBase.js` (`getBackendBase`, `buildBackendUrl`).

## Running Workflows (API)
1) Create: POST `/api/orchestrator/workflow/create`
   - Body: `{ "workflow_name": "taostats_scrape_to_csv", "parameters": { ... }, "enable_real_time_updates": true }`
2) Execute steps: POST `/api/orchestrator/workflow/execute-step` with `{ workflow_id, step_number }` until `status = completed`.
3) Status: GET `/api/orchestrator/workflow/{workflow_id}/status` or subscribe to `workflow_progress` via Socket.IO.

## Direct Agent Commands
- Use: POST `/api/orchestrator/agent/execute` with `{ agent_name, command, parameters }`.
- Examples:
  - `stake_agent.btcli_stake_add { netuid, amount }`
  - `analysis_agent.quick_returns_summary { scope, timeframe, res_hint }`
  - `taostats_agent.taostats_scrape_subnets { crawl_all, subnet_ids, out_csv_path }`

## Tips & Conventions
- JSON output: Most templates standardize outputs for the UI (`output_format: json`).
- Streaming: Enable workflow streaming to see `workflow_progress` events in the UI.
- Permissions: Wallet writes are gated by env (`DISCORD_STAKE_WRITE_ADMIN_USER_IDS` etc.). UI will prompt for confirmation on risky inputs; backend enforces.
- Troubleshooting: Check `logs/server.log` and `logs/orchestrator.log`. For alerts, see `logs/all_subnet_alert.log`.

---
Last reviewed: 2025-09-08

