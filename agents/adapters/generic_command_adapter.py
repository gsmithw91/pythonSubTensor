from __future__ import annotations

from typing import Any, Dict, List, Optional

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.generic_command", extra={"agent": "generic"})


class GenericCommandAdapter(BaseAgent):
    """Generic adapter delegating to execute_agent_command tool for broad coverage.

    Inputs:
      - command: str (required)
      - parameters: dict (optional)
    """

    def __init__(self, agent_name: str):
        super().__init__(agent_name)
        from tools.tools_orchestrator import execute_agent_command
        self._exec = execute_agent_command
        self._delegate_name = agent_name

    def get_supported_intents(self) -> List[str]:
        return ["command"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        inp = request.inputs or {}
        cmd = (inp.get("command") or "").strip()
        params = inp.get("parameters") or {}
        if not cmd:
            return self._create_error_response(request.request_id, "missing command", "VALIDATION_ERROR", 0)
        try:
            payload = {"agent_name": self._delegate_name, "command": cmd, "parameters": params}
            out = self._exec.invoke(payload) if hasattr(self._exec, "invoke") else self._exec(**payload)
            artifacts = [self.create_artifact("json", "mem://command_result", "command_result")]
            insights = [self.create_insight("Command Executed", f"{self._delegate_name}.{cmd}")]
            metrics = self.metrics_tracker.get_metrics(request.request_id)
            return AgentResponse(request_id=request.request_id, status=AgentStatus.OK.value, artifacts=artifacts, insights=insights, metrics=metrics, next_suggested=[])
        except Exception as e:
            return self._create_error_response(request.request_id, str(e), "EXECUTION_ERROR", 0)

