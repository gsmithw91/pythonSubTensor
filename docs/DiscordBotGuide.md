# Discord Bot Guide

This guide covers configuring and using the Discord bot integrated with the orchestrator and sub‑agents.

## Setup & Configuration
- Enable: set `ENABLE_DISCORD_BOT=1` in `.env`.
- Token: `DISCORD_BOT_TOKEN` (or `DISCORD_TOKEN`).
- Optional access control:
  - `DISCORD_ALLOWED_GUILDS`, `DISCORD_ALLOWED_CHANNELS` (comma‑sep ids)
  - `DISCORD_ADMIN_ROLE`, `DISCORD_ADMIN_USER_IDS`
  - `DISCORD_SENSITIVE_DM_ONLY=1` to restrict sensitive ops to DMs
- Logging/alerts:
  - `DISCORD_LOG_CHANNEL_ID` for embedded activity logs
- Timeouts:
  - `ORCHESTRATOR_CHAT_TIMEOUT_SECONDS` (backend, default 120)
  - `DISCORD_CHAT_TIMEOUT_SECONDS` (bot, default follows backend+buffer)

## Slash Commands
- General: `/bot_help`, `/status`, `/whoami`, `/config`, `/agent`
- Services & Alerts: `/services`, `/alerts`, `/services_ohlc_run_now` (admin), `/alerts_run_now` (admin)
- Backfills: `/presets`, `/preset_backfill`, `/preset_backfill_auto`, `/backfill`
- Portfolio & Returns: `/portfolio`, `/returns`, `/returns_csv`
- Live Data & Quotes: `/subnets_live`, `/stake_quote`, `/unstake_quote`
- Database: `/db_schema`, `/db_stats`, `/db_export_csv`
- Retry/API: `/retry_status`

## Orchestrator Integration
- The bot invokes orchestrator tools (execute_agent_command) for multi‑agent flows.
- For fast, structured results (/portfolio, /returns), it calls tools directly to avoid LLM latency.
- Outputs use a consistent Card UI (embeds + optional buttons).
- Errors and key actions appear as embeds in the log channel (if configured).

## Tips
- Long runs: increase chat timeout envs for complex workflows.
- Security: use allowlists/admin gating in shared servers; stake write admin IDs via `DISCORD_STAKE_WRITE_ADMIN_USER_IDS`.
- CSV: `/returns_csv`, `/db_export_csv`, `/subnets_live_csv` write under `data/` and enforce a size cap before sending.
- Monitoring: use `/services` and `GET /api/status` for backend health.
