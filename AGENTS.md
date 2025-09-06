# Repository Guidelines

## Project Structure & Module Organization
- `agents/`: Multi‑agent logic (staking, strategy, data, orchestrator).
- `tools/`: Bittensor + analytics helpers used by agents.
- `server/`: Flask API; main app in `server/app_enhanced.py`.
- `react_ui/`: CRA dashboard and orchestration UI.
- `config/`: Centralized env/config manager (`config/config.py`).
- `tests/`: Unit/integration tests; also supports repo‑root `test_*.py`.
- `data/`, `logs/`: Inputs/outputs and runtime logs.
- `docs/`, `scripts/`, `start_*.sh`: Reference and helpers.

## Build, Test, and Development Commands
- `./start_backend.sh`: Create venv, install deps (`uv sync` or `pip install -e .`), run Flask on `:5001`.
- `./start_frontend.sh`: Install npm deps and run UI on `:3000`.
- `python -m unittest -v`: Discover and run Python tests in `tests/` and `test_*.py`.
- Alt setup: `python -m venv .venv && source .venv/bin/activate && pip install -e .` (or `uv sync`).

## Coding Style & Naming Conventions
- Python: PEP 8, 4‑space indent; add type hints where practical.
- Names: files/modules `lower_snake`; classes `CamelCase`; functions/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging: module‑level loggers; structured messages over prints (see `logs/`).
- Frontend: CRA defaults; functional components with hooks; follow existing naming.

## Testing Guidelines
- Framework: Python `unittest`.
- Naming: `test_<module>.py`; classes `Test<Class>`; methods `test_*`.
- Focus: critical paths in `agents/`, `config/`, `tools/` (env handling, orchestration, staking ops).
- Run: `python -m unittest -v` or a file, e.g., `python -m unittest tests/test_config_manager.py`.

## Commit & Pull Request Guidelines
- Commits: imperative subject, optional scope (e.g., `agents: improve stake error handling`).
- PRs: clear description, rationale, testing notes; link issues; add screenshots/GIFs for UI changes.
- Requirements: tests pass; no secrets in diffs; update `docs/` when APIs or flows change.

## Security & Configuration Tips
- Configure via `.env` loaded by `config/config.py`.
- Required keys: `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, `OLLAMA_MODEL`.
- Example: `BTCLI_PASSWORD=...`, `COLDKEY_WALLET_NAME=MyWallet`, `HOTKEY_WALLET_NAME=MyHotkey`, `OLLAMA_MODEL=gpt-oss:20b`.
- Never commit secrets; prefer stable mocks in tests.
- Discord access: control bot access with `DISCORD_ADMIN_USER_IDS` and restrict stake write/balance commands to `DISCORD_STAKE_WRITE_ADMIN_USER_IDS` (CSV of IDs). Others can run non-stake agent commands via `/agent`.

## Troubleshooting & Notes
- Orchestrator not ready: ensure `logs/logging_config.py` exists (provided) and `.env` is populated; check `logs/orchestrator.log`.
- 404/500 on `/favicon.ico`: backend now returns 204 when no favicon is present; run frontend via `./start_frontend.sh` for assets.
- API 429 rate limits: retries are handled by `tools/api_rate_manager.py`; avoid rapid polling in local tests.
- Discord voice warning: PyNaCl is optional; safe to ignore if voice not used.
