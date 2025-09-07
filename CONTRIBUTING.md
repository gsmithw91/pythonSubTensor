# Contributing

Thank you for contributing! Please review these quick pointers and references.

## Getting Started
- Backend: `./start_backend.sh` (creates venv, installs deps, runs Flask on :5001)
- Frontend: `./start_frontend.sh` (installs npm deps, runs CRA on :3000)
- Tests: `python -m unittest -v`

## Guidelines
- Follow coding standards in AGENTS.md (style, naming, logging).
- Keep changes focused; update docs when APIs or flows change.
- Never commit secrets. Use `.env` for configuration.

## Docs & References
- Agents and repo conventions: see `AGENTS.md`.
- Workflows: see `docs/WORKFLOWS.md` for running templates via UI/API/Discord.
- Logs: `logs/` directory; orchestrator at `logs/orchestrator.log`, server at `logs/server.log`.

## Pull Requests
- Use clear, imperative commit subjects (e.g., `agents: improve stake error handling`).
- Describe the change, rationale, and testing notes; include screenshots/GIFs for UI.

Happy hacking!
