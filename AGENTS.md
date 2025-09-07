# Repository Guidelines

## Project Structure & Module Organization
- `agents/`: Multi‑agent logic (staking, strategies, data, orchestrator).
- `tools/`: Bittensor helpers, analytics, rate limiting utilities.
- `server/`: Flask API (entry: `server/app_enhanced.py`).
- `react_ui/`: CRA dashboard and orchestration UI.
- `config/`: Centralized env/config (`config/config.py`).
- `tests/`: Unit/integration tests; supports repo‑root `test_*.py`.
- `data/`, `logs/`: Inputs/outputs and runtime logs (see `logs/orchestrator.log`).

## Build, Test, and Development Commands
- Backend: `./start_backend.sh` — sets up venv, installs deps, runs Flask on `:5001`.
- Frontend: `./start_frontend.sh` — installs npm deps, runs UI on `:3000`.
- Tests (all): `python -m unittest -v`.
- Tests (single file): `python -m unittest tests/test_config_manager.py`.
- Alt editable install: `python -m venv .venv && source .venv/bin/activate && pip install -e .`.

## Coding Style & Naming Conventions
- Python: PEP 8, 4‑space indent; prefer type hints where practical.
- Names: files/modules `lower_snake`; classes `CamelCase`; funcs/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging: module‑level loggers only (no prints); write structured messages to `logs/`.
- Keep changes minimal and focused; mirror existing patterns.

## Testing Guidelines
- Framework: Python `unittest`; deterministic tests with mocked I/O, wallets, and network.
- Naming: `tests/test_<module>.py`, classes `Test<Class>`, methods `test_*`.
- Run: `python -m unittest -v` (or target files as above).
- Scope: cover orchestrator flows, config loading, and API endpoints; avoid external side effects.

## Commit & Pull Request Guidelines
- Commits: imperative subject with optional scope, e.g., `agents: improve stake error handling`.
- PRs: include description, rationale, testing notes; link issues; screenshots/GIFs for UI changes.
- Requirements: tests pass; update docs when APIs or flows change; never commit secrets.

## Security & Configuration Tips
- Configure via `.env` loaded by `config/config.py`.
- Required keys: `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, `OLLAMA_MODEL`.
- Discord controls: `DISCORD_ADMIN_USER_IDS`, `DISCORD_STAKE_WRITE_ADMIN_USER_IDS` (CSV).
- Troubleshooting: ensure `logs/logging_config.py` exists; inspect `logs/orchestrator.log`.
- Rate limits: `tools/api_rate_manager.py` handles backoff; avoid rapid polling.

