from __future__ import annotations

from typing import Any, Dict, List, Optional

from agents.base.base_agent import BaseAgent
from agents.base.agent_contract import (
    AgentRequest,
    AgentResponse,
    AgentStatus,
)
from config.logging_config import get_logger


logger = get_logger("agent.paper_contract", extra={"agent": "paper_trading"})


class PaperTradingContractAgent(BaseAgent):
    """Contract-compliant adapter over paper trading tools.

    Intents:
      - get_wallet: inputs { user_id }
      - portfolio: inputs { user_id }
      - trade: inputs { user_id, asset_type, side, asset_id?, qty?, usd_amount?, tao_amount?, fee_tao? }
      - simulate: inputs { user_id, netuids, weights?, start_unix, end_unix, interval?, fee_pct?, slippage_pct? }

    The agent returns JSON artifacts with the underlying tool outputs.
    """

    def __init__(self, *, tools: Optional[Dict[str, Any]] = None) -> None:
        super().__init__("paper_trading")
        # Allow dependency injection for testability
        if tools is None:
            from tools.tools_paper_trading_client import (
                paper_get_or_create_wallet,
                paper_portfolio,
                paper_trade,
                paper_simulate,
            )
            tools = {
                "paper_get_or_create_wallet": paper_get_or_create_wallet,
                "paper_portfolio": paper_portfolio,
                "paper_trade": paper_trade,
                "paper_simulate": paper_simulate,
            }
        self._tools = tools

    def get_supported_intents(self) -> List[str]:
        return ["get_wallet", "portfolio", "trade", "simulate"]

    def process_request(self, request: AgentRequest) -> AgentResponse:  # noqa: C901 keep readable
        t = self._tools
        intent = request.intent
        inp = request.inputs or {}
        self.logger.info(f"paper intent={intent}")

        # Validate minimal required inputs
        uid = str(inp.get("user_id", "")).strip() if intent in ("get_wallet", "portfolio", "trade", "simulate") else ""
        if intent in ("get_wallet", "portfolio", "trade", "simulate") and not uid:
            return self._create_error_response(request.request_id, "missing user_id", "VALIDATION_ERROR", 0)

        try:
            if intent == "get_wallet":
                out = t["paper_get_or_create_wallet"].invoke({"user_id": uid}) if hasattr(t["paper_get_or_create_wallet"], "invoke") else t["paper_get_or_create_wallet"](user_id=uid)  # type: ignore[arg-type]
                art = self.create_artifact("json", uri="mem://paper_wallet", name="paper_wallet", metadata={"user_id": uid})
                ins = self.create_insight("Wallet Ready", f"Wallet ensured for user {uid}")
                resp = self._success_response(request, out, [art], [ins])
                return resp

            if intent == "portfolio":
                out = t["paper_portfolio"].invoke({"user_id": uid}) if hasattr(t["paper_portfolio"], "invoke") else t["paper_portfolio"](user_id=uid)
                art = self.create_artifact("json", uri="mem://paper_portfolio", name="paper_portfolio", metadata={"user_id": uid})
                ins = self.create_insight("Portfolio Snapshot", f"Retrieved portfolio for {uid}")
                return self._success_response(request, out, [art], [ins])

            if intent == "trade":
                payload = {k: v for k, v in inp.items() if k in ("user_id", "asset_type", "asset_id", "side", "qty", "usd_amount", "tao_amount", "fee_tao")}
                out = t["paper_trade"].invoke(payload) if hasattr(t["paper_trade"], "invoke") else t["paper_trade"](**payload)
                art = self.create_artifact("json", uri="mem://paper_trade", name="paper_trade", metadata={"user_id": uid})
                ins = self.create_insight("Trade Executed", f"{payload.get('side','?')} {payload.get('asset_type','?')}")
                return self._success_response(request, out, [art], [ins])

            if intent == "simulate":
                payload = {k: v for k, v in inp.items() if k in ("user_id", "netuids", "weights", "start_unix", "end_unix", "interval", "fee_pct", "slippage_pct")}
                out = t["paper_simulate"].invoke(payload) if hasattr(t["paper_simulate"], "invoke") else t["paper_simulate"](**payload)
                art = self.create_artifact("json", uri="mem://paper_simulate", name="paper_simulate", metadata={"user_id": uid})
                ins = self.create_insight("Simulation Complete", "Buy-and-hold results computed")
                return self._success_response(request, out, [art], [ins])

        except Exception as e:  # noqa: BLE001
            self.logger.error(f"paper agent error: {e}")
            return self._create_error_response(request.request_id, str(e), "EXECUTION_ERROR", 0)

        return self._create_error_response(request.request_id, f"unsupported intent: {intent}", "UNSUPPORTED", 0)

    def _success_response(self, request: AgentRequest, data: Any, artifacts, insights) -> AgentResponse:
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        resp = AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=[],
        )
        # Attach result in a conventional place (insight metadata)
        if insights:
            try:
                insights[0].tags.append("paper")  # type: ignore[attr-defined]
            except Exception:
                pass
        return resp

