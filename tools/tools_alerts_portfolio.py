"""
Portfolio Risk Alert Tools

Computes portfolio-level alerts (exposure caps, VaR thresholds, concentration) and returns alert recommendations.
"""

from __future__ import annotations

from typing import Dict, Any, Optional

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from tools.tools_stake_enhanced import get_portfolio_status
from tools.tools_risk import risk_portfolio_metrics
from logs.logger import setup_logger
from config.logging_config import get_logger
portfolio_alerts_logger = get_logger("portfolio_alerts_tools", extra={"service":"alerts"})

logger = setup_logger("portfolio_alerts", "logs/portfolio_alerts.log")


@_lc_tool
def evaluate_portfolio_risk_alerts(
    wallet_name: Optional[str] = None,
    exposure_cap_pct: float = 60.0,
    var_cap_tao: float = 0.5,
    max_weight_cap: float = 0.5,
) -> Dict[str, Any]:
    """
    Evaluate portfolio risk and return alert recommendations:
    - Exposure cap (% of total in any single subnet)
    - VaR cap (TAO) approximate
    - Max weight cap (fraction)
    """
    try:
        port = get_portfolio_status.invoke({"wallet_name": wallet_name, "include_risk_metrics": False, "include_performance": False})
        if not port.get("success", True):
            return {"success": False, "error": port.get("error", "failed to get portfolio")}
        positions = port.get("positions", [])
        alloc_map: Dict[str, float] = {}
        for p in positions:
            n = str(p.get("netuid"))
            tao = float(p.get("tao_value", 0.0))
            if tao > 0:
                alloc_map[n] = alloc_map.get(n, 0.0) + tao
        risk = risk_portfolio_metrics.invoke({"allocation_map": alloc_map}) if hasattr(risk_portfolio_metrics, 'invoke') else risk_portfolio_metrics(allocation_map=alloc_map)  # type: ignore
        metrics = risk.get("metrics", {}) if isinstance(risk, dict) else {}
        alerts: Dict[str, Any] = {"issues": [], "warnings": []}
        # Exposure cap (allocation_pct is by total balance, but we compute using TAO in alloc_map)
        total = float(metrics.get("total", sum(alloc_map.values()))) or 1.0
        for n, amt in alloc_map.items():
            pct = (amt / total) * 100.0
            if pct > float(exposure_cap_pct):
                alerts["issues"].append({"type": "concentration", "netuid": int(n), "pct": pct, "message": f"Subnet {n} concentration {pct:.1f}% exceeds cap {exposure_cap_pct}%"})
        # VaR
        var95 = float(metrics.get("VaR_95", 0.0))
        if var95 > float(var_cap_tao):
            alerts["warnings"].append({"type": "var", "value": var95, "message": f"Portfolio VaR(95%) {var95:.3f} TAO exceeds cap {var_cap_tao} TAO"})
        # Max weight
        if float(metrics.get("max_weight", 0.0)) > float(max_weight_cap):
            alerts["warnings"].append({"type": "max_weight", "value": metrics.get("max_weight"), "message": f"Max weight {metrics.get('max_weight'):.2f} exceeds cap {max_weight_cap}"})
        return {"success": True, "alerts": alerts, "metrics": metrics, "allocation": alloc_map}
    except Exception as e:
        logger.error(f"evaluate_portfolio_risk_alerts failed: {e}")
        return {"success": False, "error": str(e)}
