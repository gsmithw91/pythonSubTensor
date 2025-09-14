from __future__ import annotations

import threading
import time
from typing import Any, Dict, List

from config.logging_config import get_logger
anomaly_logger = get_logger("anomaly_detector_service", extra={"service":"anomaly"})
from tools.tools_anomalies_db import insert_anomaly

from config.logging_config import get_logger as _get_logger
logger = _get_logger("anomaly_detector", extra={"service":"analysis"})


class AnomalyDetectorService:
    """Simple anomaly detector using z-score on 1h returns across subnets.

    Periodically computes z-scores and records anomalies for |z| >= threshold.
    Emits via alerts_router if provided.
    """

    # Standardized metadata
    name: str = "anomaly_detector"
    version: str = "0.1.0"

    def __init__(self, *, interval_seconds: int = 900, threshold: float = 2.5, alerts_router=None):
        self.interval_seconds = int(interval_seconds)
        self.threshold = float(threshold)
        self.alerts_router = alerts_router
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_count: int = 0

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="AnomalyDetector", daemon=True)
        self._thread.start()
        logger.info("AnomalyDetectorService started")
        return True

    def stop(self) -> None:
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def status(self) -> Dict[str, Any]:
        return {"running": self._running, "interval_seconds": self.interval_seconds, "threshold": self.threshold}

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {"last_anomalies": int(getattr(self, "_last_count", 0))}
        except Exception:
            return {}

    # ---- Config accessors for hot-apply ----
    def get_config(self) -> Dict[str, Any]:
        try:
            return {
                "interval_seconds": int(self.interval_seconds),
                "threshold": float(self.threshold),
            }
        except Exception:
            return {"interval_seconds": int(self.interval_seconds or 900), "threshold": float(self.threshold or 2.5)}

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if cfg is None:
                cfg = {}
            if "interval_seconds" in cfg:
                try:
                    self.interval_seconds = max(60, int(cfg["interval_seconds"]))
                except Exception:
                    pass
            if "threshold" in cfg:
                try:
                    self.threshold = float(cfg["threshold"])
                except Exception:
                    pass
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _loop(self) -> None:
        time.sleep(5)
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.error(f"Anomaly cycle failed: {e}")
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _cycle(self) -> Dict[str, Any]:
        from tools.tools_returns_quick import quick_returns_summary
        res = quick_returns_summary.invoke({"timeframe": "1h", "mode": "all", "top_n": 9999})
        rows = res.get("summary", {}).get("rows", []) if isinstance(res, dict) else []
        if not rows:
            return {"success": True, "count": 0}
        # collect returns
        vals: List[float] = []
        pairs: List[tuple[int, float]] = []
        for r in rows:
            try:
                n = int(r.get("netuid"))
                v = float(r.get("return_pct"))
                vals.append(v)
                pairs.append((n, v))
            except Exception:
                continue
        if not vals:
            self._last_count = 0
            return {"success": True, "count": 0}
        import numpy as np
        mu = float(np.mean(vals))
        sigma = float(np.std(vals)) or 1e-6
        anomalies = []
        for (n, v) in pairs:
            z = (v - mu) / sigma
            if abs(z) >= self.threshold:
                details = {"return_pct": v, "z": z, "mean": mu, "std": sigma}
                insert_anomaly(netuid=n, type="return_z", score=float(z), window="1h", details=details)
                anomalies.append((n, z, v))
                if self.alerts_router is not None:
                    try:
                        sev = "warning" if abs(z) < 3.5 else "critical"
                        msg = f"Anomaly: netuid {n} z={z:.2f} on 1h returns ({v:.2f}%)"
                        self.alerts_router.emit_alert(source="anomaly_detector", severity=sev, message=msg, payload=details, channels=["discord"])
                    except Exception:
                        pass
        self._last_count = len(anomalies)
        return {"success": True, "count": len(anomalies)}
