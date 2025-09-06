# Repository Guidelines

## Project Structure & Module Organization
- `agents/`: Multi‑agent logic (staking, strategy, data, orchestrator).
- `tools/`: Bittensor helpers, analytics, rate limiting.
- `server/`: Flask API; main app in `server/app_enhanced.py`.
- `react_ui/`: CRA dashboard and orchestration UI.
- `config/`: Centralized environment/config manager (`config/config.py`).
- `tests/`: Unit/integration tests; also supports repo‑root `test_*.py`.
- `data/`, `logs/`: Inputs/outputs and runtime logs; see `logs/orchestrator.log`.

## Build, Test, and Development Commands
- Backend: `./start_backend.sh` — creates venv, installs deps, runs Flask on `:5001`.
- Frontend: `./start_frontend.sh` — installs npm deps, runs UI on `:3000`.
- Tests (all): `python -m unittest -v`.
- Tests (single file): `python -m unittest tests/test_config_manager.py`.
- Alt setup: `python -m venv .venv && source .venv/bin/activate && pip install -e .` (or `uv sync`).

## Coding Style & Naming Conventions
- Python: PEP 8, 4‑space indent; add type hints where practical.
- Names: files/modules `lower_snake`; classes `CamelCase`; funcs/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging: module‑level loggers; avoid prints; structured messages to `logs/`.
- Frontend: CRA defaults; functional components with hooks; follow existing naming.

## Testing Guidelines
- Framework: Python `unittest`.
- Naming: `tests/test_<module>.py`; classes `Test<Class>`; methods `test_*`.
- Focus: critical paths in `agents/`, `config/`, `tools/` (env handling, orchestration, staking ops).
- Deterministic tests: mock I/O, wallets, and network.

## Commit & Pull Request Guidelines
- Commits: imperative subject with optional scope, e.g., `agents: improve stake error handling`.
- PRs: clear description, rationale, testing notes; link issues; screenshots/GIFs for UI changes.
- Requirements: tests pass; no secrets in diffs; update `docs/` when APIs or flows change.

## Security & Configuration Tips
- Configure via `.env` loaded by `config/config.py`.
- Required keys: `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, `OLLAMA_MODEL`.
- Discord controls: `DISCORD_ADMIN_USER_IDS`, `DISCORD_STAKE_WRITE_ADMIN_USER_IDS` (CSV of IDs).
- Never commit secrets; use stable mocks in tests.

## Troubleshooting & Notes
- Orchestrator: ensure `logs/logging_config.py` exists and `.env` is populated; check `logs/orchestrator.log`.
- Backend without UI: `/favicon.ico` returns 204; start UI via `./start_frontend.sh`.
- Rate limits: `tools/api_rate_manager.py` backs off; avoid rapid polling.

