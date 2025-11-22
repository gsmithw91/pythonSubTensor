from __future__ import annotations

from typing import Any, Callable

from config.logging_config import get_logger
from .message_bus import get_global_bus, Message


logger = get_logger("bus_socket_bridge", extra={"service": "bus"})


def start_bus_socket_bridge(socketio: Any) -> None:
    """Bridge selected bus topics to Socket.IO broadcasts for the frontend.

    Emits:
      - workflow.progress -> 'workflow_progress'
      - trade.paper.executed -> 'paper_trade'
      - wallet.updated -> 'wallet_updated'
    """
    bus = get_global_bus()

    def _emit(evt: str, payload: dict) -> None:
        try:
            socketio.emit(evt, payload, broadcast=True)
        except Exception as e:  # noqa: BLE001
            logger.error(f"Socket emit failed for {evt}: {e}")

    def _sub(topic: str, event_name: str) -> None:
        def handler(msg: Message):
            enriched = {**msg.payload, "topic": msg.topic, "ts": msg.ts}
            # Add correlation/request id for frontend correlation
            try:
                if msg.correlation_id and "correlation_id" not in enriched:
                    enriched["correlation_id"] = msg.correlation_id
                # Common alias
                if "request_id" not in enriched and msg.correlation_id:
                    enriched["request_id"] = msg.correlation_id
            except Exception:
                pass
            _emit(event_name, enriched)
        bus.subscribe(topic, handler)
        logger.info(f"Bridged bus topic '{topic}' to socket event '{event_name}'")

    # Map topics -> events
    _sub("workflow.progress", "workflow_progress")
    _sub("trade.paper.executed", "paper_trade")
    _sub("wallet.updated", "wallet_updated")
