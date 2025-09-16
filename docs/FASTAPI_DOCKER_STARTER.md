FastAPI + Docker Starter (API + UI + Volumes)

This template gives you a production‑friendly baseline to run a FastAPI backend and a React UI with persistent volumes for data/logs.

Files
- templates/fastapi_server.py → copy to services/fastapi_server.py
- templates/Dockerfile.api → Python API image
- templates/Dockerfile.web → Node dev server (swap for nginx in prod)
- templates/docker-compose.yml → Compose config with bind mounts

Usage
1) Copy templates into your new project:
   - templates/starter_tools.py → tools/starter_tools.py
   - templates/starter_agent.py → agents/starter_agent.py
   - templates/fastapi_server.py → services/fastapi_server.py
   - templates/Dockerfile.api → Dockerfile.api (or keep path as-is and update compose)
   - templates/Dockerfile.web → Dockerfile.web
   - templates/docker-compose.yml → docker-compose.yml

2) Start with Docker Compose:
   - docker compose up --build
   - API: http://localhost:5001/api/health, /api/status, /api/tools
   - UI:  http://localhost:5173 (expects React app in ./react_ui)

Bind Mounts
- ./ → /app for code hot‑reloads
- ./data → /app/data for persistent artifacts
- ./logs → /app/logs for logs

Environment Vars
- APP_ENV: development|production (API)
- CORS_ALLOW_ORIGINS: CSV list, e.g. http://localhost:5173
- VITE_API_BASE: UI points to API (default http://localhost:5001)

Production Notes
- Replace web Dockerfile with a multi‑stage build that produces static assets and serve via nginx:
  - Build: node:lts → npm ci && npm run build in react_ui
  - Serve: nginx:alpine → COPY dist/ to /usr/share/nginx/html
  - Set API base URL via env or config file
- Replace "--reload" with workers in API command; add a process manager if needed.

Extending the API
- Add routes: workflows, agent/execute variants, file download, alerts, OAuth
- Add WebSocket endpoints for real‑time updates
- Add background tasks via Celery/RQ; expose control routes and task status

Testing
- Add pytest for tools and agents (schema binding, basic invocations)
- Add API tests (health/status, agent/execute)

