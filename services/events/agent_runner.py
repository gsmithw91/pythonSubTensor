from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional

from config.logging_config import get_logger, set_context
from agents.base.agent_contract import AgentRequest, AgentResponse
from agents.base.base_agent import BaseAgent
from .message_bus import Message, MessageBus, get_global_bus


logger = get_logger("agent_runner", extra={"service": "bus"})


class AgentTaskRunner:
    """Binds an agent to a bus topic and handles request/response flow.

    Usage:
        bus = get_global_bus()
        runner = AgentTaskRunner("agent.analysis", analysis_agent_instance, bus=bus)
        runner.start()

    Message payload shape for requests:
        {
          "request": { ... AgentRequest dict ... },
          "reply_to": "agent.analysis.completed" (optional)
        }
    Response payload shape (published to reply_to or <topic>.completed):
        {
          "request_id": str,
          "response": { ... AgentResponse dict ... }
        }
    """

    def __init__(self, topic: str, agent: BaseAgent, *, bus: Optional[MessageBus] = None):
        self.topic = topic
        self.agent = agent
        self.bus = bus or get_global_bus()
        self._sub = None

    def _handle(self, msg: Message) -> Optional[Dict[str, Any]]:
        try:
            payload = msg.payload or {}
            req_dict = payload.get("request") or {}
            reply_to = payload.get("reply_to") or msg.reply_to or f"{self.topic}.completed"

            request = AgentRequest.from_dict(req_dict) if hasattr(AgentRequest, "from_dict") else AgentRequest(**req_dict)  # type: ignore
            # Inject correlation context for consistent logging across services
            try:
                set_context(request_id=request.request_id, agent=self.agent.agent_name)
            except Exception:
                pass
            logger.info(
                f"AgentTaskRunner handling request topic={self.topic} intent={request.intent}",
                extra={"extra": {"agent": self.agent.agent_name, "request_id": request.request_id}},
            )
            response: AgentResponse = self.agent.handle_request(request)
            out = {"request_id": request.request_id, "response": response.to_dict() if hasattr(response, "to_dict") else response}
            # Publish completion for observers
            try:
                self.bus.publish(reply_to, out, correlation_id=msg.correlation_id)
            except Exception:
                # Non-fatal; we still return the value to ask() callers
                pass
            return out
        except Exception as e:  # noqa: BLE001
            logger.error(f"AgentTaskRunner error on topic={self.topic}: {e}")
            return {"error": str(e)}

    def start(self) -> None:
        if self._sub is not None:
            return
        sid, handler = self.bus.subscribe(self.topic, self._handle)
        self._sub = (sid, handler)
        logger.info(f"AgentTaskRunner started topic={self.topic} agent={self.agent.agent_name}")

    def stop(self) -> None:
        if self._sub is None:
            return
        _, handler = self._sub
        try:
            self.bus.unsubscribe(self.topic, handler)
        finally:
            self._sub = None
