#!/usr/bin/env python3
from __future__ import annotations

"""
HistoryService

Coordinates fetching and persistence of wallet and stake history using tools
that talk to TaoStats and our SQLite persistence layer in tools_history_db.

This service is a thin orchestrator (keeps domain logic here, I/O in tools/*):
- backfill_account_history(address, days_back, network)
- backfill_stake_history(coldkey, hotkey, netuid, days_back)
- simple status/health/metrics
"""

import time
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger

logger = get_logger("services.history", extra={"service": "history"})


class HistoryService:
    name: str = "history_service"
    version: str = "0.1.0"

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path  # optional override
        self._last_account_backfill: Optional[str] = None
        self._last_stake_backfill: Optional[str] = None
        self._counters: Dict[str, int] = {"wallet_rows": 0, "stake_rows": 0}
        self._running: bool = False

        # Ensure schema exists
        try:
            from tools.tools_history_db import history_create_schema
            from tools.tool_invoke import call_tool
            call_tool(history_create_schema, {"db_path": self.db_path})
        except Exception:
            # Best-effort; actual writes will create tables if missing
            pass

    # -------- Public API --------
    def _to_epoch(self, maybe_ts: Any) -> Optional[int]:
        try:
            # Already epoch-like
            if isinstance(maybe_ts, (int, float)):
                v = int(maybe_ts)
                return v if v > 0 else None
            s = str(maybe_ts or "").strip()
            if not s:
                return None
            if s.isdigit():
                return int(s)
            # ISO 8601 e.g., 2025-04-17T19:59:00Z
            from datetime import datetime
            if s.endswith("Z"):
                s = s.replace("Z", "+00:00")
            return int(datetime.fromisoformat(s).timestamp())
        except Exception:
            return None

    def backfill_account_history(self, address: str, days_back: int = 90, network: str = "finney") -> Dict[str, Any]:
        """Fetch account balance history for an address and persist to DB.

        Batches over TaoStats pages by time; upserts to wallet_history.
        """
        try:
            if not address:
                return {"success": False, "error": "address required"}
            start_ts = int(time.time()) - int(days_back) * 24 * 3600

            # Fetch from TaoStats
            from tools.tools_account_history import fetch_account_history
            page = 1
            total = 0
            rows_for_db: List[Dict[str, Any]] = []
            while True:
                res = fetch_account_history(address=address, network=network, timestamp_start=start_ts, page=page, limit=200)
                if not res.get("success"):
                    return {"success": False, "error": res.get("error", "fetch failed"), "page": page}
                data = (res.get("history") or []) if isinstance(res, dict) else []
                if not isinstance(data, list) or not data:
                    break
                # Normalize for DB (res["history"] is newest->oldest)
                for r in data:
                    try:
                        ts = self._to_epoch(r.get("timestamp") or r.get("ts")) or 0
                        rows_for_db.append(
                            {
                                "address": address,
                                "network": network,
                                "ts": ts,
                                "block": r.get("block_number"),
                                "balance_free": float(r.get("balance_free", 0) or 0.0),
                                "balance_staked": float(r.get("balance_staked", 0) or 0.0),
                                "balance_total": float(r.get("balance_total", 0) or 0.0),
                                "source": "taostats",
                            }
                        )
                    except Exception:
                        continue
                total += len(data)
                # Pagination: stop if last page (no explicit next; break when fewer than limit)
                if len(data) < 200:
                    break
                page += 1

            # Persist
            if rows_for_db:
                from tools.tools_history_db import wallet_history_upsert_rows
                from tools.tool_invoke import call_tool
                out = call_tool(wallet_history_upsert_rows, {"rows": rows_for_db, "db_path": self.db_path})
                if not out.get("success", False):
                    return {"success": False, "error": out.get("error", "upsert failed")}
                self._counters["wallet_rows"] += int(out.get("count", 0))

            self._last_account_backfill = address
            return {"success": True, "inserted": len(rows_for_db)}
        except Exception as e:  # noqa: BLE001
            logger.error(f"account backfill failed: {e}")
            return {"success": False, "error": str(e)}

    def backfill_stake_history(
        self, coldkey: str, hotkey: str, netuid: int, days_back: int = 90
    ) -> Dict[str, Any]:
        """Fetch stake balance history for coldkey/hotkey/netuid and persist to DB."""
        try:
            if not (coldkey and hotkey and netuid is not None):
                return {"success": False, "error": "coldkey, hotkey, netuid required"}
            start_ts = int(time.time()) - int(days_back) * 24 * 3600

            from tools.tools_account_history import fetch_stake_balance_history
            page = 1
            rows_for_db: List[Dict[str, Any]] = []
            while True:
                res = fetch_stake_balance_history(
                    coldkey=coldkey,
                    hotkey=hotkey,
                    netuid=int(netuid),
                    timestamp_start=start_ts,
                    page=page,
                    limit=200,
                )
                if not res.get("success"):
                    return {"success": False, "error": res.get("error", "fetch failed"), "page": page}
                data = (res.get("history") or []) if isinstance(res, dict) else []
                if not isinstance(data, list) or not data:
                    break
                for r in data:
                    try:
                        ts = self._to_epoch(r.get("timestamp") or r.get("ts")) or 0
                        rows_for_db.append(
                            {
                                "coldkey": coldkey,
                                "hotkey": hotkey,
                                "netuid": int(netuid),
                                "ts": ts,
                                "block": r.get("block_number"),
                                "balance": float(r.get("balance", 0) or 0.0),
                                "balance_as_tao": float(r.get("balance_as_tao", 0) or 0.0),
                                "source": "taostats",
                            }
                        )
                    except Exception:
                        continue
                if len(data) < 200:
                    break
                page += 1

            if rows_for_db:
                from tools.tools_history_db import stake_history_upsert_rows
                from tools.tool_invoke import call_tool
                out = call_tool(stake_history_upsert_rows, {"rows": rows_for_db, "db_path": self.db_path})
                if not out.get("success", False):
                    return {"success": False, "error": out.get("error", "upsert failed")}
                self._counters["stake_rows"] += int(out.get("count", 0))

            self._last_stake_backfill = f"{coldkey[:6]}.../{hotkey[:6]}.../{netuid}"
            return {"success": True, "inserted": len(rows_for_db)}
        except Exception as e:  # noqa: BLE001
            logger.error(f"stake backfill failed: {e}")
            return {"success": False, "error": str(e)}

    # -------- Diagnostics --------
    def status(self) -> Dict[str, Any]:
        return {
            "db_path": self.db_path or ("env:GENERIC_DB_PATH"),
            "last_account_backfill": self._last_account_backfill,
            "last_stake_backfill": self._last_stake_backfill,
            "counters": self._counters.copy(),
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            return {"status": "ok", "details": self.status()}
        except Exception as e:  # noqa: BLE001
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        return {
            "wallet_rows_written": int(self._counters.get("wallet_rows", 0)),
            "stake_rows_written": int(self._counters.get("stake_rows", 0)),
        }

    # -------- BaseService lifecycle --------
    async def start(self) -> bool:
        """Mark service as running (idempotent)."""
        if not self._running:
            self._running = True
            return True
        return False

    async def stop(self) -> bool:
        """Mark service as stopped (idempotent)."""
        if self._running:
            self._running = False
            return True
        return False

    def is_running(self) -> bool:
        return bool(self._running)
