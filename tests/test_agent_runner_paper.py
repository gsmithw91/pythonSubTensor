from __future__ import annotations

from typing import Any, Dict

from agents.adapters.paper_trading_contract_agent import PaperTradingContractAgent
from agents.base.agent_contract import create_agent_request
from services.events.agent_runner import AgentTaskRunner
from services.events.message_bus import MessageBus


def _stub_tool(name: str):
    def _fn(**kwargs):
        return {"success": True, "tool": name, "args": kwargs}
    return _fn


def test_agent_runner_handles_paper_get_wallet():
    # Arrange: stub tools and agent
    tools: Dict[str, Any] = {
        "paper_get_or_create_wallet": _stub_tool("paper_get_or_create_wallet"),
        "paper_portfolio": _stub_tool("paper_portfolio"),
        "paper_trade": _stub_tool("paper_trade"),
        "paper_simulate": _stub_tool("paper_simulate"),
    }
    agent = PaperTradingContractAgent(tools=tools)
    bus = MessageBus()
    runner = AgentTaskRunner("agent.paper", agent, bus=bus)
    runner.start()

    # Act: publish a request and collect answer via ask()
    req = create_agent_request(actor="paper_trading", intent="get_wallet", inputs={"user_id": "u123"})
    out = bus.ask("agent.paper", {"request": req.to_dict()}, timeout=1.0)

    # Assert
    assert out is not None
    assert out.get("request_id") == req.request_id

