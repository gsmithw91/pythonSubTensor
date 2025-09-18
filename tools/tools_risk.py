"""
Risk Engine Tools

Provides risk metrics, correlation-aware sizing, and portfolio-level risk evaluation.
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import math

import numpy as np
import pandas as pd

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
risk_tools_logger = get_logger("risk_tools", extra={"service":"risk"})
from logs.logger import setup_logger
from tools.tools_returns_quick import quick_returns_summary as _quick_returns

logger = setup_logger("risk_engine", "logs/risk_engine.log")


def _load_series(netuids: List[int], timeframe: str = "24h", res_hint: str = "5m", series_points: int = 200) -> Dict[int, np.ndarray]:
    """Load close series per netuid via quick_returns_summary (best-effort)."""
    try:
        res = _quick_returns(netuids=netuids, timeframe=timeframe, res_hint=res_hint, include_series=True, series_points=series_points)
        series_map: Dict[int, np.ndarray] = {}
        if res.get("success"):
            for row in res.get("summary", {}).get("rows", []):
                n = int(row.get("netuid"))
                s = row.get("series")
                if s and isinstance(s, list) and len(s) >= 5:
                    series_map[n] = np.array(s, dtype=float)
        return series_map
    except Exception as e:
        logger.error(f"load_series failed: {e}")
        return {}


def _pct_returns(series: np.ndarray) -> np.ndarray:
    if series is None or len(series) < 2:
        return np.array([])
    # series is normalized 0..100; compute deltas over previous value
    s = series.astype(float)
    prev = s[:-1]
    curr = s[1:]
    with np.errstate(divide='ignore', invalid='ignore'):
        pct = np.where(prev != 0, (curr - prev) / np.where(prev == 0, 1, prev), 0.0)
    return pct


def _invoke_tool(func, params: Dict[str, Any]):
    inv = getattr(func, 'invoke', None)
    if callable(inv):
        return inv(params)
    return func(**params)


@_lc_tool
def risk_compute_stats(netuids: List[int], timeframe: str = "24h", res_hint: str = "5m", series_points: int = 200) -> Dict[str, Any]:
    """
    Compute per-subnet risk stats: volatility (stdev), mean return, Sharpe approximation, max drawdown.
    """
    try:
        series_map = _load_series(netuids, timeframe, res_hint, series_points)
        out: Dict[int, Dict[str, float]] = {}
        for n, ser in series_map.items():
            pct = _pct_returns(ser)
            if len(pct) < 2:
                continue
            mu = float(np.mean(pct))
            sigma = float(np.std(pct))
            sharpe = float(mu / sigma) if sigma > 1e-9 else 0.0
            # crude drawdown on normalized series
            peak = -1e9
            maxdd = 0.0
            for v in ser:
                peak = max(peak, v)
                dd = (peak - v) / max(peak, 1e-9)
                if dd > maxdd:
                    maxdd = dd
            out[n] = {"mean_ret": mu, "vol": sigma, "sharpe": sharpe, "max_drawdown": float(maxdd)}
        return {"success": True, "stats": out, "count": len(out)}
    except Exception as e:
        logger.error(f"risk_compute_stats failed: {e}")
        return {"success": False, "error": str(e)}


# --- Minimal wrappers for unified agent imports ---
@_lc_tool
def assess_portfolio_risk(
    allocation_map: Dict[str, float],
    netuids: Optional[List[int]] = None,
    timeframe: str = "24h",
    res_hint: str = "5m",
) -> Dict[str, Any]:
    """Wrapper around risk_portfolio_metrics providing a higher-level name."""
    # Use _invoke_tool to handle both LangChain and direct calls properly
    return _invoke_tool(risk_portfolio_metrics, {
        "allocation_map": allocation_map,
        "netuids": netuids,
        "timeframe": timeframe,
        "res_hint": res_hint
    })


@_lc_tool
def calculate_risk_metrics(
    netuids: List[int],
    timeframe: str = "24h",
    res_hint: str = "5m",
    series_points: int = 200,
) -> Dict[str, Any]:
    """Aggregate core risk metrics: per-subnet stats and correlation matrix."""
    stats = risk_compute_stats(netuids=netuids, timeframe=timeframe, res_hint=res_hint, series_points=series_points)
    corr = risk_correlation_matrix(netuids=netuids, timeframe=timeframe, res_hint=res_hint, series_points=series_points)
    return {"success": stats.get("success") and corr.get("success"), "stats": stats, "correlation": corr}


@_lc_tool
def generate_risk_report(
    netuids: List[int],
    allocation_map: Optional[Dict[str, float]] = None,
    timeframe: str = "24h",
    res_hint: str = "5m",
) -> Dict[str, Any]:
    """Produce a concise risk report combining stats, correlations, and optional portfolio metrics."""
    report: Dict[str, Any] = {}
    stats = risk_compute_stats(netuids=netuids, timeframe=timeframe, res_hint=res_hint)
    corr = risk_correlation_matrix(netuids=netuids, timeframe=timeframe, res_hint=res_hint)
    report["per_subnet"] = stats
    report["correlation"] = corr
    if allocation_map:
        port = _invoke_tool(risk_portfolio_metrics, {
            "allocation_map": allocation_map,
            "netuids": netuids,
            "timeframe": timeframe,
            "res_hint": res_hint
        })
        report["portfolio"] = port
    ok = (stats.get("success") and corr.get("success") and (report.get("portfolio", {"success": True}).get("success")))
    return {"success": bool(ok), "report": report}


@_lc_tool
def risk_correlation_matrix(netuids: List[int], timeframe: str = "24h", res_hint: str = "5m", series_points: int = 200) -> Dict[str, Any]:
    """
    Compute correlation matrix across subnets based on recent percent changes.
    Returns a dict: { matrix: [[...]], order: [netuids...] }.
    """
    try:
        series_map = _load_series(netuids, timeframe, res_hint, series_points)
        order = [n for n in series_map.keys()]
        if len(order) < 2:
            return {"success": True, "matrix": [[1.0]], "order": order}
        # build returns matrix
        rets = []
        for n in order:
            pct = _pct_returns(series_map[n])
            if len(pct) == 0:
                pct = np.zeros(1)
            rets.append(pct)
        # pad to equal length
        maxlen = max(len(x) for x in rets)
        rets2 = [np.pad(x, (maxlen - len(x), 0), mode='edge') if len(x) < maxlen else x for x in rets]
        mat = np.vstack(rets2)
        corr = np.corrcoef(mat)
        corr = np.nan_to_num(corr, nan=0.0)
        return {"success": True, "matrix": corr.tolist(), "order": order}
    except Exception as e:
        logger.error(f"risk_correlation_matrix failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def risk_dynamic_position_sizing(
    total_amount: float,
    netuids: List[int],
    timeframe: str = "24h",
    res_hint: str = "5m",
    max_weight: float = 0.5,
    min_stake: float = 0.1,
    risk_tolerance: str = "moderate"
) -> Dict[str, Any]:
    """
    Compute correlation-aware, inverse-volatility weighted position sizes.
    Caps per-subnet weight and returns TAO amounts per netuid.
    """
    try:
        stats_res = _invoke_tool(risk_compute_stats, {"netuids": netuids, "timeframe": timeframe, "res_hint": res_hint})
        corr_res = _invoke_tool(risk_correlation_matrix, {"netuids": netuids, "timeframe": timeframe, "res_hint": res_hint})
        if not stats_res.get("success"):
            return {"success": False, "error": stats_res.get("error", "stats failed")}
        if not corr_res.get("success"):
            return {"success": False, "error": corr_res.get("error", "corr failed")}
        stats = stats_res["stats"]
        order = corr_res["order"]
        # inverse vol weights with correlation penalty
        vols = np.array([max(1e-6, stats.get(n, {}).get("vol", 1.0)) for n in order], dtype=float)
        inv_vol = 1.0 / vols
        # correlation penalty: average correlation to others
        C = np.array(corr_res["matrix"], dtype=float)
        avg_corr = np.array([np.mean(np.delete(C[i], i)) if C.shape[0] > 1 else 0.0 for i in range(C.shape[0])])
        penalty = 1.0 + np.clip(avg_corr, 0.0, 0.9)  # penalize positively correlated assets
        raw = inv_vol / penalty
        raw = np.clip(raw, 1e-9, None)
        w = raw / np.sum(raw)
        # adjust by risk tolerance
        if str(risk_tolerance).lower() == "low":
            w = w * 0.8
        elif str(risk_tolerance).lower() == "high":
            w = w * 1.1
        # cap per-subnet weight and renormalize
        cap = float(max_weight)
        w = np.minimum(w, cap)
        w = w / np.sum(w)
        amounts = (w * float(total_amount)).tolist()
        # enforce minimum stake by pruning tiny allocations
        alloc: Dict[int, float] = {}
        for i, n in enumerate(order):
            if amounts[i] >= min_stake:
                alloc[int(n)] = round(float(amounts[i]), 6)
        return {"success": True, "allocation": alloc, "weights": w.tolist(), "order": order}
    except Exception as e:
        logger.error(f"risk_dynamic_position_sizing failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def risk_portfolio_metrics(
    allocation_map: Dict[str, float],
    netuids: Optional[List[int]] = None,
    timeframe: str = "24h",
    res_hint: str = "5m"
) -> Dict[str, Any]:
    """
    Compute simple portfolio VaR and concentration metrics.
    VaR (normal approx) uses covariance from correlation and per-subnet vol; 95% z=1.645.
    """
    try:
        if not allocation_map:
            return {"success": False, "error": "empty allocation map"}
        if netuids is None:
            netuids = [int(k) for k in allocation_map.keys()]
        stats_res = _invoke_tool(risk_compute_stats, {"netuids": netuids, "timeframe": timeframe, "res_hint": res_hint})
        corr_res = _invoke_tool(risk_correlation_matrix, {"netuids": netuids, "timeframe": timeframe, "res_hint": res_hint})
        if not stats_res.get("success") or not corr_res.get("success"):
            return {"success": False, "error": "failed to compute risk inputs"}
        order = corr_res["order"]
        # build weight vector in TAO, then convert to normalized weights
        amounts_vec = np.array([float(allocation_map.get(str(n), 0.0)) for n in order])
        total = float(np.sum(amounts_vec))
        if total <= 0:
            return {"success": False, "error": "zero total allocation"}
        weights = amounts_vec / total
        vols = np.array([stats_res["stats"].get(n, {}).get("vol", 0.05) for n in order])
        corr = np.array(corr_res["matrix"], dtype=float)
        cov = np.outer(vols, vols) * corr
        port_var = float(np.sqrt(weights @ cov @ weights))  # stdev of portfolio returns
        z = 1.645  # 95% VaR
        var_95 = float(z * port_var) * total
        # concentration metric
        max_weight = float(np.max(weights))
        herfindahl = float(np.sum(weights ** 2))
        return {
            "success": True,
            "metrics": {
                "portfolio_vol": float(port_var),
                "VaR_95": var_95,
                "max_weight": max_weight,
                "herfindahl": herfindahl,
                "total": total,
            },
            "order": order,
        }
    except Exception as e:
        logger.error(f"risk_portfolio_metrics failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def risk_stop_loss_levels(
    netuids: List[int],
    timeframe: str = "24h",
    res_hint: str = "5m",
    k_vol: float = 2.0
) -> Dict[str, Any]:
    """
    Propose stop-loss levels per subnet as k * volatility percent (on normalized series basis). Returns percent.
    """
    try:
        stats_res = _invoke_tool(risk_compute_stats, {"netuids": netuids, "timeframe": timeframe, "res_hint": res_hint})
        if not stats_res.get("success"):
            return {"success": False, "error": stats_res.get("error", "stats failed")}
        stops: Dict[int, float] = {}
        for n, st in stats_res["stats"].items():
            vol = float(st.get("vol", 0.05))
            stops[int(n)] = round(float(k_vol * vol * 100.0), 3)  # percent
        return {"success": True, "stop_loss_pct": stops}
    except Exception as e:
        logger.error(f"risk_stop_loss_levels failed: {e}")
        return {"success": False, "error": str(e)}
