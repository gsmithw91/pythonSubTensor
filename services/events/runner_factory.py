from __future__ import annotations

from typing import Dict, List

from config.logging_config import get_logger
from .agent_runner import AgentTaskRunner
from .message_bus import get_global_bus
from .runner_registry import register_agent_runner, start_registered_agent_runners
from agents.adapters.paper_trading_contract_agent import PaperTradingContractAgent
from agents.adapters.alert_contract_agent import AlertContractAgent
from agents.adapters.analysis_contract_agent import AnalysisContractAgent
from agents.adapters.strategy_contract_agent import StrategyContractAgent
from agents.adapters.decision_contract_agent import DecisionContractAgent
from agents.adapters.stake_contract_agent import StakeContractAgent
from agents.adapters.generic_command_adapter import GenericCommandAdapter


logger = get_logger("runner_factory", extra={"service": "bus"})


def start_default_agent_runners() -> Dict[str, AgentTaskRunner]:
    """Start a small set of bus-backed agent runners.

    Topics:
      - agent.paper  -> PaperTradingContractAgent
      - agent.alert  -> AlertContractAgent
    """
    bus = get_global_bus()
    runners: Dict[str, AgentTaskRunner] = {}

    # Register defaults (extensible ECS-style mapping)
    register_agent_runner("agent.paper", lambda: PaperTradingContractAgent())
    register_agent_runner("agent.alert", lambda: AlertContractAgent())
    register_agent_runner("agent.analysis", lambda: AnalysisContractAgent())
    register_agent_runner("agent.strategy", lambda: StrategyContractAgent())
    register_agent_runner("agent.decision", lambda: DecisionContractAgent())
    register_agent_runner("agent.stake", lambda: StakeContractAgent())
    # Generic fallbacks for broader coverage of legacy agents
    register_agent_runner("agent.database", lambda: GenericCommandAdapter("database_agent"))
    register_agent_runner("agent.data", lambda: GenericCommandAdapter("data_agent"))
    register_agent_runner("agent.liquidity", lambda: GenericCommandAdapter("liquidity_agent"))
    register_agent_runner("agent.knowledge", lambda: GenericCommandAdapter("knowledge_agent"))

    # Start all registered
    started = start_registered_agent_runners()
    logger.info("Started default agent runners: %s", ", ".join(started.keys()))
    return started
