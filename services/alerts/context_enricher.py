#!/usr/bin/env python3
"""
Alert context enrichment utilities.

Adds orchestrator shared_context snippets (portfolio summaries, strategy notes)
to alert notifications so Discord updates carry actionable context.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime


@dataclass
class SharedContextSnapshot:
    workflow_id: str
    shared_context: Dict[str, Any]
    updated_at: Optional[str]


def _workflow_dir() -> Path:
    base = os.getenv("WORKFLOW_STATE_DIR", "data/workflows")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_context_from_file(path: Path) -> Optional[SharedContextSnapshot]:
    try:
        with open(path, "r") as f:
            data = json.load(f)
        ctx = data.get("shared_context") or {}
        if not isinstance(ctx, dict):
            return None
        return SharedContextSnapshot(
            workflow_id=data.get("workflow_id") or path.stem,
            shared_context=ctx,
            updated_at=data.get("updated_at"),
        )
    except Exception:
        return None


def load_shared_context(preferred_ids: Optional[List[str]] = None) -> Optional[SharedContextSnapshot]:
    """
    Load shared_context from orchestrator workflow state.

    Args:
        preferred_ids: Optional list of workflow_ids to try first.
    """
    wf_dir = _workflow_dir()

    # Preferred ids first
    for wid in preferred_ids or []:
        candidate = wf_dir / f"{wid}.json"
        if candidate.exists():
            snapshot = _load_context_from_file(candidate)
            if snapshot:
                return snapshot

    # Fallback to most recently modified workflow state
    try:
        candidates = sorted(
            [p for p in wf_dir.glob("*.json") if p.is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except Exception:
        candidates = []

    for path in candidates:
        snapshot = _load_context_from_file(path)
        if snapshot:
            return snapshot

    return None


def _format_positions(positions: List[Dict[str, Any]], limit: int = 3) -> List[str]:
    rows = sorted(
        [p for p in positions if isinstance(p, dict)],
        key=lambda x: float(x.get("stake", x.get("tau", 0.0)) or 0.0),
        reverse=True,
    )
    lines: List[str] = []
    for row in rows[:limit]:
        netuid = row.get("netuid")
        stake_val = row.get("stake") or row.get("tau") or row.get("amount")
        weight = row.get("weight") or row.get("percent")
        hotkey = row.get("hotkey") or row.get("validator")
        pieces = []
        if netuid is not None:
            pieces.append(f"netuid {netuid}")
        if stake_val is not None:
            try:
                pieces.append(f"{float(stake_val):.3f} τ")
            except Exception:
                pieces.append(str(stake_val))
        if weight is not None:
            try:
                pieces.append(f"{float(weight)*100:.1f}%")
            except Exception:
                pieces.append(str(weight))
        if hotkey:
            pieces.append(str(hotkey)[:12])
        if pieces:
            lines.append(" • " + " · ".join(pieces))
    return lines


def build_enriched_message(alert_data: Dict[str, Any], base_message: str, *, preferred_workflows: Optional[List[str]] = None) -> str:
    """
    Append shared context snippets to an alert message.

    Returns the original message if no relevant context is available.
    """
    snapshot = load_shared_context(preferred_workflows)
    if not snapshot:
        return base_message

    ctx = snapshot.shared_context
    if not isinstance(ctx, dict):
        return base_message

    extra_lines: List[str] = []
    alert_type = alert_data.get("alert_type")

    # Portfolio enrichment for market alerts
    if alert_type in {"price_change", "volume_spike", "subnet_performance", "portfolio_drift"}:
        portfolio = ctx.get("portfolio") or {}
        summary = portfolio.get("portfolio_summary") if isinstance(portfolio, dict) else {}
        total_value = summary.get("total_value") or portfolio.get("total_value")
        available = summary.get("available_balance") or portfolio.get("available_balance")
        if total_value is not None:
            try:
                extra_lines.append(f"Total stake: {float(total_value):.3f} τ")
            except Exception:
                extra_lines.append(f"Total stake: {total_value}")
        if available is not None:
            try:
                extra_lines.append(f"Liquid: {float(available):.3f} τ")
            except Exception:
                extra_lines.append(f"Liquid: {available}")
        positions = portfolio.get("positions")
        if isinstance(positions, list):
            pos_lines = _format_positions(positions)
            if pos_lines:
                extra_lines.append("Top positions:")
                extra_lines.extend(pos_lines)

    # Strategy context
    if alert_type in {"strategy", "strategy_signal", "trade_recommendation"}:
        strategy = ctx.get("strategy") or {}
        name = strategy.get("name") or strategy.get("strategy_name")
        if name:
            extra_lines.append(f"Strategy: {name}")
        if isinstance(strategy.get("recommendations"), list):
            recs = strategy["recommendations"][:3]
            for rec in recs:
                if not isinstance(rec, dict):
                    continue
                desc = rec.get("summary") or rec.get("description")
                netuid = rec.get("netuid")
                if desc:
                    line = f"• {desc[:80]}"
                    if netuid is not None:
                        line += f" (netuid {netuid})"
                    extra_lines.append(line)

    if not extra_lines:
        return base_message

    timestamp = snapshot.updated_at
    header = "\n\n📎 Context"
    if timestamp:
        try:
            ts = datetime.fromisoformat(timestamp).strftime("%H:%M:%S")
            header += f" • {ts} UTC"
        except Exception:
            pass
    context_block = header + "\n" + "\n".join(extra_lines)
    return f"{base_message}{context_block}"


__all__ = [
    "build_enriched_message",
    "load_shared_context",
]
