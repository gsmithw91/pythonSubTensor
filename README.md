# Bittensor Multi‑Agent Orchestrator + Discord Bot

This repository hosts a multi‑agent backend (Flask + LangGraph/LangChain) with data tools, an hourly OHLC service, and an optional Discord bot UI for natural chat, data refresh, and staking.

## Quick Start
- Backend: `./start_backend.sh`
- Frontend (optional): `./start_frontend.sh`
- Tests: `python -m unittest -v`

## Key Docs
- Discord Bot: `docs/DISCORD_BOT.md`
- Recent Updates: `docs/RECENT_UPDATES.md`
- Native Setup: `docs/SETUP_NATIVE.md`
 - Assets: `docs/ASSETS.md`
 - Planning: `docs/POTENTIAL_AGENTS_SERVICES.md`, `docs/AGENT_PROPOSAL_TEMPLATE.md`
 - Alerts Router: `docs/ALERTS_ROUTER.md`
 - Backtest Agent: `docs/BACKTEST_AGENT.md`

## Highlights
- Orchestrator: delegates to specialized agents (data loader, strategy, stake, analysis, decision, database).
- OHLC Service: hourly, restart‑safe, snapshots + DB import; manual run/backfill endpoints.
- Discord Bot: natural chat, threads, embeds, interactive forms, admin‑only + DM‑only controls.

## Environment
See `.env` template guidance in docs. Minimal for Discord bot:
```
ENABLE_DISCORD_BOT=1
DISCORD_TOKEN=your_bot_token
BACKEND_BASE_URL=http://127.0.0.1:5001
```

For data and staking, add `OHLC_*` keys and wallet settings as needed.
