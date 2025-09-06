# Discord Bot Integration

This repository includes a Discord bot that lets you chat with the orchestrator, trigger data refresh/backfills, and run staking operations — all from Discord.

## Features
- Natural chat: Mention the bot or DM it to talk to the orchestrator (`/api/chat`).
- Threads: Optional auto-thread per conversation to keep context tidy.
- Card UI: All outputs use consistent, readable embed “cards” with optional buttons (e.g., Open Returns).
- OHLC snapshots: Hourly service with alerts; manual run via `/services_ohlc_run_now` (admin).
- Backfills: Preset or custom; posted as cards with stats and quick actions.
- Staking: Quotes and read-only portfolio cards; write ops stay gated.
- Health: `/services` shows backend status; `/presets` lists backfill presets.
- Admin-only + DM-only: Lock sensitive ops; allow safe CSV exports to any user with guardrails.
- Logs: Optional #bot-logs channel with structured embeds for commands/errors.

## Slash Commands
- General: `/bot_help`, `/status`, `/whoami`, `/config`, `/agent`
- Services & alerts: `/services`, `/alerts`, `/services_ohlc_run_now` (admin), `/alerts_run_now` (admin)
- Backfills: `/presets`, `/preset_backfill`, `/preset_backfill_auto`, `/backfill`
- Portfolio & returns: `/portfolio`, `/returns`, `/returns_csv`
- Live data & quotes: `/subnets_live`, `/stake_quote`, `/unstake_quote`
- Database: `/db_schema`, `/db_stats`, `/db_export_csv`
- Retry/API health: `/retry_status`

### Commands Reference

| Command | Category | Description | Key Options | Notes |
|---|---|---|---|---|
| `/bot_help` | General | Show command reference | — | Card output |
| `/status` | General | Bot status | — | Card output |
| `/whoami` | General | Show your Discord user ID | — | — |
| `/config` | General | Bot config (no secrets) | — | Card output |
| `/agent` | General | Run agent command | `agent_name`, `command`, `params_json` | Autocomplete for agent/command, params templates |
| `/services` | Services | Backend and services status | — | Card output |
| `/alerts` | Alerts | Alert services status; optional manual run | `run=portfolio|all|both` | Admin required to run |
| `/services_ohlc_run_now` | Services | Trigger OHLC-minute run now | — | Admin-only |
| `/alerts_run_now` | Alerts | Run All-Subnets alert now | — | Admin-only |
| `/presets` | Backfill | List OHLC presets | — | Card output |
| `/preset_backfill` | Backfill | Backfill via preset (choices) | `preset`, `netuids` | Card output + actions |
| `/preset_backfill_auto` | Backfill | Backfill via preset (dynamic) | `preset_name`, `netuids` | Autocomplete from backend |
| `/backfill` | Backfill | Custom backfill (modal) | hours, res, netuids | Card output + actions |
| `/portfolio` | Portfolio | Portfolio summary | — | Card + Open Returns button |
| `/returns` | Returns | Quick returns summary | `scope`, `res_hint`, `top_n`, `mode` | Card + Show More + Open Returns |
| `/returns_csv` | Returns | Export returns to CSV | `scope`, `res_hint`, `top_n`, `mode` | Writes `data/exports/…`, size‑cap ~8 MiB |
| `/subnets_live` | Live | Top subnets by TAO/α | `top_n`, `min_alpha_reserve` | Card output |
| `/stake_quote` | Quotes | Quote α out for TAO in | `netuid`, `tao_amount`, `fee` | Card output; netuid autocomplete |
| `/unstake_quote` | Quotes | Quote TAO out for α in | `netuid`, `alpha_amount`, `fee` | Card output; netuid autocomplete |
| `/db_schema` | Database | DB schema | `db_path`, `table_name?` | Autocomplete db/tables; card output |
| `/db_stats` | Database | Table statistics | `db_path`, `table_name`, `include_distributions` | Card output |
| `/db_export_csv` | Database | Export table to CSV | `db_path`, `table_name`, `output_path?` | Non‑admins allowed; path under `data/`, size‑cap |
| `/retry_status` | Retry/API | Retry queue + API usage | `hours` | Card output |
| `/subnets_live_csv` | Live | CSV snapshot of live subnets | `filename?` | Writes under `data/subnetsCurrent/`, sends file |

Notes:
- `/returns` uses cards with top sections and adds a “Show More” button when many rows exist.
- `/returns_csv` writes to `data/exports/` and sends the CSV (size‑capped ~8 MiB).
- `/db_export_csv` is allowed for non‑admins with guardrails (path under `data/`, size cap).

## Key Environment Variables
- Core: `ENABLE_DISCORD_BOT`, `DISCORD_TOKEN`, `BACKEND_BASE_URL` (default `http://127.0.0.1:5001`).
- UX: `DISCORD_CREATE_THREADS=1`, `COMMAND_RATE_LIMIT_SECONDS=2`, `DISCORD_SESSION_PATH=data/bot_sessions.json`, `VERBOSE_TOOL_CALLS=1`.
- Security:
  - `DISCORD_ADMIN_USER_IDS=711687371325964288` (admin‑only for all actions)
  - `DISCORD_STAKE_WRITE_ADMIN_USER_IDS=<admin_id>` (only these can do stake add/remove, balance)
  - `DISCORD_SENSITIVE_DM_ONLY=1` (DM‑only for stake/backfills)
- Optional: `DISCORD_LOG_CHANNEL_ID`, `DISCORD_ALERT_DM_USER_ID`, `DISCORD_ALLOWED_GUILDS`, `DISCORD_ALLOWED_CHANNELS`, `DISCORD_ALLOWED_ROLES`.

## Notes on Security and Access
- When `DISCORD_ADMIN_USER_IDS` is set, only those users can chat with or command the bot.
- When `DISCORD_SENSITIVE_DM_ONLY=1`, sensitive commands (`/stake`, `/backfill`, preset backfills) only work in DMs.
- You can further restrict scope with guild/channel/role allowlists if needed.

## Notes
- Enable “Message Content Intent” for the bot in Discord Developer Portal.
- Find your Discord User ID: enable Developer Mode → right-click your username → Copy ID.
- The OHLC service runs on the hour and is restart-safe; manual backfills don’t disturb alignment.
