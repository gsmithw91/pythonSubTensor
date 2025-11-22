from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from concurrent.futures import ThreadPoolExecutor, as_completed
from agents.base.agent_contract import create_agent_request
from config.logging_config import get_logger, set_context
from .message_bus import get_global_bus


logger = get_logger("orch.helpers", extra={"service": "bus"})


def publish_agent_request(
    topic: str,
    *,
    actor: str,
    intent: str,
    inputs: Dict[str, Any],
    timeout_s: float = 10.0,
    retries: int = 0,
    backoff_s: float = 0.5,
) -> Optional[Dict[str, Any]]:
    """Publish an AgentRequest to a topic and wait for the first response.

    Returns the published completion payload (if any). Simple retry with backoff.
    """
    bus = get_global_bus()
    req = create_agent_request(actor=actor, intent=intent, inputs=inputs)
    # Propagate correlation context for logging
    try:
        user_id = None
        if isinstance(inputs, dict):
            user_id = inputs.get("user_id") or (inputs.get("discord") or {}).get("user_id")
        set_context(request_id=req.request_id, agent=actor, user_id=user_id)
    except Exception:
        pass
    payload = {"request": req.to_dict()}
    attempt = 0
    while True:
        attempt += 1
        # Carry correlation_id as request_id for downstream bridges
        out = bus.ask(topic, {**payload, "correlation_id": req.request_id}, timeout=timeout_s)
        if out is not None:
            return out  # type: ignore[no-any-return]
        if attempt > max(0, retries):
            return None
        time.sleep(max(0.0, backoff_s))

def fanout_and_gather(
    requests: List[Dict[str, Any]],
    timeout_s: float = 10.0,
    concurrency: int = 4,
    retries: int = 0,
    backoff_s: float = 0.5,
) -> List[Optional[Dict[str, Any]]]:
    """Fan out multiple agent requests with limited parallelism and gather results.

    Each request: {topic, actor, intent, inputs}. Returns list of responses (or None).
    """
    if not requests:
        return []
    results: List[Optional[Dict[str, Any]]] = [None] * len(requests)

    def _do(idx: int, spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        return publish_agent_request(
            spec.get("topic", ""),
            actor=spec.get("actor", "orchestrator"),
            intent=spec.get("intent", ""),
            inputs=spec.get("inputs", {}),
            timeout_s=timeout_s,
            retries=retries,
            backoff_s=backoff_s,
        )

    workers = max(1, int(concurrency))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_do, i, req): i for i, req in enumerate(requests)}
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                results[idx] = fut.result()
            except Exception as e:  # noqa: BLE001
                logger.error(f"fanout task failed: {e}")
                results[idx] = None
    return results
