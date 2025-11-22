from __future__ import annotations

from typing import Callable, Dict

from config.logging_config import get_logger
from .agent_runner import AgentTaskRunner
from .message_bus import get_global_bus


logger = get_logger("runner_registry", extra={"service": "bus"})

_REGISTRY: Dict[str, Callable[[], object]] = {}


def register_agent_runner(topic: str, factory: Callable[[], object]) -> None:
    """Register a topic -> agent factory. The factory must return a BaseAgent instance."""
    _REGISTRY[topic] = factory
    logger.info(f"Registered agent runner factory for {topic}")


def start_registered_agent_runners() -> Dict[str, AgentTaskRunner]:
    bus = get_global_bus()
    out: Dict[str, AgentTaskRunner] = {}
    for topic, factory in _REGISTRY.items():
        try:
            agent = factory()
            runner = AgentTaskRunner(topic, agent, bus=bus)
            runner.start()
            out[topic] = runner
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start runner for {topic}: {e}")
    logger.info(f"Started {len(out)} registered agent runners")
    return out

