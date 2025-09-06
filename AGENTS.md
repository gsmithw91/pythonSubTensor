# Repository Guidelines

This guide helps contributors work efficiently in this repository. Keep changes small, well‑tested, and documented.

## Project Structure & Module Organization
- `agents/`: Multi‑agent logic (staking, strategy, data, orchestrator).
- `tools/`: Bittensor + analytics helpers used by agents.
- `server/`: Flask API (`app_enhanced.py`) exposing agent workflows.
- `react_ui/`: CRA frontend for dashboard/orchestration.
- `config/`: Centralized env/config manager (`config.py`).
- `tests/`: Unit/integration tests; `test_*.py` can also live at repo root.
- `data/`, `logs/`: Inputs/outputs and runtime logs.
- `docs/`, `scripts/`, `start_*.sh`: Reference and helpers.

## Build, Test, and Development Commands
- `./start_backend.sh`: Create venv, install deps (via `uv sync` or `pip install -e .`), run Flask on `:5001`.
- `./start_frontend.sh`: Install npm deps and run React dev server on `:3000`.
- `python -m unittest -v`: Discover and run Python tests in `tests/` and `test_*.py`.
- `cd react_ui && npm test`: Run CRA interactive frontend tests.
- Alt setup: `python -m venv .venv && source .venv/bin/activate && pip install -e .` (or `uv sync`).

## Coding Style & Naming Conventions
- Python: PEP 8, 4‑space indent; add type hints where practical.
- Names: files/modules `lower_snake`; classes `CamelCase`; functions/vars `snake_case`; constants `UPPER_SNAKE`.
- Logging: module‑level loggers; structured messages over prints (see `logs/`).
- Frontend: CRA defaults; functional components with hooks; follow existing naming.

## Testing Guidelines
- Framework: Python `unittest`.
- Naming: `test_<module>.py`; classes `Test<Class>`; methods `test_*`.
- Focus: critical paths in `agents/`, `config/`, and `tools/` (env handling, orchestration, staking ops).
- Run: `python -m unittest -v` or a file, e.g., `python -m unittest tests/test_config_manager.py`.

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise subject; optional scope (e.g., `agents: improve stake error handling`).
- PRs: clear description, rationale, and testing notes; link issues; add screenshots/GIFs for UI changes.
- Requirements: tests pass; no secrets in diffs; update `docs/` when APIs or flows change.

## Security & Configuration Tips
- Configure via `.env` (loaded by `config/config.py`). Required keys: `BTCLI_PASSWORD`, `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, `OLLAMA_MODEL`.
- Example: `BTCLI_PASSWORD=...`, `COLDKEY_WALLET_NAME=MyWallet`, `HOTKEY_WALLET_NAME=MyHotkey`, `OLLAMA_MODEL=gpt-oss:20b`.
- Never commit secrets; prefer stable mocks in tests.

