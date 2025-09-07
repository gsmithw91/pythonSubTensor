# Native Setup (Ubuntu/WSL)

This guide covers running the backend and frontend natively without Docker, with `uv` for fast, reproducible Python installs.

## Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- (Optional, recommended) `uv` for Python dependency management
  - Install: `pipx install uv` or `pip install uv`
- Ollama running locally if using LLM features
- (Optional) Bittensor / `btcli` installed if using staking tools

## Environment
- Copy `.env` to project root and set:
  - `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`
  - `OLLAMA_MODEL`, `OLLAMA_MODEL_SIMPLE`, `OLLAMA_MODEL_COMPLEX`, `OLLAMA_VISION_MODEL`
  - `FLASK_DEBUG=1`, `FLASK_ENV=development` (for dev)

## Backend (Flask API)
```
chmod +x start_backend.sh
./start_backend.sh
```
What the script does:
- Creates `.venv` (using `uv venv` if available; falls back to `python -m venv`)
- Activates `.venv` (fails fast if not active)
- Installs project deps from `pyproject.toml` (prefers `uv sync`; falls back to `pip install -e .`)
- Starts `server/app_enhanced.py` on `:5001`

Validate venv:
```
which python3
python -c "import sys; print(sys.prefix)"
```
Should point to `<repo>/.venv`.

## Getting Started: Discord Bot
- Configure `.env` with `ENABLE_DISCORD_BOT=1` and `DISCORD_TOKEN=...`.
- Optional: lock usage to your account with `DISCORD_ADMIN_USER_IDS=<your_discord_id>`.
- Start backend: `./start_backend.sh` (the bot runs inside the backend process).
- In Discord, mention the bot or try slash commands like `/help`, `/presets`, `/services`.
- Full guide: see `docs/DISCORD_BOT.md` and `docs/RECENT_UPDATES.md`.

## Staking & Backfills (HTTP + Discord)

- HTTP (curl) examples:
  - Immediate OHLC cycle (run-now):
    `curl -X POST http://127.0.0.1:5001/api/services/ohlc-minute/run-now`
  - Backfill (all subnets, last 6h at 1h):
    `curl -X POST http://127.0.0.1:5001/api/services/ohlc/backfill -H "Content-Type: application/json" -d '{"hours_from_end":6,"res":"1h"}'`
  - Backfill (specific subnets 62,83,93 at 1m for 2h):
    `curl -X POST http://127.0.0.1:5001/api/services/ohlc/backfill -H "Content-Type: application/json" -d '{"netuids":[62,83,93],"hours_from_end":2,"res":"1m"}'`
  - Presets (list):
    `curl http://127.0.0.1:5001/api/services/ohlc/backfill/presets`
  - Preset backfill (last_24h_1h):
    `curl -X POST http://127.0.0.1:5001/api/services/ohlc/backfill/preset -H "Content-Type: application/json" -d '{"preset":"last_24h_1h"}'`

- Discord commands:
  - Backfills: `/presets`, `/preset_backfill`, `/preset_backfill_auto`, `/backfill`
  - Staking: `/stake` (modal) or `/stake_quick` (with netuid autocomplete)
  - Health: `/services`
  - Notes: If `DISCORD_SENSITIVE_DM_ONLY=1`, run stake/backfills in DMs. All actions can be admin-only via `DISCORD_ADMIN_USER_IDS`.

## Frontend (React)
```
chmod +x start_frontend.sh
./start_frontend.sh
```
Serves on `http://localhost:3000`. The UI reads `REACT_APP_BACKEND_BASE_URL` for API calls and links (fallback: switch `:3000` → `:5001`). Ensure your backend is reachable at that base (e.g., `http://127.0.0.1:5001`).

## Wallets and btcli (optional)
- Keep wallets at `~/.bittensor/wallets`
- Ensure `btcli` is available (install `bittensor` in your venv if needed):
  - `.venv/bin/pip install bittensor`
  - `.venv/bin/btcli wallet list`

## Faster installs with uv
- `uv venv .venv` — creates the venv
- `uv sync` — installs deps from `pyproject.toml` using `uv.lock` if present

## Troubleshooting
- If the backend fails to start, check `.venv` activation and dependency install (`uv sync` or `pip install -e .`).
- If the frontend can’t reach the backend, make sure `:5001` is free and `start_backend.sh` is running.
