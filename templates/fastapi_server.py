"""
FastAPI Server Skeleton (Starter)

Minimal FastAPI app that exposes:
- GET /api/health, /api/status
- POST /api/agent/execute (LLM/agent entry)
- GET /api/tools (list bound tools)

Copy this into services/fastapi_server.py in your new project.
Requires: pip install fastapi uvicorn langgraph langchain-core
"""

from __future__ import annotations

import os
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

try:
    # Prefer project-local agent path
    from agents.starter_agent import build_starter_agent, get_toolset_summary
except Exception:  # pragma: no cover - allow template preview
    # Fallback to template path so this file can be tried in-repo
    from templates.starter_agent import build_starter_agent, get_toolset_summary  # type: ignore


class ChatPayload(BaseModel):
    message: str


def create_app() -> FastAPI:
    app = FastAPI(title="Bittensor Starter API", version="0.1.0")

    # CORS for local dev UI
    cors_origins = os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in cors_origins if o.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    agent, _cfg = build_starter_agent()

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {"ok": True}

    @app.get("/api/status")
    def status() -> Dict[str, Any]:
        return {"service": "starter", "version": "0.1.0", "env": os.getenv("APP_ENV", "development")}

    @app.get("/api/tools")
    def tools() -> Dict[str, Any]:
        try:
            return get_toolset_summary()
        except Exception as e:  # pragma: no cover
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/agent/execute")
    def agent_execute(payload: ChatPayload) -> Dict[str, Any]:
        try:
            state = {"messages": [{"role": "user", "content": payload.message}]}
            res = agent.invoke(state)
            msg = res.get("messages", [])[-1]
            content = getattr(msg, 'content', str(msg))
            return {"ok": True, "content": content}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return app


app = create_app()

if __name__ == "__main__":  # pragma: no cover
    import uvicorn
    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", 5001)), reload=os.getenv("RELOAD", "1") in ("1","true","True"))

