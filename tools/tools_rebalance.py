"""
Portfolio Rebalance Tool

Computes an informed rebalance plan using risk tools and recent performance,
then (optionally) executes via btcli stake add/remove.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger
from logs.logger import setup_logger
rebalance_logger = get_logger("rebalance_tools", extra={"service":"rebalance"})

logger = setup_logger("rebalance", "logs/rebalance.log")


def _invoke(func, params: Dict[str, Any]):
    inv = getattr(func, 'invoke', None)
    return inv(params) if callable(inv) else func(**params)


@_lc_tool
def rebalance_portfolio(
    wallet_name: Optional[str] = None,
    dry_run: bool = True,
    target_count: int = 5,
    target_netuids: Optional[List[int]] = None,
    timeframe: str = "24h",
    res_hint: str = "5m",
    invest_amount: float = 0.0,
    risk_tolerance: str = "moderate",
    max_weight: float = 0.5,
    min_stake: float = 0.1,
    knowledge_prefer_docs: bool = True,
) -> Dict[str, Any]:
    """
    Build and (optionally) execute a portfolio rebalance plan.

    - If target_netuids not provided, selects candidates from recent performance and existing positions.
    - Computes target allocation via risk_dynamic_position_sizing.
    - Deltas are translated into btcli stake add/remove operations (unless dry_run).

    Returns: { success, plan: { current, target, deltas }, executed?: { add/remove results } }
    """
    try:
        # 1) Load current portfolio
        from tools.tools_stake_enhanced import get_portfolio_status
        port = _invoke(get_portfolio_status, {"wallet_name": wallet_name, "include_risk_metrics": False, "include_performance": False})
        if not port or not port.get("success", True):
            return {"success": False, "error": port.get("error", "failed to load portfolio")}
        positions = port.get("positions", [])
        current: Dict[int, float] = {}
        for p in positions:
            try:
                n = int(p.get("netuid"))
                amt = float(p.get("tao_value", 0.0))
                if amt > 0:
                    current[n] = current.get(n, 0.0) + amt
            except Exception:
                continue
        total_current = float(sum(current.values()))

        # 2) Choose candidate target netuids
        if target_netuids is None or len(target_netuids) == 0:
            # Select from returns summary + keep current holdings
            from tools.tools_returns_quick import quick_returns_summary
            rs = _invoke(quick_returns_summary, {"timeframe": timeframe, "res_hint": res_hint, "mode": "gainers", "top_n": max(10, target_count)})
            sample: List[int] = []
            for r in (rs.get("summary", {}).get("rows", []) if isinstance(rs, dict) else []):
                try:
                    nid = int(r.get("netuid"))
                    sample.append(nid)
                except Exception:
                    continue
            # keep existing first, then fill with top performers
            order = list(current.keys()) + [n for n in sample if n not in current]
            # Knowledge-aware boost: prefer subnets with fetched docs
            if knowledge_prefer_docs and order:
                try:
                    from tools.tools_subnet_docs_db import get_subnet_doc
                    def has_doc(n: int) -> bool:
                        try:
                            res = get_subnet_doc(n)
                            if res and res.get("rows"):
                                st = (res["rows"][0].get("status") or "").lower()
                                return st == "fetched"
                        except Exception:
                            return False
                        return False
                    order = sorted(order, key=lambda n: (not has_doc(int(n)), n))
                except Exception:
                    pass
            target_netuids = order[:max(target_count, len(current))]

        # 3) Compute target allocation with risk sizing
        from tools.tools_risk import risk_dynamic_position_sizing
        total_amount = float(total_current + max(0.0, invest_amount))
        if total_amount <= 0:
            return {"success": False, "error": "total target amount is zero"}
        rp = _invoke(risk_dynamic_position_sizing, {
            "netuids": target_netuids,
            "total_amount": total_amount,
            "timeframe": timeframe,
            "res_hint": res_hint,
            "max_weight": max_weight,
            "min_stake": min_stake,
            "risk_tolerance": risk_tolerance,
        })
        if not rp or not rp.get("success", True):
            return {"success": False, "error": rp.get("error", "risk sizing failed")}
        alloc = rp.get("allocation", {})
        target: Dict[int, float] = {int(k): float(v) for k, v in alloc.items()}

        # 4) Compute deltas
        deltas: Dict[int, float] = {}
        for n in set(list(current.keys()) + list(target.keys())):
            want = float(target.get(n, 0.0))
            have = float(current.get(n, 0.0))
            d = want - have
            # do not create tiny ops
            if abs(d) >= float(min_stake):
                deltas[n] = round(d, 6)

        plan = {
            "current": current,
            "target": target,
            "deltas": deltas,
            "total_current": total_current,
            "total_target": total_amount,
            "target_netuids": target_netuids,
            "risk": {"risk_tolerance": risk_tolerance, "max_weight": max_weight},
        }
        # Attach doc status summary for UI transparency
        try:
            from tools.tools_subnet_docs_db import get_subnet_doc
            doc_status = {}
            for n in target_netuids:
                try:
                    res = get_subnet_doc(int(n))
                    if res and res.get("rows"):
                        row = res["rows"][0]
                        doc_status[int(n)] = {
                            "status": row.get("status"),
                            "title": row.get("title"),
                            "source_url": row.get("source_url"),
                        }
                    else:
                        doc_status[int(n)] = {"status": "missing"}
                except Exception:
                    doc_status[int(n)] = {"status": "unknown"}
            plan["doc_status"] = doc_status
        except Exception:
            pass
        if dry_run:
            return {"success": True, "plan": plan, "executed": False}

        # 5) Execute deltas via btcli (add/remove)
        from tools.tools_btcli import btcli_stake_add, btcli_stake_remove
        exec_results: List[Dict[str, Any]] = []
        for n, d in deltas.items():
            if d > 0:
                res_add = _invoke(btcli_stake_add, {"netuid": int(n), "amount": float(d), "wallet_name": wallet_name, "auto_confirm": True})
                exec_results.append({"netuid": n, "action": "add", "amount": d, "result": res_add})
            else:
                amt = abs(float(d))
                res_rm = _invoke(btcli_stake_remove, {"netuid": int(n), "amount": amt, "wallet_name": wallet_name, "auto_confirm": True})
                exec_results.append({"netuid": n, "action": "remove", "amount": amt, "result": res_rm})

        return {"success": True, "plan": plan, "executed": True, "results": exec_results}
    except Exception as e:
        logger.error(f"rebalance_portfolio failed: {e}")
        return {"success": False, "error": str(e)}
