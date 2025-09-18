# Repository Guidelines

This guide outlines how to develop, test, and contribute effectively to this repository.

## Project Structure & Module Organization
- `server/` Flask API (REST + WebSocket). Start with `./start_backend.sh`.
- `services/` Modular agents/services (alerts, data, stake, strategy, discord). Keep logic pure; push I/O to edges.
- `scripts/` CLI entry points for agents/workflows (e.g., `scripts/run_*_agent.py`).
- `config/` Centralized config, schema, logging; per‑env YAMLs in `config/environments/*.yaml`.
- `react_ui/` Optional React frontend. Dev server via `./start_frontend.sh`.
- `tests/` Pytest suite; `docs/` references; runtime files in `assets/`, `data/`, `logs/`.

## Build, Test, and Development Commands
- Create env + install deps:
  - `python -m venv .venv && source .venv/bin/activate && uv sync`
  - or `pip install -e .`
- Run backend API: `./start_backend.sh` (reads `.env`, serves on `:5001`).
- Run frontend (optional): `./start_frontend.sh` (dev on `:3000`).
- Run tests: `APP_ENV=testing pytest -q` (single file: `pytest -q tests/test_service_health_metrics_basic.py`).
- Docker: see `docs/DOCKER.md` and `docker-compose.yml` for local stacks.

## Coding Style & Naming Conventions
- Python 3.10+, PEP 8, 4‑space indentation; keep modules small and focused.
- Naming: files/modules `snake_case.py`; classes `CamelCase`; functions/vars `snake_case`.
- Logging only (no `print`). Configure via `config/logging_config.py`.
- Add type hints and docstrings for public functions. Keep `services/*` pure; wire I/O in `server/*` and `scripts/*`.

## Testing Guidelines
- Framework: `pytest`; tests live in `tests/` named `test_*.py`.
- Use fixtures for isolation; avoid network/external state in unit tests.
- Set `APP_ENV=testing` when running tests. Cover success/failure paths and edge cases.

## Commit & Pull Request Guidelines
- Commits: short, imperative subject (e.g., "Add stake health checks"); group related changes; reference issues (e.g., `#123`).
- PRs: include description, rationale, affected modules (`server/*`, `services/*`, `scripts/*`), and any config changes.
- Evidence: paste `pytest` output; for UI changes add before/after screenshots. Keep PRs small and focused; update docs when behavior/config changes.

## Security & Configuration Tips
- Never commit credentials or wallets. Use `.env` and samples (`.env.example`).
- Prefer `config/environments/*.yaml` for environment-specific settings.
- Store large artifacts in `data/`; sanitize logs before sharing.

