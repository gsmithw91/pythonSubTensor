#!/usr/bin/env python3
"""
Alert Tier Manager

Maintains dynamic watchlists for subnets across tiers (15m, 5m, 1m) and persists
state to data/servicesnapshots/alert_tiers_state.json. Provides simple promotion/
demotion based on threshold rules and cool-downs.

Env (optional):
- ALERT_TIERS_ENABLED=1
- ALERT_ENTRY_15M_RET_PCT=1.0
- ALERT_ENTRY_5M_RET_PCT=1.5
- ALERT_ENTRY_1M_RET_PCT=2.5
- ALERT_MAX_15M_WATCH=60
- ALERT_MAX_5M_WATCH=20
- ALERT_MAX_1M_WATCH=5
- ALERT_DEMOTE_IDLE_WINDOWS=4
- ALERT_MIN_ALERT_INTERVAL_SECONDS=300
- ALERT_TOP_ALERTS_PER_CYCLE=3
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, List, Optional


@dataclass
class TierConfig:
    # Default promotions: 15m at 1%, 5m at 3%, 1m at 10%
    entry_15m_ret_pct: float = 1.0
    entry_5m_ret_pct: float = 3.0
    entry_1m_ret_pct: float = 10.0
    max_15m: int = 60
    max_5m: int = 20
    max_1m: int = 5
    demote_idle_windows: int = 4
    min_alert_interval_s: int = 300
    top_alerts_per_cycle: int = 3


def _env_float(name: str, default: float) -> float:
    try:
        raw = os.getenv(name)
        if raw is None:
            return default
        tok = str(raw).strip().split()[0]
        return float(tok)
    except Exception:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        raw = os.getenv(name)
        if raw is None:
            return default
        tok = str(raw).strip().split()[0]
        return int(tok)
    except Exception:
        return default


class AlertTierManager:
    def __init__(self, state_path: str = "data/servicesnapshots/alert_tiers_state.json") -> None:
        self.state_path = state_path
        Path(self.state_path).parent.mkdir(parents=True, exist_ok=True)
        self.state: Dict[str, Any] = {
            "tiers": {"15m": [], "5m": [], "1m": []},
            "last_alert": {},  # netuid -> ts
            "cooldowns": {},   # netuid -> ts
        }
        self.cfg = TierConfig(
            entry_15m_ret_pct=_env_float("ALERT_ENTRY_15M_RET_PCT", 1.0),
            entry_5m_ret_pct=_env_float("ALERT_ENTRY_5M_RET_PCT", 3.0),
            entry_1m_ret_pct=_env_float("ALERT_ENTRY_1M_RET_PCT", 10.0),
            max_15m=_env_int("ALERT_MAX_15M_WATCH", 60),
            max_5m=_env_int("ALERT_MAX_5M_WATCH", 20),
            max_1m=_env_int("ALERT_MAX_1M_WATCH", 5),
            demote_idle_windows=_env_int("ALERT_DEMOTE_IDLE_WINDOWS", 4),
            min_alert_interval_s=_env_int("ALERT_MIN_ALERT_INTERVAL_SECONDS", 300),
            top_alerts_per_cycle=_env_int("ALERT_TOP_ALERTS_PER_CYCLE", 3),
        )
        self._load()

    # ---------- Persistence ----------
    def _load(self) -> None:
        try:
            p = Path(self.state_path)
            if p.exists() and p.stat().st_size > 0:
                with open(p, 'r') as f:
                    self.state = json.load(f)
        except Exception:
            pass

    def _save(self) -> None:
        try:
            with open(self.state_path, 'w') as f:
                json.dump(self.state, f, indent=2)
        except Exception:
            pass

    # ---------- Public API ----------
    def update_with_changes(self, changes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Update tiers based on current changes list [{'netuid', 'change_pct', 'price'}]."""
        enabled = os.getenv("ALERT_TIERS_ENABLED", "1") in ("1","true","True")
        promoted: List[int] = []
        demoted: List[int] = []
        if not enabled:
            return {"enabled": False, "promoted": promoted, "demoted": demoted, "tiers": self.state.get("tiers", {})}
        now = int(time.time())
        tiers = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
        # Promote based on absolute change
        for c in changes or []:
            n = int(c.get("netuid")) if c.get("netuid") is not None else None
            if n is None:
                continue
            pct = c.get("change_pct")
            if pct is None:
                continue
            ap = abs(float(pct))
            if ap >= self.cfg.entry_1m_ret_pct and n not in tiers.get("1m", []):
                tiers.setdefault("1m", []).append(n); promoted.append(n)
            elif ap >= self.cfg.entry_5m_ret_pct and n not in tiers.get("5m", []):
                tiers.setdefault("5m", []).append(n); promoted.append(n)
            elif ap >= self.cfg.entry_15m_ret_pct and n not in tiers.get("15m", []):
                tiers.setdefault("15m", []).append(n); promoted.append(n)
        # Bound sizes (simple truncation oldest)
        for k, cap in (("15m", self.cfg.max_15m), ("5m", self.cfg.max_5m), ("1m", self.cfg.max_1m)):
            lst = list(dict.fromkeys(tiers.get(k, [])))
            if len(lst) > cap:
                tiers[k] = lst[-cap:]
            else:
                tiers[k] = lst
        self.state["tiers"] = tiers
        self._save()
        return {"enabled": True, "promoted": promoted, "demoted": demoted, "tiers": tiers}

    def run_demotions(self, window_seconds: int = 900, now_ts: Optional[int] = None) -> Dict[str, Any]:
        """Demote netuids that have been idle for demote_idle_windows * window_seconds.

        Demotion rules:
          - 1m -> 5m if idle exceeded
          - 5m -> 15m if idle exceeded
          - 15m -> removed if idle exceeded
        """
        try:
            now = int(now_ts or time.time())
            tiers = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
            last = self.state.get("last_alert", {})
            threshold = int(self.cfg.demote_idle_windows) * int(max(60, window_seconds))
            def _idle(n: int) -> bool:
                ts = last.get(str(int(n)))
                return not isinstance(ts, int) or (now - ts) >= threshold
            demoted = {"1m": [], "5m": [], "15m": []}
            # 1m -> 5m
            keep_1m = []
            for n in list(dict.fromkeys(tiers.get("1m", []))):
                if _idle(n):
                    tiers.setdefault("5m", []).append(n)
                    demoted["1m"].append(n)
                else:
                    keep_1m.append(n)
            tiers["1m"] = keep_1m
            # 5m -> 15m
            keep_5m = []
            for n in list(dict.fromkeys(tiers.get("5m", []))):
                if _idle(n):
                    tiers.setdefault("15m", []).append(n)
                    demoted["5m"].append(n)
                else:
                    keep_5m.append(n)
            tiers["5m"] = keep_5m
            # 15m -> removed
            keep_15m = []
            for n in list(dict.fromkeys(tiers.get("15m", []))):
                if _idle(n):
                    demoted["15m"].append(n)
                else:
                    keep_15m.append(n)
            tiers["15m"] = keep_15m
            # Deduplicate and cap
            for k, cap in (("15m", self.cfg.max_15m), ("5m", self.cfg.max_5m), ("1m", self.cfg.max_1m)):
                lst = list(dict.fromkeys(tiers.get(k, [])))
                tiers[k] = lst[-cap:] if len(lst) > cap else lst
            self.state["tiers"] = tiers
            self._save()
            return {"success": True, "demoted": demoted, "tiers": tiers}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def promote(self, netuid: int, tier: str) -> Dict[str, Any]:
        try:
            t = tier.strip()
            if t not in ("15m","5m","1m"):
                return {"success": False, "error": "invalid tier"}
            tiers = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
            # remove from other tiers
            for k in ("15m","5m","1m"):
                tiers[k] = [x for x in list(dict.fromkeys(tiers.get(k, []))) if int(x) != int(netuid)]
            tiers[t].append(int(netuid))
            self.state["tiers"] = tiers
            self._save()
            return {"success": True, "tiers": tiers}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def demote(self, netuid: int) -> Dict[str, Any]:
        try:
            tiers = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
            n = int(netuid)
            if n in tiers.get("1m", []):
                tiers["1m"] = [x for x in tiers["1m"] if int(x) != n]
                tiers.setdefault("5m", []).append(n)
            elif n in tiers.get("5m", []):
                tiers["5m"] = [x for x in tiers["5m"] if int(x) != n]
                tiers.setdefault("15m", []).append(n)
            elif n in tiers.get("15m", []):
                tiers["15m"] = [x for x in tiers["15m"] if int(x) != n]
            else:
                return {"success": False, "error": "not found"}
            self.state["tiers"] = tiers
            self._save()
            return {"success": True, "tiers": tiers}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def remove(self, netuid: int) -> Dict[str, Any]:
        try:
            tiers = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
            for k in ("15m","5m","1m"):
                tiers[k] = [x for x in list(dict.fromkeys(tiers.get(k, []))) if int(x) != int(netuid)]
            self.state["tiers"] = tiers
            self._save()
            return {"success": True, "tiers": tiers}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_config(self) -> Dict[str, Any]:
        return asdict(self.cfg)

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            # Update select keys if provided
            for k in ("entry_15m_ret_pct","entry_5m_ret_pct","entry_1m_ret_pct","max_15m","max_5m","max_1m","demote_idle_windows","min_alert_interval_s","top_alerts_per_cycle"):
                if k in cfg:
                    setattr(self.cfg, k, cfg[k] if not isinstance(getattr(self.cfg, k), int) else int(cfg[k]))
            # Persist under state['cfg'] for visibility
            self.state.setdefault("cfg", {}).update(asdict(self.cfg))
            self._save()
            return {"success": True, "config": asdict(self.cfg)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def record_alert(self, netuid: int) -> None:
        try:
            self.state.setdefault("last_alert", {})[str(int(netuid))] = int(time.time())
            self._save()
        except Exception:
            pass

    def snooze(self, netuid: int, seconds: int = 900) -> None:
        try:
            self.state.setdefault("cooldowns", {})[str(int(netuid))] = int(time.time()) + int(seconds)
            self._save()
        except Exception:
            pass

    def can_alert(self, netuid: int) -> bool:
        try:
            now = int(time.time())
            cd = self.state.get("cooldowns", {}).get(str(int(netuid)))
            if isinstance(cd, int) and now < cd:
                return False
            last = self.state.get("last_alert", {}).get(str(int(netuid)))
            if isinstance(last, int) and (now - last) < self.cfg.min_alert_interval_s:
                return False
            return True
        except Exception:
            return True

    def tiers_snapshot(self) -> Dict[str, List[int]]:
        t = self.state.get("tiers", {"15m": [], "5m": [], "1m": []})
        return {"15m": list(dict.fromkeys(t.get("15m", []))), "5m": list(dict.fromkeys(t.get("5m", []))), "1m": list(dict.fromkeys(t.get("1m", [])))}
