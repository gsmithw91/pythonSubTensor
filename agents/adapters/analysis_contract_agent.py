from __future__ import annotations

from typing import Any, Dict, List

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.analysis_contract", extra={"agent": "analysis"})


class AnalysisContractAgent(BaseAgent):
    def __init__(self):
        super().__init__("analysis")
        try:
            from tools.tools_returns_quick import quick_returns_summary as _q
            self._quick = _q
        except Exception:
            self._quick = None

    def get_supported_intents(self) -> List[str]:
        return ["quick_summary"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        artifacts = []
        insights = []
        if request.intent == "quick_summary" and self._quick:
            payload = {k: v for k, v in (request.inputs or {}).items() if k in ("timeframe", "limit")}
            out = self._quick.invoke(payload) if hasattr(self._quick, "invoke") else self._quick(**payload)
            artifacts.append(self.create_artifact("json", "mem://quick_summary", "quick_summary"))
            insights.append(self.create_insight("Quick Summary", "Computed returns summary"))
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        return AgentResponse(request_id=request.request_id, status=AgentStatus.OK.value, artifacts=artifacts, insights=insights, metrics=metrics, next_suggested=[])

