from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_knowledge = Blueprint("knowledge", __name__)
logger = get_logger("server.knowledge", extra={"service": "server"})


@bp_knowledge.route('/api/docs/knowledge/list')
def api_kb_list():
    try:
        from tools.tools_knowledge import knowledge_list_documents as _kb_list
        res = _kb_list.invoke({}) if hasattr(_kb_list, 'invoke') else _kb_list()
        return jsonify(res)
    except Exception as e:
        logger.error(f"knowledge list failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_knowledge.route('/api/docs/knowledge/build', methods=['POST'])
def api_kb_build():
    try:
        data = request.get_json(force=True) or {}
        multi = bool(data.get('multi', False))
        if multi:
            from tools.tools_knowledge import build_multi_pdf_knowledge as _kb_build_multi
            res = _kb_build_multi.invoke(data) if hasattr(_kb_build_multi, 'invoke') else _kb_build_multi(**data)
        else:
            from tools.tools_knowledge import build_pdf_knowledge as _kb_build
            res = _kb_build.invoke(data) if hasattr(_kb_build, 'invoke') else _kb_build(**data)
        return jsonify(res)
    except Exception as e:
        logger.error(f"knowledge build failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_knowledge.route('/api/docs/knowledge/search')
def api_kb_search():
    try:
        from tools.tools_knowledge import knowledge_search as _kb_search
        q = request.args.get('q', '')
        res = _kb_search.invoke({"query": q}) if hasattr(_kb_search, 'invoke') else _kb_search(query=q)
        return jsonify(res)
    except Exception as e:
        logger.error(f"knowledge search failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_knowledge.route('/api/docs/knowledge/context')
def api_kb_context():
    try:
        from tools.tools_knowledge import knowledge_context_for_agents as _kb_context
        res = _kb_context.invoke({}) if hasattr(_kb_context, 'invoke') else _kb_context()
        return jsonify(res)
    except Exception as e:
        logger.error(f"knowledge context failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

