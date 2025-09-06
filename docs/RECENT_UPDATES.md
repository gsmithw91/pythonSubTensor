# Recent Updates (Discord Bot, OHLC Service, Agents)

This document summarizes the latest enhancements to the Discord bot, OHLC service, and agents so you can see what changed at a glance.

## Discord Bot
- Natural chat and threads: Mention the bot or DM to chat; optional auto-thread per conversation (DISCORD_CREATE_THREADS=1).
- Admin-only & DM-only:
  - All actions limited to `DISCORD_ADMIN_USER_IDS` when set.
  - Sensitive commands (`/stake`, `/backfill`, `/preset_backfill`) enforce DM-only if `DISCORD_SENSITIVE_DM_ONLY=1`.
- Card UI: All outputs now use consistent embeds with optional buttons (Open Returns, etc.).
- Interactive commands (highlights):
  - General: `/help`, `/status`, `/whoami`, `/config`, `/agent`
  - Services & Alerts: `/services`, `/alerts`, `/services_ohlc_run_now` (admin), `/alerts_run_now` (admin)
  - Backfills: `/presets`, `/preset_backfill`, `/preset_backfill_auto`, `/backfill`
  - Portfolio & Returns: `/portfolio`, `/returns` (cards with Show More), `/returns_csv`
  - Live Data & Quotes: `/subnets_live`, `/stake_quote`, `/unstake_quote`
  - Database: `/db_schema`, `/db_stats`, `/db_export_csv` (guardrails under `data/`, size cap)
  - Retry/API: `/retry_status`
- Autocomplete: agent names and commands (/agent), netuids (/stake_quote, /unstake_quote, /stake_quick), presets (/preset_backfill_auto), db paths and tables (/db_schema, /db_stats, /db_export_csv).
- Logs & metrics: optional #bot-logs channel (`DISCORD_LOG_CHANNEL_ID`) for structured command/error embeds; basic counters visible in `/api/services/discord-bot/status`.

Key env:
- `ENABLE_DISCORD_BOT`, `DISCORD_TOKEN`, `BACKEND_BASE_URL`
- `DISCORD_CREATE_THREADS`, `COMMAND_RATE_LIMIT_SECONDS`, `DISCORD_SESSION_PATH`, `VERBOSE_TOOL_CALLS`
- `DISCORD_ADMIN_USER_IDS`, `DISCORD_SENSITIVE_DM_ONLY`
- Optional: `DISCORD_LOG_CHANNEL_ID`, `DISCORD_ALERT_DM_USER_ID`, `DISCORD_ALLOWED_*`, `DISCORD_STAKE_WRITE_ADMIN_USER_IDS`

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

## Planned Next: Docs API Endpoints
- Goals: expose repository docs via backend routes for programmatic consumption and UI embedding.
- Proposed endpoints:
  - `GET /api/docs` → index of docs (name, title, path, brief summary)
  - `GET /api/docs/<name>` → return content; support `?format=md|json|html` (default `md`)
  - `GET /api/docs/search?q=<term>` → simple full‑text search across docs
- Implementation outline:
  - Add a docs registry that scans `docs/` for `*.md` on startup; cache file metadata (path, mtime, title)
  - Add handlers in `server/app_enhanced.py` to read files safely within `docs/` subtree (no traversal)
  - Optional HTML render using a lightweight Markdown renderer (feature‑gated; fallback to raw MD)
  - Include ETag/If‑Modified‑Since headers to reduce bandwidth; simple in‑memory cache by mtime
  - Unit tests for index, document fetch, and query param handling
