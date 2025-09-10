"""
Simple Backtest Tool

Runs an equal-weight backtest over recent subnet OHLC series and computes basic metrics.
Saves a PNG chart and records a DB entry for later browsing.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path
import json

import numpy as np
import pandas as pd

try:
    import matplotlib
    matplotlib.use('Agg')  # headless
    import matplotlib.pyplot as plt
except Exception:  # pragma: no cover
    plt = None  # type: ignore

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger
backtest_logger = get_logger("backtest_tools", extra={"service":"backtest"})
from tools.tools_backtests_db import insert_backtest

from logs.logger import setup_logger
logger = setup_logger("backtest_simple", "logs/backtest_simple.log")


def _invoke_tool(func, params: Dict[str, Any]):
    inv = getattr(func, 'invoke', None)
    if callable(inv):
        return inv(params)
    return func(**params)


def _load_series(netuids: List[int], hours_from_end: int, res: str) -> Dict[int, pd.Series]:
    from tools.tools_subnet import fetch_subnet_ohlc_last_hours as _ohlc
    series: Dict[int, pd.Series] = {}
    for n in netuids:
        try:
            resd = _invoke_tool(_ohlc, {"netuid": int(n), "hours_from_end": int(hours_from_end), "res": res})
            if isinstance(resd, dict) and resd.get("success") and resd.get("candles"):
                rows = resd.get("candles")
                # Expect rows with time and close fields
                times = [pd.to_datetime(r.get("time_iso") or datetime.utcfromtimestamp(r.get("time", 0)), utc=True) for r in rows]
                close = [float(r.get("close")) for r in rows]
                s = pd.Series(close, index=pd.DatetimeIndex(times), name=str(n)).sort_index()
                series[n] = s
        except Exception as e:
            logger.error(f"load series failed for {n}: {e}")
    return series


def _compute_metrics(eq_curve: pd.Series) -> Dict[str, Any]:
    if eq_curve is None or len(eq_curve) < 2:
        return {"total_return": 0.0, "volatility": 0.0, "sharpe_ratio": 0.0, "points": len(eq_curve) if eq_curve is not None else 0}
    rets = eq_curve.pct_change().dropna()
    mu = float(rets.mean())
    sigma = float(rets.std())
    # hourly bars approx
    sharpe = float(mu / sigma * np.sqrt(24.0)) if sigma > 1e-12 else 0.0
    total_ret = float(eq_curve.iloc[-1] / eq_curve.iloc[0] - 1.0)
    return {"total_return": total_ret, "volatility": sigma, "sharpe_ratio": sharpe, "points": int(eq_curve.shape[0])}


def _save_chart(df_prices: pd.DataFrame, eq_curve: pd.Series, out_path: Path) -> Optional[str]:
    try:
        if plt is None:
            return None
        fig, ax = plt.subplots(figsize=(10, 6))
        # Normalize prices for visual comparison
        norm = df_prices / df_prices.iloc[0]
        ax.plot(norm.index, norm.values, alpha=0.4)
        ax.plot(eq_curve.index, eq_curve / eq_curve.iloc[0], color='black', linewidth=2.0, label='Equal-Weight Portfolio')
        ax.set_title('Subnet Backtest (Equal-Weight)')
        ax.set_xlabel('Time')
        ax.set_ylabel('Normalized Value')
        ax.legend()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
        return str(out_path)
    except Exception as e:
        logger.error(f"save chart failed: {e}")
        return None


@_lc_tool
def run_backtest_equal_weight(
    netuids: List[int],
    hours_from_end: int = 24,
    res: str = "1h",
    strategy_name: str = "equal_weight",
) -> Dict[str, Any]:
    """
    Run a simple equal-weight backtest over the last N hours for given netuids.
    Computes total return, volatility, and Sharpe; saves a PNG chart and DB record.
    """
    try:
        netuids = [int(n) for n in (netuids or []) if int(n) >= 0]
        if not netuids:
            return {"success": False, "error": "no netuids provided"}
        series_map = _load_series(netuids, hours_from_end, res)
        if not series_map:
            return {"success": False, "error": "no series loaded"}
        # Align on time index
        df = pd.DataFrame(series_map)
        df = df.dropna(how='any')
        if df.shape[0] < 2:
            return {"success": False, "error": "insufficient overlap"}
        # Equal-weight portfolio curve (sum of normalized prices)
        weights = np.ones(df.shape[1]) / df.shape[1]
        eq_curve = (df.values @ weights)
        eq_curve = pd.Series(eq_curve, index=df.index)
        metrics = _compute_metrics(eq_curve)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        chart_name = f"backtest_{strategy_name}_{timestamp}.png"
        chart_path = Path("data/backtests") / chart_name
        saved_chart = _save_chart(df, eq_curve, chart_path)
        params = {"netuids": netuids, "hours_from_end": hours_from_end, "res": res}
        ins = insert_backtest(strategy_name=strategy_name, params=params, metrics=metrics, artifacts=[saved_chart] if saved_chart else [], status="success")
        return {
            "success": True,
            "strategy_name": strategy_name,
            "metrics": metrics,
            "artifacts": [saved_chart] if saved_chart else [],
            "db": ins,
        }
    except Exception as e:
        logger.error(f"run_backtest_equal_weight failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def run_backtest_momentum(
    netuids: List[int],
    hours_from_end: int = 24,
    res: str = "1h",
    lookback: int = 5,
    top_k: int = 3,
    strategy_name: str = "momentum_topk",
) -> Dict[str, Any]:
    """
    Momentum strategy: rank subnets by last lookback-period return, allocate equally to top_k.
    """
    try:
        series_map = _load_series(netuids, hours_from_end, res)
        if not series_map:
            return {"success": False, "error": "no series loaded"}
        df = pd.DataFrame(series_map).dropna(how='any')
        if df.shape[0] <= lookback:
            return {"success": False, "error": "insufficient length"}
        # Compute momentum (return over lookback)
        mom = df.pct_change(lookback).iloc[-1].sort_values(ascending=False)
        winners = list(mom.index[:max(1, min(top_k, len(mom)))])
        w = np.zeros(df.shape[1])
        cols = list(df.columns)
        for idx, col in enumerate(cols):
            if col in winners:
                w[idx] = 1.0
        w = w / np.sum(w)
        curve = pd.Series(df.values @ w, index=df.index)
        metrics = _compute_metrics(curve)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        chart_path = Path("data/backtests") / f"backtest_{strategy_name}_{timestamp}.png"
        saved_chart = _save_chart(df, curve, chart_path)
        params = {"netuids": netuids, "hours_from_end": hours_from_end, "res": res, "lookback": lookback, "top_k": top_k, "winners": winners}
        ins = insert_backtest(strategy_name=strategy_name, params=params, metrics=metrics, artifacts=[saved_chart] if saved_chart else [], status="success")
        return {"success": True, "strategy_name": strategy_name, "metrics": metrics, "winners": winners, "artifacts": [saved_chart] if saved_chart else [], "db": ins}
    except Exception as e:
        logger.error(f"run_backtest_momentum failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def run_backtest_risk_parity(
    netuids: List[int],
    hours_from_end: int = 24,
    res: str = "1h",
    strategy_name: str = "risk_parity_inv_vol",
) -> Dict[str, Any]:
    """
    Risk-parity via inverse volatility weights on recent returns.
    """
    try:
        series_map = _load_series(netuids, hours_from_end, res)
        if not series_map:
            return {"success": False, "error": "no series loaded"}
        df = pd.DataFrame(series_map).dropna(how='any')
        rets = df.pct_change().dropna()
        vol = rets.std().replace(0.0, np.nan).fillna(rets.std().mean())
        inv_vol = 1.0 / vol
        w = (inv_vol / inv_vol.sum()).reindex(df.columns).values
        curve = pd.Series(df.values @ w, index=df.index)
        metrics = _compute_metrics(curve)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        chart_path = Path("data/backtests") / f"backtest_{strategy_name}_{timestamp}.png"
        saved_chart = _save_chart(df, curve, chart_path)
        params = {"netuids": netuids, "hours_from_end": hours_from_end, "res": res, "weights": {str(c): float(w[i]) for i, c in enumerate(df.columns)}}
        ins = insert_backtest(strategy_name=strategy_name, params=params, metrics=metrics, artifacts=[saved_chart] if saved_chart else [], status="success")
        return {"success": True, "strategy_name": strategy_name, "metrics": metrics, "artifacts": [saved_chart] if saved_chart else [], "db": ins}
    except Exception as e:
        logger.error(f"run_backtest_risk_parity failed: {e}")
        return {"success": False, "error": str(e)}
