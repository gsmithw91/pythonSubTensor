from __future__ import annotations

from typing import Any, Dict, List

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.strategy_contract", extra={"agent": "strategy"})


class StrategyContractAgent(BaseAgent):
    def __init__(self):
        super().__init__("strategy")
        try:
            from tools.tools_strategy import generate_investment_strategy as _gen
            self._gen = _gen
        except Exception:
            self._gen = None

    def get_supported_intents(self) -> List[str]:
        return ["generate"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        artifacts = []
        insights = []
        if request.intent == "generate" and self._gen:
            payload = {k: v for k, v in (request.inputs or {}).items() if k in ("strategy_type", "risk_tolerance", "target_timeframe")}
            if not payload:
                payload = {"strategy_type": "balanced", "risk_tolerance": "moderate", "target_timeframe": "24h"}
            out = self._gen.invoke(payload) if hasattr(self._gen, "invoke") else self._gen(**payload)
            artifacts.append(self.create_artifact("json", "mem://strategy", "strategy"))
            insights.append(self.create_insight("Strategy Generated", "Generated investment strategy"))
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        return AgentResponse(request_id=request.request_id, status=AgentStatus.OK.value, artifacts=artifacts, insights=insights, metrics=metrics, next_suggested=[])

