# Discord Bot Integration

This repository includes a Discord bot that lets you chat with the orchestrator, trigger data refresh/backfills, and run staking operations — all from Discord.

## Features
- Natural chat: Mention the bot or DM it to talk to the orchestrator (`/api/chat`).
- Threads: Optional auto-thread per conversation to keep context tidy.
- OHLC snapshots: Hourly service with alerts posted as rich embeds (files/rows/imported) and quick-action buttons.
- Backfills: Run preset or custom OHLC backfills; results posted as embeds.
- Stake modal: Guided form to stake TAO to a subnet.
- Health: `/services` shows backend status; `/presets` lists backfill presets.
- Admin-only + DM-only: Lock all actions to specific user IDs; restrict sensitive commands to DMs.
- Logs: Optional #bot-logs channel with structured embeds for commands/errors.

## Slash Commands
- `/help` – Command reference and examples.
- `/whoami` – Echo your Discord user ID.
- `/config` – Show bot config flags (no secrets).
- `/presets` – List available backfill presets (name, hours, res, description).
- `/preset_backfill` – Backfill using a preset (choice list).
- `/preset_backfill_auto` – Backfill using a preset (dynamic autocomplete from backend).
- `/backfill` – Modal to enter hours/res/netuids (CSV) for custom backfill.
- `/stake` – Modal to stake TAO (netuid/amount; optional wallet/hotkey).
- `/stake_quick` – Quick stake with slash options and netuid autocomplete.
- `/agent` – Run an agent command with JSON params.
- `/portfolio` – Get portfolio status via `stake_agent`.
- `/services` – Embed with server, OHLC, and bot status.

## Key Environment Variables
- Core: `ENABLE_DISCORD_BOT`, `DISCORD_TOKEN`, `BACKEND_BASE_URL` (default `http://127.0.0.1:5001`).
- UX: `DISCORD_CREATE_THREADS=1`, `COMMAND_RATE_LIMIT_SECONDS=2`, `DISCORD_SESSION_PATH=data/bot_sessions.json`, `VERBOSE_TOOL_CALLS=1`.
- Security: `DISCORD_ADMIN_USER_IDS=711687371325964288` (admin-only for all actions), `DISCORD_SENSITIVE_DM_ONLY=1` (DM-only for stake/backfills).
- Optional: `DISCORD_LOG_CHANNEL_ID`, `DISCORD_ALERT_DM_USER_ID`, `DISCORD_ALLOWED_GUILDS`, `DISCORD_ALLOWED_CHANNELS`, `DISCORD_ALLOWED_ROLES`.

## Notes on Security and Access
- When `DISCORD_ADMIN_USER_IDS` is set, only those users can chat with or command the bot.
- When `DISCORD_SENSITIVE_DM_ONLY=1`, sensitive commands (`/stake`, `/backfill`, preset backfills) only work in DMs.
- You can further restrict scope with guild/channel/role allowlists if needed.

## Notes
- Enable “Message Content Intent” for the bot in Discord Developer Portal.
- Find your Discord User ID: enable Developer Mode → right-click your username → Copy ID.
- The OHLC service runs on the hour and is restart-safe; manual backfills don’t disturb alignment.
