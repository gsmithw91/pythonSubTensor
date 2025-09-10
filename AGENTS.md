# Repository Guidelines

## Project Structure & Module Organization
- `server/` Flask backend API (REST + WebSocket); entry served via `./start_backend.sh`.
- `services/` Modular agents and services (alerts, data, stake, strategy, discord). Prefer small, pure modules.
- `scripts/` CLI entry points for agents/workflows (e.g., `run_*_agent.py`).
- `config/` Centralized config, schema, logging, and environment YAMLs.
- `react_ui/` Optional React frontend; dev server via `./start_frontend.sh`.
- `tests/` Pytest suite (`test_*.py`).
- `docs/` Reference docs (env, Docker, workflows).
- `assets/`, `data/`, `logs/` Runtime files; do not commit secrets or large data.

## Build, Test, and Development Commands
- Create env + install deps: `python -m venv .venv && source .venv/bin/activate && uv sync` (or `pip install -e .`).
- Run backend: `./start_backend.sh` (reads `.env`, serves on `:5001`).
- Run frontend: `./start_frontend.sh` (dev on `:3000`).
- Run tests: `APP_ENV=testing pytest -q` (or simply `pytest -q`).
- Docker: see `docs/DOCKER.md` and `docker-compose.yml` for local stacks.

## Coding Style & Naming Conventions
- Python 3.10+, PEP 8, 4‑space indentation; keep files small and focused.
- Names: modules/files `snake_case.py`; classes `CamelCase`; functions/vars `snake_case`.
- Prefer pure functions under `services/*`; keep I/O at edges (server/scripts).
- Use `logging` (avoid `print`); see `config/logging_config.py` for setup.
- Add type hints for new/edited code; docstrings for public functions.

## Testing Guidelines
- Framework: `pytest`; tests live in `tests/`, named `test_*.py`.
- Keep tests isolated; use fixtures; set `APP_ENV=testing` when needed.
- Aim to cover critical branches (success/failure paths, edge cases).
- Quick run: `pytest -q`; single file: `pytest -q tests/test_service_health_metrics_basic.py`.

## Commit & Pull Request Guidelines
- Commits: short, imperative subject (e.g., "Add stake health checks"); group related changes; reference issues (e.g., `#123`).
- PRs: include clear description, rationale, affected modules (`server/*`, `services/*`, `scripts/*`), and any config changes.
- Evidence: paste `pytest` output; for UI changes, include before/after screenshots.
- Keep PRs small and focused; update docs when behavior/config changes.

## Security & Configuration Tips
- Never commit real credentials or wallets; use `.env` and sample files (`.env.example`).
- Prefer `config/environments/*.yaml` for environment‑specific settings; avoid hard‑coding.
- Store large artifacts in `data/` or external storage; keep Git clean.
- Review logs for sensitive data before sharing; sanitize as needed.

## Agent & Workflow Notes
- Place reusable logic in `services/*`; wire agents via `scripts/run_*_agent.py`.
- Keep configuration in YAML and pass via environment variables; avoid inline constants.
- Log actionable events and errors; ensure agents degrade safely on failures.

