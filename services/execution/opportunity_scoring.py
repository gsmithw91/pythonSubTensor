"""Utilities for turning harvest candidates into actionable opportunity plans."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional

DEFAULT_THRESHOLDS: Dict[str, float] = {
    "profit_take_pct": 12.0,          # unrealized PnL % that promotes profit taking
    "hold_drawdown_pct": -8.0,        # unrealized PnL % where we prefer to wait for recovery
    "momentum_positive_pct": 4.0,     # recent return % considered favourable momentum
    "momentum_negative_pct": -3.0,    # recent return % considered negative momentum
    "momentum_hold_pct": 8.0,         # recent return % above which we prefer to ride momentum
    "reentry_buffer_pct": 6.0,        # % dip from current price before re-entry trigger
    "redeploy_bias": 6.0,             # score bonus (percentage points) when redeploying
}


@dataclass
class Opportunity:
    """Structured recommendation for what to do with a harvest candidate."""

    netuid: int
    action: str
    score: float
    alpha_suggested: float
    estimated_unstake_tao: float
    reason: str
    signals: List[str]
    redeploy_weight: float
    current_price_tao: Optional[float] = None
    target_price_tao: Optional[float] = None
    return_pct: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    priority: Optional[str] = None
    hold_hours: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert dataclass instance to JSON-friendly dict."""
        data = {
            "netuid": self.netuid,
            "action": self.action,
            "score": round(self.score, 2),
            "alpha_suggested": round(self.alpha_suggested, 6),
            "estimated_unstake_tao": round(self.estimated_unstake_tao, 6),
            "reason": self.reason,
            "signals": self.signals,
            "redeploy_weight": round(self.redeploy_weight, 4),
            "current_price_tao": self.current_price_tao,
            "target_price_tao": self.target_price_tao,
            "return_pct": self.return_pct,
            "unrealized_pnl_pct": self.unrealized_pnl_pct,
            "priority": self.priority,
            "hold_hours": self.hold_hours,
        }
        # Remove None values for cleaner payloads
        return {k: v for k, v in data.items() if v is not None}


def _merge_thresholds(overrides: Optional[Dict[str, float]]) -> Dict[str, float]:
    merged = dict(DEFAULT_THRESHOLDS)
    if overrides:
        for key, value in overrides.items():
            if value is None:
                continue
            try:
                merged[key] = float(value)
            except Exception:
                continue
    return merged


def extract_portfolio_pulse(snapshot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Normalize portfolio snapshots into summary + per-netuid quick lookup."""

    def _to_float(val: Any) -> Optional[float]:
        try:
            if val is None:
                return None
            return float(val)
        except Exception:
            return None

    data = snapshot or {}
    if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict):
        data = data["data"]

    portfolio = data.get("portfolio") if isinstance(data, dict) else {}
    if not isinstance(portfolio, dict):
        portfolio = data

    summary = portfolio.get("portfolio_summary")
    if not isinstance(summary, dict):
        summary = data.get("portfolio_summary", {})
        if not isinstance(summary, dict):
            summary = {}

    positions_raw: Iterable[Dict[str, Any]] = []
    if isinstance(portfolio.get("positions"), list):
        positions_raw = portfolio["positions"]  # type: ignore[assignment]
    elif isinstance(data.get("positions"), list):
        positions_raw = data["positions"]  # type: ignore[assignment]

    positions: Dict[int, Dict[str, Any]] = {}
    for pos in positions_raw:
        if not isinstance(pos, dict):
            continue
        netuid = pos.get("netuid") or pos.get("subnet") or pos.get("id")
        try:
            netuid_int = int(netuid)
        except Exception:
            continue
        positions[netuid_int] = {
            "alpha_amount": _to_float(pos.get("alpha_amount") or pos.get("alpha")),
            "tao_value": _to_float(pos.get("tao_value") or pos.get("value_tao")),
            "price_tao_per_alpha": _to_float(
                pos.get("price_tao_per_alpha")
                or pos.get("tao_price")
                or pos.get("latest_price")
            ),
            "raw": pos,
        }

    return {
        "summary": summary,
        "positions": positions,
        "portfolio": portfolio,
    }


def score_opportunities(
    portfolio_pulse: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    redeploy_amount_tao: float,
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Score harvest candidates and classify their recommended follow-up action."""

    merged_thresholds = _merge_thresholds(thresholds)
    summary = portfolio_pulse.get("summary") if isinstance(portfolio_pulse, dict) else {}
    summary = summary if isinstance(summary, dict) else {}

    available_balance = 0.0
    total_value = 0.0
    try:
        available_balance = float(summary.get("available_balance", 0.0) or 0.0)
    except Exception:
        pass
    try:
        total_value = float(summary.get("total_value", 0.0) or 0.0)
    except Exception:
        pass

    total_unstake = 0.0
    for c in candidates or []:
        try:
            total_unstake += max(0.0, float(c.get("tao_estimate") or 0.0))
        except Exception:
            continue
    redeploy_amount = max(0.0, float(redeploy_amount_tao or 0.0))
    redeploy_weight_denom = total_unstake if total_unstake > 1e-6 else 0.0

    opportunities: List[Opportunity] = []
    action_counts: Dict[str, int] = {}
    positions = portfolio_pulse.get("positions") if isinstance(portfolio_pulse, dict) else {}
    positions = positions if isinstance(positions, dict) else {}

    for cand in candidates or []:
        try:
            netuid = int(cand.get("netuid"))
        except Exception:
            continue

        alpha_suggested = float(cand.get("alpha_suggested", 0.0) or 0.0)
        tao_estimate = float(cand.get("tao_estimate", 0.0) or 0.0)
        return_pct_raw = cand.get("return_pct")
        unrealized_pnl_pct_raw = cand.get("unrealized_pnl_pct")
        hold_hours_raw = cand.get("hold_hours")
        priority = cand.get("priority")

        return_pct = None
        unrealized_pnl_pct = None
        hold_hours = None
        try:
            if return_pct_raw is not None:
                return_pct = float(return_pct_raw)
        except Exception:
            return_pct = None
        try:
            if unrealized_pnl_pct_raw is not None:
                unrealized_pnl_pct = float(unrealized_pnl_pct_raw)
        except Exception:
            unrealized_pnl_pct = None
        try:
            if hold_hours_raw is not None:
                hold_hours = float(hold_hours_raw)
        except Exception:
            hold_hours = None

        pos_entry = positions.get(netuid, {})
        current_price = cand.get("price_tao_per_alpha")
        if current_price is None:
            current_price = pos_entry.get("price_tao_per_alpha")
        try:
            if current_price is not None:
                current_price = float(current_price)
        except Exception:
            current_price = None

        signals: List[str] = []
        action = "harvest_and_hold"
        base_score = 0.0

        if unrealized_pnl_pct is not None:
            base_score += unrealized_pnl_pct
        if return_pct is not None:
            base_score += return_pct * 0.5

        profit_take_threshold = merged_thresholds["profit_take_pct"]
        momentum_neg_threshold = merged_thresholds["momentum_negative_pct"]
        momentum_pos_threshold = merged_thresholds["momentum_positive_pct"]
        momentum_hold_threshold = merged_thresholds["momentum_hold_pct"]
        drawdown_threshold = merged_thresholds["hold_drawdown_pct"]
        reentry_buffer = merged_thresholds["reentry_buffer_pct"]
        redeploy_bias = merged_thresholds["redeploy_bias"]

        target_price = None
        redeploy_weight = (tao_estimate / redeploy_weight_denom) if redeploy_weight_denom else 0.0

        if return_pct is not None and return_pct >= momentum_hold_threshold:
            signals.append(f"Momentum strong {return_pct:.1f}% ≥ {momentum_hold_threshold:.1f}%")
            action = "hold_for_momentum"
            base_score += max(0.0, (return_pct or 0.0))
        elif unrealized_pnl_pct is not None and unrealized_pnl_pct >= profit_take_threshold:
            signals.append(f"Unrealized PnL {unrealized_pnl_pct:.1f}% ≥ {profit_take_threshold:.1f}%")
            if return_pct is not None and return_pct <= momentum_neg_threshold:
                signals.append(f"Momentum cooling {return_pct:.1f}% ≤ {momentum_neg_threshold:.1f}%")
                action = "harvest_and_hold"
            elif redeploy_amount > 0:
                signals.append("Redeploy budget available")
                action = "harvest_and_redeploy"
                base_score += redeploy_bias
            else:
                action = "harvest_and_hold"
        elif unrealized_pnl_pct is not None and unrealized_pnl_pct <= drawdown_threshold:
            signals.append(f"Drawdown {unrealized_pnl_pct:.1f}% ≤ {drawdown_threshold:.1f}%")
            action = "monitor_for_entry"
            if current_price and reentry_buffer > 0:
                target_price = round(current_price * (1 - reentry_buffer / 100.0), 6)
                signals.append(f"Watch for re-entry near {target_price} TAO/α (-{reentry_buffer:.1f}%)")
        elif return_pct is not None and return_pct <= momentum_neg_threshold:
            signals.append(f"Negative momentum {return_pct:.1f}%")
            action = "harvest_and_hold" if redeploy_amount <= 0 else "harvest_and_redeploy"
        else:
            # Favour redeploy when we have budget and positive momentum
            if redeploy_amount > 0 and (return_pct or 0.0) >= momentum_pos_threshold:
                signals.append(f"Positive momentum {return_pct:.1f}% ≥ {momentum_pos_threshold:.1f}%")
                action = "harvest_and_redeploy"
                base_score += redeploy_bias / 2
            elif redeploy_amount > 0:
                signals.append("Redeploy available; neutral momentum")
                action = "harvest_and_redeploy"
            else:
                signals.append("No redeploy budget; hold proceeds")
                action = "harvest_and_hold"

        score = max(0.0, min(100.0, base_score))
        reason = cand.get("reason") or signals[0] if signals else "signal"
        opportunity = Opportunity(
            netuid=netuid,
            action=action,
            score=score,
            alpha_suggested=alpha_suggested,
            estimated_unstake_tao=tao_estimate,
            reason=reason,
            signals=signals or [reason],
            redeploy_weight=redeploy_weight,
            current_price_tao=current_price if current_price is not None else None,
            target_price_tao=target_price,
            return_pct=return_pct,
            unrealized_pnl_pct=unrealized_pnl_pct,
            priority=priority,
            hold_hours=hold_hours,
        )
        opportunities.append(opportunity)
        action_counts[action] = action_counts.get(action, 0) + 1

    return {
        "success": True,
        "opportunities": [o.to_dict() for o in opportunities],
        "summary": {
            "total_candidates": len(opportunities),
            "available_balance": round(available_balance, 6),
            "total_value": round(total_value, 6),
            "total_unstake_tao": round(total_unstake, 6),
            "redeploy_budget_tao": round(redeploy_amount, 6),
            "action_counts": action_counts,
            "thresholds": merged_thresholds,
        },
    }
