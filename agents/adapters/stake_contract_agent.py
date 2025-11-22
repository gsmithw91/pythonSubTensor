from __future__ import annotations

from typing import Any, Dict, List

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.stake_contract", extra={"agent": "stake"})


class StakeContractAgent(BaseAgent):
    def __init__(self):
        super().__init__("stake")
        try:
            from tools.tools_stake_enhanced import get_portfolio_status as _port
            self._portfolio = _port
        except Exception:
            self._portfolio = None

    def get_supported_intents(self) -> List[str]:
        return ["portfolio"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        artifacts = []
        insights = []
        if request.intent == "portfolio" and self._portfolio:
            payload = request.inputs or {}
            out = self._portfolio.invoke(payload) if hasattr(self._portfolio, "invoke") else self._portfolio(**payload)
            artifacts.append(self.create_artifact("json", "mem://portfolio", "portfolio"))
            insights.append(self.create_insight("Portfolio Status", "Fetched portfolio status"))
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        return AgentResponse(request_id=request.request_id, status=AgentStatus.OK.value, artifacts=artifacts, insights=insights, metrics=metrics, next_suggested=[])

