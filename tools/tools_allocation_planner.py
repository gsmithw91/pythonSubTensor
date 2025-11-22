"""
Staking Allocation Planner

Plans how to deploy a specified TAO amount across subnets using simple strategies
while honoring a freeze list of existing positions that must not change.

Strategies:
- equal_weight: split new TAO equally across candidates (buy-only)
- momentum: allocate new TAO by ML score (buy-only)
- risk: correlation-aware sizing over allowed subnets (can buy/sell within allowed)

Returns a plan with target TAO amounts, target allocation %, and concrete
add/remove actions. Can optionally execute the actions via btcli tools.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover - optional dependency
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger
planner_logger = get_logger("allocation_planner", extra={"service":"stake"})


def _invoke(func, params: Dict[str, Any]):
    inv = getattr(func, 'invoke', None)
    return inv(params) if callable(inv) else func(**params)


def _portfolio_snapshot(wallet_name: Optional[str]) -> Tuple[float, Dict[int, float], Dict[int, float], List[Dict[str, Any]]]:
    """Fetch current portfolio totals and per-netuid TAO/alpha maps.

    Returns:
        total_current_tao, current_tao_by_netuid, current_alpha_by_netuid, positions
    """
    from tools.tools_stake_enhanced import get_portfolio_status

    res = _invoke(get_portfolio_status, {"wallet_name": wallet_name, "include_risk_metrics": False, "include_performance": False})
    data = (res or {}).get("data") if isinstance(res, dict) else {}
    portfolio = (data or {}).get("portfolio") if isinstance(data, dict) else {}
    # Be tolerant to shape changes: allocations vs allocation, totals in summary
    positions = list(portfolio.get("positions") or [])
    # Build TAO and alpha maps from positions to avoid relying on allocations shape
    tao_map: Dict[int, float] = {}
    alpha_map: Dict[int, float] = {}
    for p in positions:
        try:
            n = int(p.get("netuid"))
            tao = float(p.get("tao_value", 0.0) or 0.0)
            alp = float(p.get("alpha_amount", 0.0) or 0.0)
            if tao > 0:
                tao_map[n] = tao_map.get(n, 0.0) + tao
            if alp > 0:
                alpha_map[n] = alpha_map.get(n, 0.0) + alp
        except Exception:
            continue
    total_current = float(sum(tao_map.values()))
    return total_current, tao_map, alpha_map, positions


def _pick_candidates(provided: Optional[List[int]],
                     current_keys: List[int],
                     freeze: List[int],
                     top_n: int,
                     timeframe: str,
                     res_hint: str) -> List[int]:
    if provided:
        # Normalize and drop frozen
        return [int(n) for n in provided if int(n) not in set(freeze)]
    try:
        from tools.tools_returns_quick import quick_returns_summary
        rs = _invoke(quick_returns_summary, {"timeframe": timeframe, "res_hint": res_hint, "mode": "gainers", "top_n": max(10, int(top_n or 10))})
        perf: List[int] = []
        for r in (rs.get("summary", {}).get("rows", []) if isinstance(rs, dict) else []):
            try:
                perf.append(int(r.get("netuid")))
            except Exception:
                continue
        # Union of current (non-frozen) and top performers
        out: List[int] = []
        seen = set()
        for n in list(current_keys) + perf:
            if n in seen or n in set(freeze):
                continue
            out.append(n)
            seen.add(n)
        return out[: max(int(top_n or 10), len(current_keys))]
    except Exception:
        # Fallback to just current holdings (non-frozen)
        return [n for n in current_keys if n not in set(freeze)]


def _equal_weight_invest(amount: float, allow: List[int]) -> Dict[int, float]:
    if not allow:
        return {}
    each = float(amount) / float(len(allow))
    return {int(n): round(each, 6) for n in allow}


def _momentum_invest(amount: float, allow: List[int], timeframe: str, res_hint: str) -> Dict[int, float]:
    try:
        from tools.tools_strategy_ml import ml_optimize_allocation
        res = _invoke(ml_optimize_allocation, {
            "total_amount": float(amount),
            "netuids": allow,
            "timeframe": timeframe,
            "res_hint": res_hint,
            "top_n": max(1, min(len(allow), 10)),
        })
        if res.get("success"):
            return {int(k): float(v) for k, v in (res.get("allocation") or {}).items()}
    except Exception:
        pass
    return _equal_weight_invest(amount, allow)


def _risk_target(amount_total: float, allow: List[int], timeframe: str, res_hint: str,
                 max_weight: float, min_stake: float, risk_tolerance: str) -> Dict[int, float]:
    try:
        from tools.tools_risk import risk_dynamic_position_sizing
        rp = _invoke(risk_dynamic_position_sizing, {
            "netuids": allow,
            "total_amount": float(amount_total),
            "timeframe": timeframe,
            "res_hint": res_hint,
            "max_weight": max_weight,
            "min_stake": min_stake,
            "risk_tolerance": risk_tolerance,
        })
        if rp.get("success"):
            return {int(k): float(v) for k, v in (rp.get("allocation") or {}).items()}
    except Exception:
        pass
    # conservative fallback: equal weight
    return _equal_weight_invest(amount_total, allow)


def _to_actions(current_tao: Dict[int, float], current_alpha: Dict[int, float], target_tao: Dict[int, float],
                frozen: List[int], min_trade: float, min_trade_map: Optional[Dict[int, float]] = None) -> List[Dict[str, Any]]:
    actions: List[Dict[str, Any]] = []
    fz = set(int(n) for n in (frozen or []))
    all_keys = set(list(current_tao.keys()) + list(target_tao.keys()))
    for n in sorted(all_keys):
        c = float(current_tao.get(n, 0.0))
        t = float(target_tao.get(n, 0.0))
        if n in fz:
            # Enforce no-change explicitly
            t = c
        delta = round(t - c, 6)
        # Subnet-specific minimal trade guard
        local_min = float(min_trade_map.get(n, min_trade)) if isinstance(min_trade_map, dict) else float(min_trade)
        if abs(delta) < local_min:
            continue
        if delta > 0:
            actions.append({"type": "add_stake", "netuid": int(n), "amount_tao": float(delta)})
        else:
            # Convert TAO reduction to alpha proportionally by current position
            ct = max(1e-9, float(current_tao.get(n, 0.0)))
            calpha = float(current_alpha.get(n, 0.0))
            ratio = min(1.0, abs(delta) / ct) if ct > 0 else 0.0
            alpha_amt = round(calpha * ratio, 6)
            if alpha_amt <= 0:
                continue
            actions.append({"type": "remove_stake", "netuid": int(n), "amount_alpha": float(alpha_amt), "tao_equiv": abs(float(delta))})
    return actions


@_lc_tool
def plan_staking_allocation(
    amount: float,
    strategy: str = "risk",
    wallet_name: Optional[str] = None,
    candidate_netuids: Optional[List[int]] = None,
    freeze_netuids: Optional[List[int]] = None,
    top_n: int = 10,
    timeframe: str = "24h",
    res_hint: str = "5m",
    # Risk strategy params
    risk_tolerance: str = "moderate",
    max_weight: float = 0.5,
    min_stake: float = 0.1,
    # Trading heuristic
    threshold_pct: float = 2.0,
    min_trade_tao: float = 0.05,
    # Execution
    execute: bool = False,
    # Constraints
    no_sell: bool = False,
    # Per-subnet floors and local trade guards
    min_keep_tao: Optional[Dict[int, float]] = None,
    min_trade_map: Optional[Dict[int, float]] = None,
) -> Dict[str, Any]:
    """
    Build a staking plan for a given TAO amount and optional freeze list.

    - equal_weight: buys only; splits new TAO across candidates
    - momentum: buys only; splits by ML momentum scores
    - risk: allows buys/sells within allowed set to reach risk-weighted targets

    threshold_pct controls when to act: only propose actions where |drift| >= threshold.
    """
    try:
        amt = float(amount)
        if amt < 0:
            return {"success": False, "error": "amount must be non-negative"}

        total_current, cur_tao, cur_alpha, positions = _portfolio_snapshot(wallet_name)
        frozen = [int(n) for n in (freeze_netuids or [])]
        current_keys = list(cur_tao.keys())
        allow = _pick_candidates(candidate_netuids, current_keys, frozen, int(top_n or 10), timeframe, res_hint)

        target_tao: Dict[int, float] = {}
        strategy_key = str(strategy or "risk").lower().strip()
        if strategy_key in ("equal", "equal_weight", "ew"):
            new_alloc = _equal_weight_invest(amt, allow)
            # add on top of current
            target_tao = {n: float(cur_tao.get(n, 0.0)) + float(new_alloc.get(n, 0.0)) for n in set(list(cur_tao.keys()) + list(new_alloc.keys()))}
            # keep others unchanged
        elif strategy_key in ("momentum", "ml", "score"):
            new_alloc = _momentum_invest(amt, allow, timeframe, res_hint)
            target_tao = {n: float(cur_tao.get(n, 0.0)) + float(new_alloc.get(n, 0.0)) for n in set(list(cur_tao.keys()) + list(new_alloc.keys()))}
        else:  # risk (default)
            # Compute target for allowed set with total = current(allowed) + new amount
            cur_allowed = sum(cur_tao.get(n, 0.0) for n in allow)
            risk_cap = None
            try:
                from tools.tools_stake_enhanced import RISK_CONFIG as _RISK_CONFIG  # type: ignore
                risk_cap = float(_RISK_CONFIG.get("max_position_size_pct", 100.0)) / 100.0
            except Exception:
                risk_cap = None
            max_weight_adj = float(max_weight)
            if risk_cap is not None and risk_cap > 0:
                max_weight_adj = min(max_weight_adj, float(risk_cap))
            r_target = _risk_target(cur_allowed + amt, allow, timeframe, res_hint, float(max_weight_adj), float(min_stake), risk_tolerance)
            # Merge frozen (unchanged) + allowed target + untouched others
            target_tao = dict(cur_tao)
            for n in allow:
                target_tao[int(n)] = float(r_target.get(int(n), 0.0))
            for n in frozen:
                target_tao[int(n)] = float(cur_tao.get(int(n), 0.0))

        # Enforce no-sell constraint: never reduce current TAO on any subnet
        if bool(no_sell):
            for n, cur_val in list(cur_tao.items()):
                tval = float(target_tao.get(n, cur_val))
                if tval < cur_val:
                    target_tao[int(n)] = float(cur_val)

        # Apply per-subnet TAO floors (min-keep): never reduce below floor
        try:
            if isinstance(min_keep_tao, dict):
                for k, floor in list(min_keep_tao.items()):
                    try:
                        n = int(k)
                        fv = float(floor)
                    except Exception:
                        continue
                    # Only enforce for existing positions to avoid unintended new buys
                    if n in cur_tao:
                        target_tao[n] = max(float(target_tao.get(n, cur_tao.get(n, 0.0))), fv)
        except Exception:
            pass

        # Total target should equal total_current + amt (buy-only strategies may fall short if some candidates missing)
        target_total = float(sum(target_tao.values()))
        desired_total = float(total_current + amt)
        # Light normalization across allowed set if off by small epsilon
        eps = abs(desired_total - target_total)
        if eps > 1e-6 and allow:
            scale = (desired_total - sum(target_tao.get(n, 0.0) for n in frozen)) / max(1e-9, sum(target_tao.get(n, 0.0) for n in allow))
            if 0.5 < scale < 1.5:  # avoid wild corrections
                for n in allow:
                    target_tao[n] = round(float(target_tao.get(n, 0.0)) * scale, 6)
                target_total = float(sum(target_tao.values()))

        # Ensure aggregate purchases respect available new TAO (after enforcing no-sell constraints)
        positive_total = 0.0
        for n in allow:
            cur_val = float(cur_tao.get(n, 0.0))
            tgt_val = float(target_tao.get(n, cur_val))
            if tgt_val > cur_val:
                positive_total += (tgt_val - cur_val)
        available_new = max(0.0, float(amt))
        if positive_total > available_new + 1e-6 and positive_total > 0:
            scale = available_new / positive_total
            for n in allow:
                cur_val = float(cur_tao.get(n, 0.0))
                tgt_val = float(target_tao.get(n, cur_val))
                if tgt_val > cur_val:
                    target_tao[n] = round(cur_val + (tgt_val - cur_val) * scale, 6)
            target_total = float(sum(target_tao.values()))

        # Compute allocation percentages vs new total
        new_total = max(1e-9, float(sum(target_tao.values())))
        target_pct = {int(n): (float(v) / new_total) * 100.0 for n, v in target_tao.items() if float(v) > 0}

        # Build actions using a simple heuristic threshold
        actions = _to_actions(cur_tao, cur_alpha, target_tao, frozen, float(min_trade_tao), min_trade_map=min_trade_map)
        if bool(no_sell):
            actions = [a for a in actions if a.get("type") != "remove_stake"]
        # Filter actions by drift threshold (percent of new total)
        thr = max(0.0, float(threshold_pct))
        if thr > 0:
            filtered: List[Dict[str, Any]] = []
            for a in actions:
                n = int(a.get("netuid"))
                cur = float(cur_tao.get(n, 0.0))
                tgt = float(target_tao.get(n, cur))
                drift = abs(tgt - cur) / max(1e-9, tgt) * 100.0
                if drift + 1e-9 >= thr:
                    a2 = dict(a)
                    a2["drift_pct"] = round(drift, 4)
                    filtered.append(a2)
            actions = filtered

        plan = {
            "strategy": strategy_key,
            "wallet_name": wallet_name,
            "amount_new_tao": amt,
            "freeze_netuids": frozen,
            "no_sell": bool(no_sell),
            "min_keep_tao": {int(k): float(v) for k, v in (min_keep_tao or {}).items()} if isinstance(min_keep_tao, dict) else {},
            "min_trade_map": {int(k): float(v) for k, v in (min_trade_map or {}).items()} if isinstance(min_trade_map, dict) else {},
            "candidates": allow,
            "current_total_tao": round(total_current, 6),
            "target_total_tao": round(sum(target_tao.values()), 6),
            "target_tao": {int(k): round(float(v), 6) for k, v in target_tao.items()},
            "target_allocations_pct": {int(k): round(float(v), 6) for k, v in target_pct.items()},
            "actions": actions,
            "current_tao": {int(k): round(float(v), 6) for k, v in cur_tao.items()},
            "current_alpha": {int(k): round(float(v), 6) for k, v in cur_alpha.items()},
        }

        # Optional execution
        if execute and actions:
            from tools.tools_btcli import btcli_stake_add, btcli_stake_remove
            exec_results: List[Dict[str, Any]] = []
            for a in actions:
                try:
                    if a["type"] == "add_stake":
                        res2 = _invoke(btcli_stake_add, {"netuid": int(a["netuid"]), "amount": float(a["amount_tao"]), "wallet_name": wallet_name, "auto_confirm": True})
                    else:
                        res2 = _invoke(btcli_stake_remove, {"netuid": int(a["netuid"]), "amount": float(a["amount_alpha"]), "wallet_name": wallet_name, "auto_confirm": True})
                    exec_results.append({"action": a, "result": res2})
                except Exception as e:
                    exec_results.append({"action": a, "error": str(e)})
            plan["execution_results"] = exec_results

        return {"success": True, "plan": plan}
    except Exception as e:
        planner_logger.error(f"plan_staking_allocation failed: {e}")
        return {"success": False, "error": str(e)}
