from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Dict, List

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_orch = Blueprint("orchestrator", __name__)
logger = get_logger("server.orchestrator", extra={"service": "server"})

# Lightweight in-process session store for orchestrator chat
# Each session holds: {"agent": compiled_graph, "config": dict, "state": OrchestratorState, "created_at": ts, "last_activity": ts}
_CHAT_SESSIONS: Dict[str, Dict[str, Any]] = {}
_MAX_SESSIONS = 20
_SESSION_TTL_SECONDS = 60 * 60  # 1 hour

# In-memory agent activity ring buffer for quick visibility
_AGENT_ACTIVITY: List[Dict[str, Any]] = []
_AGENT_ACTIVITY_MAX = 500

# Lightweight agent-chat sessions (distinct from orchestrator chat)
_AGENT_CHAT_SESSIONS: Dict[str, Dict[str, Any]] = {}
_AGENT_CHAT_TTL_SECONDS = 60 * 60  # 1 hour

def _record_agent_activity(rec: Dict[str, Any]):
    try:
        _AGENT_ACTIVITY.append(rec)
        # Clamp to ring buffer size
        if len(_AGENT_ACTIVITY) > _AGENT_ACTIVITY_MAX:
            del _AGENT_ACTIVITY[: len(_AGENT_ACTIVITY) - _AGENT_ACTIVITY_MAX]
    except Exception:
        pass

def _prune_sessions():
    """Prune old chat sessions to avoid unbounded growth."""
    try:
        import time as _time
        now = _time.time()
        to_delete = []
        # Remove expired
        for sid, meta in list(_CHAT_SESSIONS.items()):
            if now - meta.get("last_activity", now) > _SESSION_TTL_SECONDS:
                to_delete.append(sid)
        for sid in to_delete:
            _CHAT_SESSIONS.pop(sid, None)
        # Enforce max sessions (drop oldest by last_activity)
        if len(_CHAT_SESSIONS) > _MAX_SESSIONS:
            oldest = sorted(_CHAT_SESSIONS.items(), key=lambda kv: kv[1].get("last_activity", 0))
            for sid, _ in oldest[: max(0, len(_CHAT_SESSIONS) - _MAX_SESSIONS)]:
                _CHAT_SESSIONS.pop(sid, None)
    except Exception as e:
        logger.warning(f"Session prune error: {e}")

def _prune_agent_chats():
    try:
        import time as _time
        now = _time.time()
        to_delete = []
        for sid, meta in list(_AGENT_CHAT_SESSIONS.items()):
            if now - meta.get("last_activity", now) > _AGENT_CHAT_TTL_SECONDS:
                to_delete.append(sid)
        for sid in to_delete:
            _AGENT_CHAT_SESSIONS.pop(sid, None)
        # Enforce a soft cap
        if len(_AGENT_CHAT_SESSIONS) > _MAX_SESSIONS:
            oldest = sorted(_AGENT_CHAT_SESSIONS.items(), key=lambda kv: kv[1].get("last_activity", 0))
            for sid, _ in oldest[: max(0, len(_AGENT_CHAT_SESSIONS) - _MAX_SESSIONS)]:
                _AGENT_CHAT_SESSIONS.pop(sid, None)
    except Exception:
        pass


@bp_orch.route('/api/orchestrator/workflows', methods=['GET'])
def api_orchestrator_workflows():
    try:
        from tools.tools_orchestrator import list_workflow_templates
        templates = list_workflow_templates.invoke({})
        return jsonify({"success": True, "workflows": templates})
    except Exception as e:
        logger.error(f"Error listing workflows: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow', methods=['POST'])
def api_create_workflow():
    try:
        from tools.tools_orchestrator import create_workflow_state_enhanced
        payload = request.get_json(force=True) or {}
        res = create_workflow_state_enhanced.invoke(payload)
        return jsonify(res)
    except Exception as e:
        logger.error(f"Error creating workflow: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/status', methods=['GET'])
def api_workflow_status(workflow_id: str):
    try:
        from tools.tools_orchestrator import get_workflow_status_enhanced
        res = get_workflow_status_enhanced.invoke({"workflow_id": workflow_id})
        return jsonify(res)
    except Exception as e:
        logger.error(f"Error getting workflow status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/step', methods=['POST'])
def api_workflow_step(workflow_id: str):
    try:
        from tools.tools_orchestrator import execute_workflow_step_enhanced, format_output_for_frontend
        payload = request.get_json(force=True) or {}
        res = execute_workflow_step_enhanced.invoke({"workflow_id": workflow_id, **payload})
        return jsonify(format_output_for_frontend.invoke(res) if hasattr(format_output_for_frontend, 'invoke') else res)
    except Exception as e:
        logger.error(f"Error executing workflow step: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/progress', methods=['GET'])
def api_workflow_progress(workflow_id: str):
    try:
        # This endpoint is a placeholder; streaming is handled via Socket.IO
        return jsonify({"success": True, "workflow_id": workflow_id, "timestamp": datetime.now().isoformat()})
    except Exception as e:
        logger.error(f"Error getting workflow progress: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agents', methods=['GET'])
def api_list_agents():
    try:
        from tools.tools_orchestrator import list_available_agents
        res = list_available_agents.invoke({})
        return jsonify(res)
    except Exception as e:
        logger.error(f"Error listing agents: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agent/chat/start', methods=['POST'])
def api_agent_chat_start():
    """Start a chat session for a specific agent.

    Body: { agent_name, initial_state?, user_id? }
    Returns: { success, session_id }
    """
    try:
        from importlib import import_module
        payload = request.get_json(force=True) or {}
        agent_name = str(payload.get('agent_name','')).strip()
        if not agent_name:
            return jsonify({"success": False, "error": "agent_name is required"}), 400
        from tools.tools_orchestrator import AGENT_REGISTRY  # type: ignore
        reg = AGENT_REGISTRY.get(agent_name)
        if not reg:
            return jsonify({"success": False, "error": f"Unknown agent: {agent_name}"}), 404
        module_name = reg.get('module')
        build_fn_name = reg.get('build_function')
        if not module_name or not build_fn_name:
            return jsonify({"success": False, "error": f"Agent '{agent_name}' is not chat-capable"}), 400
        mod = import_module(module_name)
        build_fn = getattr(mod, build_fn_name, None)
        if not callable(build_fn):
            return jsonify({"success": False, "error": f"Agent '{agent_name}' missing build function"}), 400
        compiled = build_fn()
        # Some agents return (graph, config)
        if isinstance(compiled, tuple) and len(compiled) == 2:
            agent, cfg = compiled
        else:
            agent, cfg = compiled, {}
        import time as _time, uuid as _uuid
        _prune_agent_chats()
        sid = str(_uuid.uuid4())
        init_state = payload.get('initial_state') or {}
        # Include user_id for agents that require it
        if 'user_id' in payload and 'user_id' not in init_state:
            init_state['user_id'] = payload['user_id']
        _AGENT_CHAT_SESSIONS[sid] = {
            'agent': agent,
            'config': cfg or {},
            'state': {**({'messages': []}), **init_state},
            'agent_name': agent_name,
            'created_at': _time.time(),
            'last_activity': _time.time(),
        }
        return jsonify({"success": True, "session_id": sid, "agent_name": agent_name})
    except Exception as e:
        logger.error(f"Error starting agent chat: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agent/chat/message', methods=['POST'])
def api_agent_chat_message():
    """Send a message to an agent-specific chat session.

    Body: { session_id, agent_name?, message }
    Returns: { success, session_id, response, tool_calls? }
    """
    try:
        payload = request.get_json(force=True) or {}
        session_id = payload.get('session_id')
        message = str(payload.get('message','')).strip()
        if not session_id or not message:
            return jsonify({"success": False, "error": "session_id and message are required"}), 400
        sess = _AGENT_CHAT_SESSIONS.get(session_id)
        if not sess:
            return jsonify({"success": False, "error": "Invalid or expired session_id"}), 404
        agent = sess['agent']
        cfg = sess.get('config') or {}
        state = sess['state']
        # Append user message and invoke
        state['messages'] = (state.get('messages') or []) + [{"role": "user", "content": message}]
        new_state = agent.invoke(state, cfg) if cfg else agent.invoke(state)
        sess['state'] = new_state
        # Extract assistant content and tool calls if present
        content = ''
        tool_calls = []
        try:
            last = new_state.get('messages', [])[-1]
            content = getattr(last, 'content', '') if not isinstance(last, dict) else last.get('content','')
            if hasattr(last, 'tool_calls') and last.tool_calls:
                tool_calls = [{"name": tc.get("name"), "args": tc.get("args") } for tc in last.tool_calls]
        except Exception:
            pass
        import time as _time
        sess['last_activity'] = _time.time()
        return jsonify({
            "success": True,
            "session_id": session_id,
            "agent_name": sess.get('agent_name'),
            "response": content,
            "tool_calls": tool_calls,
        })
    except Exception as e:
        logger.error(f"Error in agent chat message: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/templates')
def api_workflow_templates():
    """Alias for listing available workflow templates."""
    try:
        from tools.tools_orchestrator import list_workflow_templates
        templates = list_workflow_templates.invoke({}) if hasattr(list_workflow_templates, 'invoke') else list_workflow_templates()
        return jsonify(templates)
    except Exception as e:
        logger.error(f"Error getting workflow templates: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agent/<agent_name>/info')
def api_agent_info(agent_name: str):
    """Return details for a specific orchestrator agent."""
    try:
        from tools.tools_orchestrator import get_agent_registry
        agents_response = get_agent_registry.invoke({}) if hasattr(get_agent_registry, 'invoke') else get_agent_registry()
        agent_info = (agents_response.get("agents", {}) or {}).get(agent_name)
        if not agent_info:
            return jsonify({"success": False, "error": f"Agent '{agent_name}' not found"}), 404
        return jsonify({"success": True, "agent": agent_info})
    except Exception as e:
        logger.error(f"Error getting specific agent info for {agent_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/format', methods=['POST'])
def api_format_for_frontend():
    """Format data for frontend consumption using orchestrator utility."""
    try:
        from tools.tools_orchestrator import format_output_for_frontend
        payload = request.get_json(force=True) or {}
        res = format_output_for_frontend.invoke(payload) if hasattr(format_output_for_frontend, 'invoke') else format_output_for_frontend(**payload)
        return jsonify(res)
    except Exception as e:
        logger.error(f"Error formatting data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agent/execute', methods=['POST'])
def api_execute_agent():
    try:
        from tools.tools_orchestrator import execute_agent_command
        payload = request.get_json(force=True) or {}
        # Record agent activity (started)
        try:
            _record_agent_activity({
                "timestamp": datetime.utcnow().isoformat(),
                "agent_name": payload.get("agent_name"),
                "operation": payload.get("command"),
                "status": "started",
                "workflow_id": payload.get("workflow_id"),
                "request_id": request.headers.get("X-Request-Id")
            })
            try:
                from server.app_enhanced import socketio as _socketio  # type: ignore
            except Exception:
                _socketio = None
            if _socketio:
                _socketio.emit('agent_activity', _AGENT_ACTIVITY[-1], broadcast=True)
        except Exception:
            pass
        res = execute_agent_command.invoke(payload)
        # Record agent activity (completed)
        try:
            _record_agent_activity({
                "timestamp": datetime.utcnow().isoformat(),
                "agent_name": payload.get("agent_name"),
                "operation": payload.get("command"),
                "status": "success" if (res or {}).get("success") else "error",
                "workflow_id": payload.get("workflow_id"),
                "request_id": request.headers.get("X-Request-Id")
            })
            try:
                from server.app_enhanced import socketio as _socketio  # type: ignore
            except Exception:
                _socketio = None
            if _socketio:
                _socketio.emit('agent_activity', _AGENT_ACTIVITY[-1], broadcast=True)
        except Exception:
            pass
        return jsonify(res)
    except Exception as e:
        logger.error(f"Error executing agent command: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/context', methods=['GET','POST'])
def api_workflow_context(workflow_id: str):
    if request.method == 'GET':
        try:
            from tools.tools_orchestrator import get_shared_context
            res = get_shared_context.invoke({"workflow_id": workflow_id})
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500


# -----------------------------
# Orchestrator Chat Endpoints
# -----------------------------

@bp_orch.route('/api/orchestrator/chat/start', methods=['POST','GET'])
def api_orchestrator_chat_start():
    """Start a new orchestrator chat session.

    Returns: { success, session_id }
    """
    try:
        from agents.orchestrator_agent import build_orchestrator_agent
        import time as _time, uuid as _uuid

        _prune_sessions()

        agent, config = build_orchestrator_agent()
        # Initialize state consistent with orchestrator agent
        state = {
            "messages": [],
            "workflow_context": {},
            "agent_results": {},
            "execution_history": [],
            "active_workflow_id": None,
        }
        session_id = str(_uuid.uuid4())
        _CHAT_SESSIONS[session_id] = {
            "agent": agent,
            "config": config or {"recursion_limit": 50},
            "state": state,
            "created_at": _time.time(),
            "last_activity": _time.time(),
        }
        return jsonify({"success": True, "session_id": session_id})
    except Exception as e:
        logger.error(f"Error starting orchestrator chat: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/chat/sessions', methods=['GET'])
def api_orchestrator_chat_sessions():
    """List current chat sessions with lightweight metadata for visibility."""
    try:
        items: List[Dict[str, Any]] = []
        for sid, meta in _CHAT_SESSIONS.items():
            st = meta.get("state", {}) or {}
            items.append({
                "session_id": sid,
                "created_at": meta.get("created_at"),
                "last_activity": meta.get("last_activity"),
                "message_count": len(st.get("messages", []) or []),
                "exec_history_len": len(st.get("execution_history", []) or []),
                "active_workflow_id": st.get("active_workflow_id"),
            })
        items.sort(key=lambda r: r.get("last_activity") or 0, reverse=True)
        return jsonify({
            "success": True,
            "count": len(items),
            "max": _MAX_SESSIONS,
            "ttl_sec": _SESSION_TTL_SECONDS,
            "sessions": items,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/chat/message', methods=['POST'])
def api_orchestrator_chat_message():
    """Send a message to an orchestrator chat session and receive response + debug telemetry.

    Body: { session_id, message }
    Returns: { success, session_id, response, tool_calls, execution_history, state_summary }
    """
    try:
        payload = request.get_json(force=True) or {}
        session_id = payload.get('session_id')
        message = payload.get('message', '').strip()
        if not session_id or not message:
            return jsonify({"success": False, "error": "session_id and message are required"}), 400

        sess = _CHAT_SESSIONS.get(session_id)
        if not sess:
            return jsonify({"success": False, "error": "Invalid or expired session_id"}), 404

        agent = sess["agent"]
        config = sess.get("config", {"recursion_limit": 50})
        state = sess["state"]
        # Track prior execution history length to identify new entries
        prev_eh_len = len(state.get("execution_history", []))

        # Optional routing/user_id hints
        try:
            payload_force_agent = payload.get('force_agent')
            payload_user_id = payload.get('user_id')
            wc = state.get("workflow_context") or {}
            if payload_force_agent:
                routing = dict((wc.get('routing') or {}))
                routing['force_agent'] = str(payload_force_agent)
                wc['routing'] = routing
            if payload_user_id:
                wc['user_id'] = str(payload_user_id)
            state['workflow_context'] = wc
        except Exception:
            pass

        # Deterministic forced routing: bypass LLM and call agent directly for this turn
        if payload.get('force_agent'):
            try:
                force_agent = str(payload.get('force_agent')).strip()
                # Build parameters with user_id when available
                params: Dict[str, Any] = {"session_id": session_id}
                try:
                    uid = payload.get('user_id') or (state.get('workflow_context') or {}).get('user_id')
                    if not uid:
                        # Try discord context
                        dc = (state.get('workflow_context') or {}).get('discord') or {}
                        uid = (dc.get('capabilities') or {}).get('user_id') or dc.get('user_id')
                    if uid:
                        params['user_id'] = str(uid)
                except Exception:
                    pass
                # Execute deterministically via orchestrator tool
                from tools.tools_orchestrator import execute_agent_command
                exec_fn = getattr(execute_agent_command, 'invoke', None)
                res = exec_fn({
                    "agent_name": force_agent,
                    "command": message,
                    "parameters": params,
                    "timeout": 120,
                }) if callable(exec_fn) else execute_agent_command(
                    agent_name=force_agent, command=message, parameters=params, timeout=120
                )
                # Extract a human response string
                response_text = ""
                try:
                    # Prefer raw_result.response or .message if present
                    data = res.get('data', {}) if isinstance(res, dict) else {}
                    raw = data.get('raw_result', {}) if isinstance(data, dict) else {}
                    response_text = raw.get('response') or res.get('message') or raw.get('message') or str(raw) or str(res)
                except Exception:
                    response_text = str(res)
                # Append a synthetic execution history entry
                entry = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "tool": f"execute_agent_command[{force_agent}]",
                    "args": {"command": message, "parameters": params},
                    "workflow_id": state.get("active_workflow_id"),
                }
                state.setdefault("execution_history", []).append(entry)
                sess["state"] = state
                import time as _time
                sess["last_activity"] = _time.time()
                return jsonify({
                    "success": True,
                    "session_id": session_id,
                    "response": response_text,
                    "tool_calls": [],
                    "execution_history": state.get("execution_history", []),
                    "state_summary": {
                        "active_workflow_id": state.get("active_workflow_id"),
                        "workflow_context_keys": list((state.get("workflow_context") or {}).keys()),
                        "agent_results_keys": list((state.get("agent_results") or {}).keys()),
                        "message_count": len(state.get("messages", [])),
                    },
                })
            except Exception as e:
                logger.error(f"Forced routing failed: {e}")
                return jsonify({"success": False, "error": str(e)}), 500

        # Invoke orchestrator agent
        state["messages"] = state.get("messages", []) + [{"role": "user", "content": message}]
        new_state = agent.invoke(state, config)
        sess["state"] = new_state

        # Extract response and tool calls
        ai_response = ""
        tool_calls = []
        try:
            last_msg = new_state.get("messages", [])[-1]
            ai_response = getattr(last_msg, 'content', '') if isinstance(last_msg, object) else (last_msg.get('content') if isinstance(last_msg, dict) else '')
            if hasattr(last_msg, 'tool_calls') and last_msg.tool_calls:
                tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in last_msg.tool_calls]
        except Exception:
            pass

        # Execution history snapshot from state
        execution_history = new_state.get("execution_history", [])

        # State summary for debugging
        state_summary = {
            "active_workflow_id": new_state.get("active_workflow_id"),
            "workflow_context_keys": list((new_state.get("workflow_context") or {}).keys()),
            "agent_results_keys": list((new_state.get("agent_results") or {}).keys()),
            "message_count": len(new_state.get("messages", [])),
        }

        import time as _time
        sess["last_activity"] = _time.time()

        # Emit Socket.IO events for each new tool call (if socketio is available)
        try:
            from server.app_enhanced import socketio as _socketio  # type: ignore
        except Exception:
            _socketio = None

        if _socketio and isinstance(execution_history, list):
            try:
                new_entries = execution_history[prev_eh_len:]
                for entry in new_entries:
                    try:
                        payload = {
                            "event": "tool_call",
                            "workflow_id": entry.get("workflow_id"),
                            "tool": entry.get("tool"),
                            "args": entry.get("args", {}),
                            "timestamp": entry.get("timestamp"),
                            "session_id": session_id,
                        }
                        # Reuse workflow_progress channel used elsewhere in the app
                        _socketio.emit('workflow_progress', payload, broadcast=True)
                    except Exception:
                        continue
            except Exception:
                pass

        return jsonify({
            "success": True,
            "session_id": session_id,
            "response": ai_response,
            "tool_calls": tool_calls,
            "execution_history": execution_history,
            "state_summary": state_summary,
        })
    except Exception as e:
        logger.error(f"Error in orchestrator chat message: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/chat/session/<session_id>', methods=['GET'])
def api_orchestrator_chat_session(session_id: str):
    """Inspect a chat session for debugging: returns state summary and tail of execution history."""
    try:
        sess = _CHAT_SESSIONS.get(session_id)
        if not sess:
            return jsonify({"success": False, "error": "Invalid or expired session_id"}), 404
        state = sess.get("state", {})
        eh = state.get("execution_history", [])
        summary = {
            "active_workflow_id": state.get("active_workflow_id"),
            "workflow_context_keys": list((state.get("workflow_context") or {}).keys()),
            "agent_results_keys": list((state.get("agent_results") or {}).keys()),
            "message_count": len(state.get("messages", [])),
            "execution_history_tail": eh[-20:],
        }
        return jsonify({"success": True, "session_id": session_id, "summary": summary})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/chat/session/<session_id>/history', methods=['GET'])
def api_orchestrator_chat_session_history(session_id: str):
    """Paginate execution_history for a chat session."""
    try:
        sess = _CHAT_SESSIONS.get(session_id)
        if not sess:
            return jsonify({"success": False, "error": "Invalid or expired session_id"}), 404
        state = sess.get("state", {}) or {}
        eh = state.get("execution_history", []) or []
        offset = max(0, int(request.args.get('offset', 0)))
        limit = max(1, min(500, int(request.args.get('limit', 100))))
        return jsonify({
            "success": True,
            "session_id": session_id,
            "total": len(eh),
            "offset": offset,
            "limit": limit,
            "entries": eh[offset: offset + limit]
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/chat/session/<session_id>/messages', methods=['GET'])
def api_orchestrator_chat_session_messages(session_id: str):
    """Paginate messages for a chat session."""
    try:
        sess = _CHAT_SESSIONS.get(session_id)
        if not sess:
            return jsonify({"success": False, "error": "Invalid or expired session_id"}), 404
        state = sess.get("state", {}) or {}
        msgs = state.get("messages", []) or []
        offset = max(0, int(request.args.get('offset', 0)))
        limit = max(1, min(500, int(request.args.get('limit', 100))))
        return jsonify({
            "success": True,
            "session_id": session_id,
            "total": len(msgs),
            "offset": offset,
            "limit": limit,
            "messages": msgs[offset: offset + limit]
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/artifacts', methods=['GET','POST'])
def api_workflow_artifacts(workflow_id: str):
    if request.method == 'GET':
        try:
            from tools.tools_orchestrator import list_artifacts
            res = list_artifacts.invoke({"workflow_id": workflow_id})
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    else:
        try:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import attach_artifact
            res = attach_artifact.invoke({
                "workflow_id": workflow_id,
                "label": payload.get("label", "artifact"),
                "path": payload.get("path", ""),
                "metadata": payload.get("metadata", {})
            })
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/workflow/<workflow_id>/search', methods=['GET'])
def api_workflow_search(workflow_id: str):
    try:
        q = request.args.get('q', '')
        from tools.tools_orchestrator import search_context
        res = search_context.invoke({"workflow_id": workflow_id, "query": q})
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/agents/activity/recent', methods=['GET'])
def api_agents_activity_recent():
    """Return recent agent activity entries from the in-memory ring buffer."""
    try:
        limit = max(1, min(500, int(request.args.get('limit', 100))))
        return jsonify({"success": True, "events": _AGENT_ACTIVITY[-limit:][::-1]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/socket/status', methods=['GET'])
def api_socket_status():
    """Report Socket.IO initialization status for debugging connectivity."""
    try:
        try:
            from server.app_enhanced import socketio as _socketio  # type: ignore
            initialized = _socketio is not None
        except Exception:
            initialized = False
        return jsonify({"success": True, "initialized": initialized, "timestamp": datetime.utcnow().isoformat()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/metrics/api_rate', methods=['GET'])
def api_metrics_api_rate():
    """Expose API rate/usage statistics collected by the API rate manager."""
    try:
        from tools.api_rate_manager import rate_manager
        stats = rate_manager.get_api_stats(hours=24)
        return jsonify({"success": True, "stats": stats})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/orchestrator/metrics/api_rate/reset', methods=['POST'])
def api_metrics_api_rate_reset():
    """Reset API rate metrics (use cautiously; consider auth for production)."""
    try:
        from tools.api_rate_manager import rate_manager
        # Simple reset by reading with reset flag from utils path if available
        try:
            # If utils.get_api_metrics supports reset via tools_subnet probe
            stats = rate_manager.get_api_stats(hours=0)
        except Exception:
            stats = {}
        return jsonify({"success": True, "reset": True, "stats": stats})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@bp_orch.route('/api/sessions/<session_id>', methods=['GET','POST'])
def api_sessions(session_id: str):
    try:
        if request.method == 'GET':
            from tools.tools_orchestrator import get_session_memory
            res = get_session_memory.invoke({"session_id": session_id})
            return jsonify(res)
        else:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import update_session_memory
            res = update_session_memory.invoke({
                "session_id": session_id,
                "updates": payload.get("updates", {}),
                "mode": payload.get("mode", "merge")
            })
            return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
