from __future__ import annotations

from typing import Any, Dict, List

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import AgentRequest, AgentResponse, AgentStatus
from config.logging_config import get_logger


logger = get_logger("agent.alert_contract", extra={"agent": "alert"})


class AlertContractAgent(BaseAgent):
    """Contract-compliant adapter for alert-related quick summaries.

    Intents:
      - quick_returns: inputs { timeframe?, limit? }
      - format_embed: inputs { title, sections, timeframe? }
    """

    def __init__(self) -> None:
        super().__init__("alert")
        from tools.tools_returns_quick import quick_returns_summary
        # Reuse alert agent's embed formatter if available
        try:
            from agents.alert_agent import format_alert_embed
            self._format_embed = format_alert_embed
        except Exception:
            self._format_embed = None
        self._quick_returns = quick_returns_summary

    def get_supported_intents(self) -> List[str]:
        return ["quick_returns", "format_embed"]

    def process_request(self, request: AgentRequest) -> AgentResponse:
        intent = request.intent
        inp = request.inputs or {}
        if intent == "quick_returns":
            payload = {k: v for k, v in inp.items() if k in ("timeframe", "limit")}
            out = self._invoke(self._quick_returns, payload)
            art = self.create_artifact("json", uri="mem://quick_returns", name="quick_returns")
            ins = self.create_insight("Quick Returns", f"Computed {out.get('count',0)} rows" if isinstance(out, dict) else "Done")
            return self._ok(request, [art], [ins])

        if intent == "format_embed":
            if not self._format_embed:
                return self._create_error_response(request.request_id, "embed formatter unavailable", "UNAVAILABLE", 0)
            payload = {k: v for k, v in inp.items() if k in ("title", "sections", "timeframe")}
            _ = self._invoke(self._format_embed, payload)
            art = self.create_artifact("json", uri="mem://alert_embed", name="alert_embed")
            ins = self.create_insight("Embed Ready", "Formatted embed")
            return self._ok(request, [art], [ins])

        return self._create_error_response(request.request_id, f"unsupported intent: {intent}", "UNSUPPORTED", 0)

    def _invoke(self, fn, payload: Dict[str, Any]):
        return fn.invoke(payload) if hasattr(fn, "invoke") else fn(**payload)

    def _ok(self, request: AgentRequest, artifacts, insights) -> AgentResponse:
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        return AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=[],
        )

