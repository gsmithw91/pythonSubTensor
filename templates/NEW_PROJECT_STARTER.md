New Project Starter Template

This guide gives you a clean, opinionated starting point to build a tool‑using AI agent with services, API endpoints, and a React UI. It borrows proven patterns from this repo but is self‑contained so you can start fresh.

Project Layout
- agents/: LangGraph/LangChain agents
- tools/: Tool modules (pure Python + optional @tool wrappers)
- services/: Server code (Flask or FastAPI) and business logic
- react_ui/: React app (API client + thin components)
- config/: App settings, env handling, logging
- tests/: Unit tests (tools first; then agents; then API)
- templates/: Copyable starter files (agent + tools)
- docs/: Project docs (this file, ENV, workflows)

Quick Start
- Python: 3.10+ recommended
- Install core deps: pip install langgraph langchain-core flask requests
- Copy templates:
  - templates/starter_tools.py → tools/starter_tools.py
  - templates/starter_agent.py → agents/starter_agent.py
- Run the CLI: python agents/starter_agent.py
- Type tools to see included tools.

Agent Pattern
- Keep tools in plain Python modules; decorate with @tool only at the boundary.
- Validate tool schemas before binding to catch issues early.
- Prefer small, focused tools; keep business logic out of the agent.
- Use a concise system prompt that instructs the model to call tools.

Minimal Agent (copy ready)
See templates/starter_agent.py for a complete file with:
- Tool schema validation + listing
- LangGraph graph with ToolNode
- CLI with a tools command
- Dummy LLM placeholder you can swap for your provider

Example Tools (copy ready)
See templates/starter_tools.py for:
- ping_tool(message): returns a small payload for health checks
- add_numbers(a,b): demonstrates structured inputs/outputs
- http_get_json(path, base_url?): fetches JSON from a service (env STARTER_BASE_URL)

API Server (Flask skeleton)
Create services/server.py
```python
from __future__ import annotations
from flask import Flask, request, jsonify
from agents.starter_agent import build_starter_agent

app = Flask(__name__)
agent, _cfg = build_starter_agent()

@app.get('/api/health')
def health():
    return jsonify({"ok": True})

@app.get('/api/status')
def status():
    return jsonify({"service": "starter", "version": "0.1.0"})

@app.post('/api/agent/execute')
def agent_execute():
    payload = request.get_json(force=True) or {}
    user = payload.get('message') or ''
    state = {"messages": [{"role": "user", "content": user}]}
    res = agent.invoke(state)
    msg = res.get("messages", [])[-1]
    content = getattr(msg, 'content', str(msg))
    return jsonify({"ok": True, "content": content})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
```

React UI (minimal)
Create react_ui/src/services/api.js
```js
const BASE = process.env.REACT_APP_API_BASE || 'http://127.0.0.1:5001';

async function request(path, opts={}){
  const res = await fetch(`${BASE}${path}`, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const json = await res.json().catch(()=>({}));
  if(!res.ok) throw new Error(json.error || `HTTP ${res.status}`);
  return json;
}

export async function health(){ return request('/api/health'); }
export async function agentExecute(message){
  return request('/api/agent/execute', { method: 'POST', body: JSON.stringify({ message }) });
}

export default { request, health, agentExecute };
```

Create react_ui/src/App.js
```js
import React, { useState } from 'react';
import api from './services/api';

export default function App(){
  const [input, setInput] = useState('');
  const [output, setOutput] = useState('');

  const send = async () => {
    const res = await api.agentExecute(input);
    setOutput(res.content);
  };

  return (
    <div style={{ padding: 16 }}>
      <h3>Starter Agent UI</h3>
      <input style={{ width: 320 }} value={input} onChange={e=>setInput(e.target.value)} placeholder="Ask or call tools (e.g. add 1 and 2)" />
      <button onClick={send}>Send</button>
      <pre>{output}</pre>
    </div>
  );
}
```

Env & Config
- STARTER_BASE_URL: base URL for http_get_json tool (default http://127.0.0.1:5001)
- Use a config module if your project grows; avoid hardcoding.

Testing Strategy
- Start with tool unit tests (pure functions with @tool wrappers)
- Add agent smoke tests (tool binding, simple tool call)
- Add API route tests (health, status, agent/execute)

Example Pytest for tools
```python
from tools.starter_tools import add_numbers, ping_tool

def test_add_numbers():
    r = add_numbers.invoke({"a": 2, "b": 3}) if hasattr(add_numbers, 'invoke') else add_numbers(2,3)
    assert r["success"] and r["sum"] == 5

def test_ping_tool():
    r = ping_tool.invoke({"message": "hi"}) if hasattr(ping_tool, 'invoke') else ping_tool("hi")
    assert r["success"] and r["message"] == "hi"
```

Good Practices
- Tool boundaries: keep side effects inside tools, not in the agent
- Small tools, descriptive names, typed args, structured returns {success, ...}
- Resilient schemas: avoid complex nested types in tool signatures
- Logging: log incoming requests, tool calls, and errors; never log secrets
- Security: validate inputs, enforce allowlists for file/network access

Extending the Starter
- Add domain tools (DB, file catalog, analytics)
- Add service route tools to call backend routes (health, status, jobs)
- Add a second agent for orchestration if you need multi‑step workflows
- Introduce background workers (Celery/RQ) for long tasks; call from tools

Deployment Tips
- Keep services stateless; store state in DB/files
- Version your tools and API docs
- Add readiness/liveness endpoints (/api/health, /api/status)
- Use a reverse proxy for TLS and CORS

Checklist to Go Live
- [ ] Tools unit tests passing
- [ ] Agent binds expected tools (CLI tools list looks correct)
- [ ] API health/status return 200
- [ ] Basic UI action calls /api/agent/execute
- [ ] Logging paths and retention configured
- [ ] Secrets set via env, not code

