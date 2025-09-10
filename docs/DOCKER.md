# Docker and Compose Setup

Repo-wide environment keys and commands: `docs/SINGLE_SOURCE_OF_TRUTH.md`.

This project supports Docker for consistent local development across Windows/WSL, Linux, and macOS.

## Prerequisites
- Docker Desktop (with WSL2 integration on Windows)
- Docker Compose (v2 bundled with Docker Desktop)
- Place this repo under the WSL filesystem for best performance

## Environment Variables
The backend reads configuration from `.env` at the repo root. Example:

```
BTCLI_PASSWORD=...                # DO NOT COMMIT
COLDKEY_WALLET_NAME=STSCryptoVid
HOTKEY_WALLET_NAME=TestHotKey

OLLAMA_MODEL=gpt-oss:20b
OLLAMA_MODEL_SIMPLE=llama3.1
OLLAMA_MODEL_COMPLEX=gpt-oss:20b
OLLAMA_VISION_MODEL=gemma3
FLASK_DEBUG=1
FLASK_ENV=development
```

Compose loads `.env` automatically for both services. Keep secrets only in your local `.env`.

## Wallet Sharing (btcli)
To use your existing Bittensor wallets inside the backend container, bind mount the wallet directory:

- Default WSL/Linux path: `~/.bittensor/wallets`
- In `docker-compose.yml` (backend service):

```
volumes:
  - ~/.bittensor/wallets:/root/.bittensor/wallets:ro
```

This allows `btcli` inside the container to use the same coldkey/hotkey as the host. Ensure `COLDKEY_WALLET_NAME`, `HOTKEY_WALLET_NAME`, and `BTCLI_PASSWORD` are set via `.env`.

## Build and Run

```
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend:  ${BACKEND_BASE_URL} (e.g., http://127.0.0.1:5001)

For the React UI, set `REACT_APP_BACKEND_BASE_URL` so links/buttons target the correct backend. The UI also falls back to switching `:3000` → `:5001` in development.

Changes are live-reloaded via bind mounts. Stop with `Ctrl+C`.

## Notes
- Backend image installs `bittensor` so `btcli` is available in the container path.
- For performance, keep sources under WSL2 filesystem rather than a mounted Windows path.
- Never bake secrets into images. Use `.env` (not committed) or Docker secrets.

---
Last reviewed: 2025-09-08

