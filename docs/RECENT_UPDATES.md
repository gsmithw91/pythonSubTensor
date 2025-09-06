# Recent Updates (Discord Bot, OHLC Service, Agents)

This document summarizes the latest enhancements to the Discord bot, OHLC service, and agents so you can see what changed at a glance.

## Discord Bot
- Natural chat and threads: Mention the bot or DM to chat; optional auto-thread per conversation (DISCORD_CREATE_THREADS=1).
- Admin-only & DM-only:
  - All actions limited to `DISCORD_ADMIN_USER_IDS` when set.
  - Sensitive commands (`/stake`, `/backfill`, `/preset_backfill`) enforce DM-only if `DISCORD_SENSITIVE_DM_ONLY=1`.
- Embeds + buttons: OHLC cycle and backfill results post rich embeds with quick links (Service Status, Presets).
- Interactive commands:
  - `/help`, `/whoami`, `/config`, `/services`
  - `/presets` (list), `/preset_backfill` (choices), `/preset_backfill_auto` (dynamic autocomplete)
  - `/backfill` (modal for hours/res/netuids)
  - `/stake` (modal) and `/stake_quick` (with netuid autocomplete)
  - `/agent` (run any agent command with JSON params)
- Autocomplete: agent names and commands (/agent), netuids (/stake_quick), presets (/preset_backfill_auto).
- Logs & metrics: optional #bot-logs channel (`DISCORD_LOG_CHANNEL_ID`) for structured command/error embeds; basic counters visible in `/api/services/discord-bot/status`.

Key env:
- `ENABLE_DISCORD_BOT`, `DISCORD_TOKEN`, `BACKEND_BASE_URL`
- `DISCORD_CREATE_THREADS`, `COMMAND_RATE_LIMIT_SECONDS`, `DISCORD_SESSION_PATH`, `VERBOSE_TOOL_CALLS`
- `DISCORD_ADMIN_USER_IDS`, `DISCORD_SENSITIVE_DM_ONLY`
- Optional: `DISCORD_LOG_CHANNEL_ID`, `DISCORD_ALERT_DM_USER_ID`, `DISCORD_ALLOWED_*`

See docs/DISCORD_BOT.md for a complete command list and env details.

## OHLC Minute Service
- Hourly alignment and restart safety:
  - Aligns runs to top-of-hour; persists `last_run` to avoid duplicate runs after restart.
  - Configurable with `OHLC_ALIGN_TO_HOUR=1`, `OHLC_STATE_PATH`.
- Snapshot + DB import each cycle:
  - Copies CSVs to `data/servicesnapshots/ohlc_minute_<ts>/` and appends to `data/market_data.db` table `subnet_ohlc_minute`.
- New endpoints:
  - `POST /api/services/ohlc-minute/run-now` — trigger an immediate run.
  - `POST /api/services/ohlc/backfill` — flexible backfill (netuids/hours/res, merge_to_db, snapshot).
  - `POST /api/services/ohlc/backfill/preset` — preset backfills.
  - `GET /api/services/ohlc/backfill/presets` — discover presets.
- `/api/status` now includes a concise OHLC service summary.

## Agents & Tools
- Service client tools (tools/tools_services_client.py):
  - `run_ohlc_now()`, `backfill_ohlc()`
  - LangChain tools: `ohlc_run_now_tool`, `ohlc_backfill_tool`, `ohlc_backfill_preset_tool`, `ohlc_list_presets_tool`
- Added to agents:
  - Subnet Data, Data Loader, Strategy agents can now refresh/backfill data directly via the tools above.
- Orchestrator prompt updates:
  - Added few-shot examples to encourage delegating data refresh with presets, backfills, and run-now.

## Stake Logging & Portfolio
- Logging: Fixed false negatives in stake operation logs when commands return parsed dicts without return codes.
- Guard: Added explicit RecursionError handling in `get_portfolio_status` to avoid cascading failures and provide a clean error payload.

## Quick Setup Reminders
- `.env`: set `DISCORD_ADMIN_USER_IDS=<your_id>` to restrict all commands to your account; use `/whoami` to confirm your ID.
- Ensure `Message Content Intent` is enabled for the bot in Discord Developer Portal.
- Default backend: `BACKEND_BASE_URL=http://127.0.0.1:5001`

