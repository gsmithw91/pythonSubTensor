# Repository Guidelines (Single Source of Truth)

This is the canonical contributor guide for this repository. Use it as your first stop for structure, setup, commands, style, testing, PRs, and configuration. Other docs provide deeper context and examples; if anything conflicts, defer to this document.

## Project Structure
- `agents/` — multi‑agent logic (staking, strategies, data, orchestration)
- `tools/` — Bittensor helpers, analytics, rate limiting
- `server/` — Flask API; entrypoint `server/app_enhanced.py`
- `react_ui/` — CRA dashboard/orchestration UI
- `config/` — env + configuration (`config/config.py`)
- `tests/` — `unittest` suite (`tests/test_*.py`)
- `data/`, `logs/` — data outputs and runtime logs (`logs/orchestrator.log`)

## Setup & Common Commands
- Dev install (editable): `python -m venv .venv && source .venv/bin/activate && pip install -e .`
- Backend: `./start_backend.sh` — creates venv, installs deps, runs Flask on `:5001`.
- Frontend: `./start_frontend.sh` — installs npm deps, runs UI on `:3000`.
- Tests (all): `python -m unittest -v`. Single test: `python -m unittest tests/test_config_manager.py`.
- Environment: copy `.env.example` → `.env`; see keys below.

## Style & Conventions
- PEP 8; 4‑space indentation; prefer type hints.
- Naming: files/modules `lower_snake`; classes `CamelCase`; funcs/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging only: configure module loggers; no `print`. See `logs/logging_config.py`; runtime logs in `logs/`.
- Keep changes minimal and aligned with existing patterns; avoid drive‑by refactors.

## Testing
- Framework: `unittest`. Keep tests deterministic; mock filesystem, wallets, and network I/O.
- Naming: `tests/test_<module>.py`, classes `Test<Class>`, methods `test_*`.
- Run: `python -m unittest -v` before PRs. Avoid side effects; clean temp files.

## Commits & PRs
- Commits: imperative subject with optional scope, e.g., `agents: improve stake error handling`.
- PRs: include description, rationale, testing notes; link issues. Add screenshots/GIFs for UI changes.
- Requirements: tests pass; update docs when APIs/flows change; never commit secrets.

## Security & Configuration
- Configure via `.env` loaded by `config/config.py`.
- Required keys: `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, `OLLAMA_MODEL`.
- Discord: `DISCORD_ADMIN_USER_IDS`, `DISCORD_STAKE_WRITE_ADMIN_USER_IDS` (CSV). Optional: `DISCORD_LOG_CHANNEL_ID`.
- Troubleshooting: ensure `logs/logging_config.py` exists; inspect `logs/orchestrator.log`.
- Rate limiting/backoff: use `tools/api_rate_manager.py`; avoid rapid polling.

## Where To Read More
- Orchestrator/API: [ENHANCED_ORCHESTRATOR_API.md](ENHANCED_ORCHESTRATOR_API.md)
- Services & workflows: [ServicesGuide.md](ServicesGuide.md), [WORKFLOWS.md](WORKFLOWS.md)
- Discord bot: [DISCORD_BOT.md](DISCORD_BOT.md)
- Frontend UI: [FRONTEND_UI_DESIGN_GUIDE.md](FRONTEND_UI_DESIGN_GUIDE.md)
- Agents & tools: [AGENTS_AND_TOOLS_REFERENCE.md](AGENTS_AND_TOOLS_REFERENCE.md)

---
Last reviewed: 2025-09-08
