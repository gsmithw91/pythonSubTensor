"""
ML Strategy Tools (lightweight stubs)

Provides model-style subnet scoring and ensemble blending without external deps.
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional
import numpy as np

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
strategy_ml_logger = get_logger("strategy_ml_tools", extra={"service":"strategy_ml"})
from tools.tools_returns_quick import quick_returns_summary as _quick_returns
try:
    from tools.tools_sentiment import get_sentiment_scores as _get_sentiment
except Exception:
    _get_sentiment = None  # type: ignore

logger = setup_logger("strategy_ml", "logs/strategy_ml.log")


def _load_series(netuids: List[int], timeframe: str = "24h", res_hint: str = "5m", series_points: int = 200) -> Dict[int, np.ndarray]:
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


@_lc_tool
def ml_predict_subnet_scores(
    netuids: List[int],
    timeframe: str = "24h",
    res_hint: str = "5m",
    model: str = "ensemble",
    use_sentiment: bool = True,
    sentiment_weight: float = 0.2
) -> Dict[str, Any]:
    """
    Score subnets using an ensemble of simple signals (trend slope, momentum), placeholder for ML models.
    Higher score indicates stronger predicted performance.
    """
    try:
        series_map = _load_series(netuids, timeframe, res_hint, series_points=200)
        scores: Dict[int, float] = {}
        for n, s in series_map.items():
            # compute slope of last K points and momentum
            K = min(30, len(s))
            y = s[-K:]
            x = np.arange(len(y))
            # linear regression slope
            denom = (x - x.mean())
            denom = np.sum(denom ** 2) or 1.0
            slope = float(np.sum((x - x.mean()) * (y - y.mean())) / denom)
            momentum = float((y[-1] - y[0]) / (abs(y[0]) or 1.0))
            scores[n] = 0.7 * slope + 0.3 * momentum
        # normalize to 0..1
        if scores:
            vals = np.array(list(scores.values()), dtype=float)
            vmin, vmax = float(np.min(vals)), float(np.max(vals))
            rng = vmax - vmin
            for k, v in scores.items():
                scores[k] = float((v - vmin) / rng) if rng > 1e-9 else 0.5

        # Optional: blend sentiment scores (normalized to 0..1 from -1..1)
        sentiment_blend = max(0.0, min(1.0, float(sentiment_weight))) if use_sentiment else 0.0
        if sentiment_blend > 1e-6 and _get_sentiment is not None and netuids:
            try:
                sent = _get_sentiment.invoke({"netuids": netuids}) if hasattr(_get_sentiment, 'invoke') else _get_sentiment(netuids=netuids)
                s_map = sent.get("scores", {}) if isinstance(sent, dict) else {}
                # convert -1..1 to 0..1
                s_norm = {int(k): (float(v) + 1.0) / 2.0 for k, v in s_map.items()}
                # Blend
                for n in netuids:
                    base = scores.get(n, 0.5)
                    sb = s_norm.get(int(n))
                    if sb is None:
                        continue
                    scores[int(n)] = (1.0 - sentiment_blend) * base + sentiment_blend * float(sb)
            except Exception as e:
                logger.debug(f"Sentiment blend skipped: {e}")

        return {"success": True, "scores": scores}
    except Exception as e:
        logger.error(f"ml_predict_subnet_scores failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def ml_optimize_allocation(
    total_amount: float,
    netuids: List[int],
    timeframe: str = "24h",
    res_hint: str = "5m",
    top_n: int = 5
) -> Dict[str, Any]:
    """
    Optimizer stub: pick top-N scores from ml_predict_subnet_scores and allocate equally.
    """
    try:
        pred = ml_predict_subnet_scores(netuids, timeframe, res_hint)
        if not pred.get("success"):
            return {"success": False, "error": pred.get("error", "prediction failed")}
        items = sorted(pred["scores"].items(), key=lambda kv: kv[1], reverse=True)[: int(top_n or 5)]
        if not items:
            return {"success": False, "error": "no candidates"}
        amount_each = float(total_amount) / len(items)
        alloc = {int(k): round(amount_each, 6) for k, _ in items}
        return {"success": True, "allocation": alloc, "scores": pred["scores"]}
    except Exception as e:
        logger.error(f"ml_optimize_allocation failed: {e}")
        return {"success": False, "error": str(e)}
