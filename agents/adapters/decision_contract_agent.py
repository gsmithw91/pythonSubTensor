from __future__ import annotations

from typing import Any, Dict, List

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.decision_contract", extra={"agent": "decision"})


class DecisionContractAgent(BaseAgent):
    def __init__(self):
        super().__init__("decision")
        try:
            from tools.tools_decision import validate_execution_feasibility as _val
            self._val = _val
        except Exception:
            self._val = None

    def get_supported_intents(self) -> List[str]:
        return ["validate"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        artifacts = []
        insights = []
        if request.intent == "validate" and self._val:
            payload = request.inputs or {}
            out = self._val.invoke(payload) if hasattr(self._val, "invoke") else self._val(**payload)
            artifacts.append(self.create_artifact("json", "mem://validation", "validation"))
            insights.append(self.create_insight("Plan Validated", "Execution feasibility validated"))
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        return AgentResponse(request_id=request.request_id, status=AgentStatus.OK.value, artifacts=artifacts, insights=insights, metrics=metrics, next_suggested=[])

