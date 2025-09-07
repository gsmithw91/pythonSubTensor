# Repository Guidelines

## Project Structure & Module Organization
- `agents/`: Multi‑agent logic (staking, strategies, data, orchestrator).
- `tools/`: Bittensor helpers, analytics, rate limiting utilities.
- `server/`: Flask API (entry: `server/app_enhanced.py`).
- `react_ui/`: CRA dashboard and orchestration UI.
- `config/`: Centralized env/config (`config/config.py`).
- `tests/`: Unit/integration tests; supports repo‑root `test_*.py`.
- `data/`, `logs/`: Inputs/outputs and runtime logs (`logs/orchestrator.log`).

## Build, Test, and Development Commands
- `./start_backend.sh`: Sets up venv, installs deps, runs Flask on `:5001`.
- `./start_frontend.sh`: Installs npm deps, runs UI on `:3000`.
- `python -m unittest -v`: Run all tests.
- `python -m unittest tests/test_config_manager.py`: Run a single test file.
- `python -m venv .venv && source .venv/bin/activate && pip install -e .`: Editable install for local dev.

## Coding Style & Naming Conventions
- Python PEP 8, 4‑space indent; prefer type hints where practical.
- Names: files/modules `lower_snake`; classes `CamelCase`; funcs/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging only: module‑level loggers; no prints. Write structured logs to `logs/`.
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

