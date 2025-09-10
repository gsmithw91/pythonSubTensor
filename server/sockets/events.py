from __future__ import annotations

from datetime import datetime

from flask import request
from flask_socketio import emit, join_room, leave_room


def register_socketio_handlers(socketio):
    """Register Socket.IO event handlers, referencing server state via app_enhanced.

    This indirection avoids circular imports while keeping handlers modular.
    """
    import server.app_enhanced as mod

    @socketio.on('connect')
    def handle_connect():  # type: ignore[func-returns-value]
        try:
            mod.server_logger.info(f"Client connected: {request.sid}")
            emit('connection_status', {"status": "connected", "timestamp": datetime.now().isoformat()})
        except Exception as e:
            mod.server_logger.error(f"Error in WebSocket connect handler: {e}")

    @socketio.on('disconnect')
    def handle_disconnect():  # type: ignore[func-returns-value]
        try:
            mod.server_logger.info(f"Client disconnected: {request.sid}")
        except Exception as e:
            mod.server_logger.error(f"Error in WebSocket disconnect handler: {e}")

    @socketio.on('stream_workflow_progress')
    def handle_stream_request(data):  # type: ignore[func-returns-value]
        try:
            workflow_id = (data or {}).get('workflow_id')
            if workflow_id and workflow_id in mod.active_workflows:
                join_room(f"workflow_{workflow_id}")
                mod.start_workflow_streaming(workflow_id)
        except Exception as e:
            mod.server_logger.error(f"stream_workflow_progress error: {e}")

    @socketio.on('stop_stream_workflow_progress')
    def handle_stop_stream_request(data):  # type: ignore[func-returns-value]
        try:
            workflow_id = (data or {}).get('workflow_id')
            if workflow_id:
                leave_room(f"workflow_{workflow_id}")
        except Exception as e:
            mod.server_logger.error(f"stop_stream_workflow_progress error: {e}")

