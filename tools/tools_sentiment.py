"""
Sentiment Tools

Parse local social JSON files to derive simple per-subnet sentiment scores.
Intentionally lightweight: no external deps beyond stdlib. Files can live under
data/social/ and contain records with fields like netuid, sentiment/score, or
text with simple labels.
"""

from __future__ import annotations

import json
import os
from glob import glob
from typing import Dict, Any, List, Optional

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
sentiment_logger = get_logger("sentiment_tools", extra={"service":"sentiment"})

# Use the config-based logger instead of setup_logger
logger = sentiment_logger


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _normalize_sentiment(x: float) -> float:
    """Normalize raw sentiment into -1..1 range if it's not already."""
    if x > 1.0:
        # Probable 0..100 scale or similar
        return max(-1.0, min(1.0, x / 100.0))
    if x < -1.0:
        return max(-1.0, min(1.0, x / 100.0))
    return max(-1.0, min(1.0, x))


@_lc_tool
def parse_local_sentiment(
    directory: str = "data/social",
    pattern: str = "*.json"
) -> Dict[str, Any]:
    """
    Parse local JSON files for social/sentiment signals.

    Expected flexible formats per entry:
    - {"netuid": 18, "sentiment": 0.6}
    - {"netuid": "18", "score": 72}
    - {"netuid": 18, "labels": {"positive": 12, "negative": 4}}

    Aggregates per netuid: mean normalized sentiment in [-1,1].
    """
    try:
        path = os.path.abspath(directory)
        files = sorted(glob(os.path.join(path, pattern)))
        if not files:
            return {"success": True, "files": [], "scores": {}}

        scores_sum: Dict[int, float] = {}
        counts: Dict[int, int] = {}

        for f in files:
            try:
                with open(f, "r") as fh:
                    data = json.load(fh)
            except Exception as e:
                logger.warning(f"Failed to load sentiment file {f}: {e}")
                continue

            entries: List[Any] = data if isinstance(data, list) else [data]
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                netuid_raw = entry.get("netuid")
                try:
                    n = int(netuid_raw)
                except Exception:
                    continue
                s = None
                if "sentiment" in entry:
                    s = _safe_float(entry.get("sentiment"))
                elif "score" in entry:
                    s = _safe_float(entry.get("score"))
                elif isinstance(entry.get("labels"), dict):
                    labels = entry["labels"]
                    pos = _safe_float(labels.get("positive", 0.0))
                    neg = _safe_float(labels.get("negative", 0.0))
                    total = pos + neg or 1.0
                    s = (pos - neg) / total  # -1..1
                if s is None:
                    continue
                sn = _normalize_sentiment(s)
                scores_sum[n] = scores_sum.get(n, 0.0) + sn
                counts[n] = counts.get(n, 0) + 1

        scores = {int(k): (scores_sum[k] / counts[k]) for k in scores_sum.keys() if counts.get(k, 0) > 0}
        return {"success": True, "files": files, "scores": scores}
    except Exception as e:
        logger.error(f"parse_local_sentiment failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def get_sentiment_scores(
    netuids: List[int],
    directory: str = "data/social",
    pattern: str = "*.json",
    default_score: float = 0.0
) -> Dict[str, Any]:
    """
    Return sentiment scores for provided netuids in [-1,1]. Missing entries use default_score.
    """
    try:
        res = parse_local_sentiment.invoke({"directory": directory, "pattern": pattern}) if hasattr(parse_local_sentiment, "invoke") else parse_local_sentiment(directory=directory, pattern=pattern)
        scores = res.get("scores", {}) if isinstance(res, dict) else {}
        out = {int(n): float(scores.get(int(n), default_score)) for n in netuids}
        return {"success": True, "scores": out}
    except Exception as e:
        logger.error(f"get_sentiment_scores failed: {e}")
        return {"success": False, "error": str(e)}
