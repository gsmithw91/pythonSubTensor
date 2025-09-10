from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_orch = Blueprint("orchestrator", __name__)
logger = get_logger("server.orchestrator", extra={"service": "server"})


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


@bp_orch.route('/api/orchestrator/agent/execute', methods=['POST'])
def api_execute_agent():
    try:
        from tools.tools_orchestrator import execute_agent_command
        payload = request.get_json(force=True) or {}
        res = execute_agent_command.invoke(payload)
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
    else:
        try:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import update_shared_context
            res = update_shared_context.invoke({
                "workflow_id": workflow_id,
                "updates": payload.get("updates", {}),
                "mode": payload.get("mode", "merge")
            })
            return jsonify(res)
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
