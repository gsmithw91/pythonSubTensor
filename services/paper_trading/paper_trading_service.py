from __future__ import annotations

"""
Paper Trading Service

Simulates trading with USD, TAO, and subnet alpha using existing market data.

Tables in GENERIC_DB_PATH (data/system.db):
  - paper_wallets(id PK, user_id, name, usd_balance, tao_balance, initial_usd, initial_tao, created_at, updated_at)
  - paper_positions(id PK, wallet_id, asset_type['TAO'|'SUBNET'], asset_id, qty, avg_cost_tao, opened_at, closed_at)
  - paper_trades(id PK, wallet_id, asset_type, asset_id, side['BUY'|'SELL'], qty, price_tao, fee_tao, ts)
  - paper_valuations(id PK, wallet_id, ts, total_value_usd, pnl_usd)

Price sources:
  - Subnet alpha: market_data.db ohlc tables (latest close from ohlc_1m if available; fallback to price_snapshots)
  - TAO/USD: tools.tools_tao.fetch_tao_price()
"""

import os
import time
import sqlite3
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from config.logging_config import get_logger
from services.core.generic_db_service import get_generic_db_service

logger = get_logger("paper_trading_service", extra={"service": "paper_trading"})


def _now_iso() -> str:
    try:
        from datetime import datetime
        return datetime.utcnow().isoformat(timespec="seconds") + "Z"
    except Exception:
        return str(int(time.time()))


def _market_db_path() -> str:
    return os.getenv("OHLC_DB_PATH", "data/market_data.db")


def _get_latest_alpha_price_tao(netuid: int) -> Optional[float]:
    """Return latest alpha price in TAO for a subnet from market_data.db.

    Prefer latest candle close from ohlc_1m; fallback to price_snapshots.
    """
    db = _market_db_path()
    if not os.path.exists(db):
        return None
    try:
        with sqlite3.connect(db) as conn:
            cur = conn.cursor()
            # Try ohlc_1m latest close
            try:
                cur.execute(
                    "SELECT close FROM ohlc_1m WHERE netuid=? ORDER BY timestamp_unix DESC LIMIT 1",
                    (int(netuid),),
                )
                row = cur.fetchone()
                if row and row[0] is not None:
                    return float(row[0])
            except Exception:
                pass
            # Fallback to price_snapshots
            try:
                cur.execute(
                    "SELECT price_tao_per_alpha FROM price_snapshots WHERE netuid=? ORDER BY ts DESC LIMIT 1",
                    (int(netuid),),
                )
                row = cur.fetchone()
                if row and row[0] is not None:
                    return float(row[0])
            except Exception:
                pass
    except Exception as e:
        logger.warning(f"latest alpha price failed for {netuid}: {e}")
    return None


def _get_latest_tao_usd() -> Optional[float]:
    """Fetch current TAO/USD price via tools.tools_tao with graceful fallback."""
    try:
        from tools.tools_tao import fetch_tao_price
        res = fetch_tao_price.invoke({"asset": "tao"}) if hasattr(fetch_tao_price, "invoke") else fetch_tao_price(asset="tao")
        # Expected keys: 'price' or nested formats; handle robustly
        if isinstance(res, dict):
            for k in ("price", "price_usd", "close"):
                v = res.get(k)
                if v is not None:
                    try:
                        return float(v)
                    except Exception:
                        continue
        # Some wrappers return {'data': {'price': ...}}
        if isinstance(res, dict) and isinstance(res.get("data"), dict):
            dv = res["data"].get("price")
            if dv is not None:
                return float(dv)
    except Exception as e:
        logger.warning(f"TAO price fetch failed: {e}")
    return None


@dataclass
class TradeResult:
    success: bool
    error: Optional[str] = None
    trade: Optional[Dict[str, Any]] = None
    wallet: Optional[Dict[str, Any]] = None


class PaperTradingService:
    name: str = "paper_trading_service"

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db = get_generic_db_service()
        self._ensure_schema()

    # -------- Schema --------
    def _ensure_schema(self) -> None:
        gdb = self.db
        # wallets
        gdb.create_table(
            table="paper_wallets",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "user_id": "TEXT",
                "name": "TEXT",
                "usd_balance": "REAL",
                "tao_balance": "REAL",
                "initial_usd": "REAL",
                "initial_tao": "REAL",
                "created_at": "TEXT",
                "updated_at": "TEXT",
            },
            primary_key=None,
            if_not_exists=True,
        )
        # positions
        gdb.create_table(
            table="paper_positions",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "wallet_id": "INTEGER",
                "asset_type": "TEXT",
                "asset_id": "INTEGER",
                "qty": "REAL",
                "avg_cost_tao": "REAL",
                "opened_at": "TEXT",
                "closed_at": "TEXT",
            },
            primary_key=None,
            if_not_exists=True,
        )
        # trades
        gdb.create_table(
            table="paper_trades",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "wallet_id": "INTEGER",
                "asset_type": "TEXT",
                "asset_id": "INTEGER",
                "side": "TEXT",
                "qty": "REAL",
                "price_tao": "REAL",
                "fee_tao": "REAL",
                "ts": "TEXT",
            },
            primary_key=None,
            if_not_exists=True,
        )
        # valuations
        gdb.create_table(
            table="paper_valuations",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "wallet_id": "INTEGER",
                "ts": "TEXT",
                "total_value_usd": "REAL",
                "pnl_usd": "REAL",
            },
            primary_key=None,
            if_not_exists=True,
        )
        # wallet funding ledger
        gdb.create_table(
            table="paper_wallet_funding",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "wallet_id": "INTEGER",
                "usd_delta": "REAL",
                "tao_delta": "REAL",
                "ts": "TEXT",
                "note": "TEXT",
            },
            primary_key=None,
            if_not_exists=True,
        )
        # Helpful indexes
        try:
            gdb.create_index("paper_positions", ["wallet_id"], if_not_exists=True)
            gdb.create_index("paper_trades", ["wallet_id"], if_not_exists=True)
            gdb.create_index("paper_trades", ["wallet_id", "ts"], if_not_exists=True)
            gdb.create_index("paper_valuations", ["wallet_id", "ts"], if_not_exists=True)
        except Exception:
            pass

    def _repair_schema(self) -> bool:
        """Best-effort repair: drop and recreate paper_* tables with AUTOINCREMENT IDs.

        Use only when initial creation used a non-autoincrement PK and inserts fail.
        """
        try:
            db_path = self.db.db_path  # type: ignore[attr-defined]
            with sqlite3.connect(db_path) as conn:
                cur = conn.cursor()
                for t in ("paper_trades", "paper_positions", "paper_valuations", "paper_wallets"):
                    try:
                        cur.execute(f"DROP TABLE IF EXISTS {t}")
                    except Exception:
                        pass
                conn.commit()
            # Recreate
            self._ensure_schema()
            logger.info("Paper trading tables repaired (recreated with AUTOINCREMENT IDs)")
            return True
        except Exception as e:
            logger.error(f"Failed to repair paper trading schema: {e}")
            return False

    # -------- Wallets --------
    def create_wallet(self, user_id: str, name: Optional[str], initial_usd: float = 0.0, initial_tao: float = 0.0) -> Dict[str, Any]:
        ts = _now_iso()
        row = {
            "user_id": str(user_id),
            "name": name or "Paper Wallet",
            "usd_balance": float(initial_usd or 0.0),
            "tao_balance": float(initial_tao or 0.0),
            "initial_usd": float(initial_usd or 0.0),
            "initial_tao": float(initial_tao or 0.0),
            "created_at": ts,
            "updated_at": ts,
        }
        res = self.db.insert_rows("paper_wallets", [row])
        if not res.get("success"):
            # Attempt one-time schema repair if classic NOT NULL error on id is detected
            err = str(res.get("error", ""))
            if "paper_wallets" in err and ("NOT NULL" in err or "null" in err.lower() or "id" in err):
                if self._repair_schema():
                    res = self.db.insert_rows("paper_wallets", [row])
                    if not res.get("success"):
                        return {"success": False, "error": res.get("error", "insert_failed")}
                else:
                    return {"success": False, "error": err or "insert_failed"}
            else:
                return {"success": False, "error": err or "insert_failed"}
        # fetch last id
        q = self.db.query("SELECT MAX(id) as id FROM paper_wallets")
        wallet_id = int(((q.get("rows") or [{}])[0]).get("id") or 0)
        return {"success": True, "wallet_id": wallet_id}

    def get_wallet(self, wallet_id: int) -> Dict[str, Any]:
        q = self.db.query("SELECT id,user_id,name,usd_balance,tao_balance,initial_usd,initial_tao,created_at,updated_at FROM paper_wallets WHERE id=?", [int(wallet_id)], limit=1)
        rows = q.get("rows") or []
        if not rows:
            return {"success": False, "error": "not_found"}
        return {"success": True, "wallet": rows[0]}

    def find_wallet_by_user(self, user_id: str) -> Dict[str, Any]:
        q = self.db.query(
            "SELECT id,user_id,name,usd_balance,tao_balance,initial_usd,initial_tao,created_at,updated_at FROM paper_wallets WHERE user_id=? ORDER BY id DESC",
            [str(user_id)],
        )
        rows = q.get("rows") or []
        if not rows:
            return {"success": False, "error": "not_found"}
        return {"success": True, "wallet": rows[0]}

    def get_or_create_wallet_by_user(self, user_id: str, *, name: Optional[str] = None) -> Dict[str, Any]:
        found = self.find_wallet_by_user(user_id)
        if found.get("success"):
            return found
        return self.create_wallet(user_id, name or "Paper Wallet", 0.0, 0.0)

    # -------- Portfolio valuation --------
    def _portfolio_value(self, wallet_id: int) -> Tuple[float, List[Dict[str, Any]]]:
        """Return (total_value_usd, positions_detail)."""
        w = self.get_wallet(wallet_id)
        if not w.get("success"):
            return 0.0, []
        wallet = w["wallet"]
        tao_usd = _get_latest_tao_usd() or 0.0
        total = float(wallet.get("usd_balance", 0.0)) + float(wallet.get("tao_balance", 0.0)) * tao_usd
        positions_detail: List[Dict[str, Any]] = []
        pq = self.db.query(
            "SELECT id,asset_type,asset_id,qty,avg_cost_tao,opened_at,closed_at FROM paper_positions WHERE wallet_id=? AND (closed_at IS NULL OR closed_at='')",
            [int(wallet_id)],
        )
        for r in pq.get("rows") or []:
            if r.get("asset_type") == "SUBNET":
                price_tao = _get_latest_alpha_price_tao(int(r.get("asset_id") or 0)) or 0.0
                val_usd = float(r.get("qty", 0.0)) * price_tao * (tao_usd or 0.0)
                positions_detail.append({
                    **r,
                    "price_tao": price_tao,
                    "value_usd": val_usd,
                })
                total += val_usd
            # TAO held as position not modeled; we track TAO at wallet level
        return total, positions_detail

    def portfolio(self, wallet_id: int) -> Dict[str, Any]:
        w = self.get_wallet(wallet_id)
        if not w.get("success"):
            return w
        wallet = w["wallet"]
        total, positions = self._portfolio_value(wallet_id)
        init_usd = float(wallet.get("initial_usd", 0.0)) + float(wallet.get("initial_tao", 0.0)) * ( _get_latest_tao_usd() or 0.0)
        pnl = total - init_usd
        return {
            "success": True,
            "wallet": wallet,
            "positions": positions,
            "total_value_usd": total,
            "pnl_usd": pnl,
        }

    def fund_wallet(self, wallet_id: int, usd_amount: float = 0.0, tao_amount: float = 0.0, note: Optional[str] = None) -> Dict[str, Any]:
        """Add funds to a wallet in USD and/or TAO. Adjusts contributed capital to keep PnL neutral."""
        try:
            usd = float(usd_amount or 0.0)
            tao = float(tao_amount or 0.0)
        except Exception:
            return {"success": False, "error": "invalid_amount"}
        if usd < 0 or tao < 0:
            return {"success": False, "error": "amount_must_be_non_negative"}
        if usd == 0 and tao == 0:
            return {"success": False, "error": "no_amount_provided"}
        w = self.get_wallet(wallet_id)
        if not w.get("success"):
            return w
        wallet = w["wallet"]
        # Update balances and contributed capital
        nb = float(wallet.get("usd_balance", 0.0)) + usd
        nt = float(wallet.get("tao_balance", 0.0)) + tao
        niu = float(wallet.get("initial_usd", 0.0)) + usd
        nit = float(wallet.get("initial_tao", 0.0)) + tao
        self.db.upsert_rows("paper_wallets", [{
            "id": wallet_id,
            "usd_balance": nb,
            "tao_balance": nt,
            "initial_usd": niu,
            "initial_tao": nit,
            "updated_at": _now_iso(),
        }], key_columns=["id"])
        # Ledger entry
        self.db.insert_rows("paper_wallet_funding", [{
            "wallet_id": wallet_id,
            "usd_delta": usd,
            "tao_delta": tao,
            "ts": _now_iso(),
            "note": note or "",
        }])
        # Return new portfolio snapshot
        return self.portfolio(wallet_id)

    # -------- Trading --------
    def trade(self,
              wallet_id: int,
              asset_type: str,
              side: str,
              *,
              asset_id: Optional[int] = None,
              qty: Optional[float] = None,
              usd_amount: Optional[float] = None,
              tao_amount: Optional[float] = None,
              fee_tao: float = 0.0) -> TradeResult:
        asset_type = (asset_type or "").upper()
        side = (side or "").upper()
        if asset_type not in ("TAO", "SUBNET"):
            return TradeResult(False, error="invalid_asset_type")
        if side not in ("BUY", "SELL"):
            return TradeResult(False, error="invalid_side")

        w = self.get_wallet(wallet_id)
        if not w.get("success"):
            return TradeResult(False, error="wallet_not_found")
        wallet = w["wallet"]
        tao_usd = _get_latest_tao_usd()
        if not tao_usd or tao_usd <= 0:
            return TradeResult(False, error="tao_price_unavailable")

        # Helper to update balances
        def _update_wallet(delta_usd: float = 0.0, delta_tao: float = 0.0) -> None:
            nb = float(wallet.get("usd_balance", 0.0)) + delta_usd
            nt = float(wallet.get("tao_balance", 0.0)) + delta_tao
            wallet["usd_balance"], wallet["tao_balance"] = nb, nt
            self.db.upsert_rows("paper_wallets", [{
                "id": wallet_id,
                "usd_balance": nb,
                "tao_balance": nt,
                "updated_at": _now_iso(),
            }], key_columns=["id"]) 

        # TAO trading (USD <-> TAO)
        if asset_type == "TAO":
            if side == "BUY":
                if qty is None and usd_amount is None:
                    return TradeResult(False, error="qty_or_usd_amount_required")
                if qty is None:
                    qty = float(usd_amount or 0.0) / float(tao_usd)
                cost_usd = float(qty) * float(tao_usd)
                if float(wallet.get("usd_balance", 0.0)) + 1e-9 < cost_usd:
                    return TradeResult(False, error="insufficient_usd")
                _update_wallet(delta_usd=-cost_usd, delta_tao=float(qty) - float(fee_tao or 0.0))
                tr = {
                    "wallet_id": wallet_id,
                    "asset_type": "TAO",
                    "asset_id": 0,
                    "side": "BUY",
                    "qty": float(qty),
                    "price_tao": 1.0,  # TAO quoted in TAO
                    "fee_tao": float(fee_tao or 0.0),
                    "ts": _now_iso(),
                }
                tr["tao_usd"] = float(tao_usd)
                tr["price_usd"] = float(tao_usd)
                tr["notional_usd"] = float(cost_usd)
                self.db.insert_rows("paper_trades", [tr])
                return TradeResult(True, trade=tr, wallet=wallet)
            else:  # SELL
                if qty is None:
                    return TradeResult(False, error="qty_required")
                if float(wallet.get("tao_balance", 0.0)) + 1e-9 < float(qty):
                    return TradeResult(False, error="insufficient_tao")
                proceeds_usd = float(qty) * float(tao_usd)
                _update_wallet(delta_usd=proceeds_usd, delta_tao=-float(qty) - float(fee_tao or 0.0))
                tr = {
                    "wallet_id": wallet_id,
                    "asset_type": "TAO",
                    "asset_id": 0,
                    "side": "SELL",
                    "qty": float(qty),
                    "price_tao": 1.0,
                    "fee_tao": float(fee_tao or 0.0),
                    "ts": _now_iso(),
                }
                tr["tao_usd"] = float(tao_usd)
                tr["price_usd"] = float(tao_usd)
                tr["notional_usd"] = float(proceeds_usd)
                self.db.insert_rows("paper_trades", [tr])
                return TradeResult(True, trade=tr, wallet=wallet)

        # SUBNET alpha trading (TAO <-> alpha)
        if asset_type == "SUBNET":
            if asset_id is None:
                return TradeResult(False, error="asset_id_required")
            price_tao = _get_latest_alpha_price_tao(int(asset_id))
            if not price_tao or price_tao <= 0:
                return TradeResult(False, error="alpha_price_unavailable")
            if side == "BUY":
                if qty is None and tao_amount is None:
                    return TradeResult(False, error="qty_or_tao_amount_required")
                if qty is None:
                    qty = float(tao_amount or 0.0) / float(price_tao)
                cost_tao = float(qty) * float(price_tao)
                if float(wallet.get("tao_balance", 0.0)) + 1e-9 < cost_tao:
                    return TradeResult(False, error="insufficient_tao")
                # Upsert/open position and update avg cost
                posq = self.db.query(
                    "SELECT id,qty,avg_cost_tao FROM paper_positions WHERE wallet_id=? AND asset_type='SUBNET' AND asset_id=? AND (closed_at IS NULL OR closed_at='') LIMIT 1",
                    [wallet_id, int(asset_id)],
                    limit=1,
                )
                if (posq.get("rows") or []):
                    pos = posq["rows"][0]
                    new_qty = float(pos.get("qty", 0.0)) + float(qty)
                    # weighted average cost in TAO
                    new_cost = 0.0
                    try:
                        new_cost = (
                            float(pos.get("qty", 0.0)) * float(pos.get("avg_cost_tao", 0.0)) + cost_tao
                        ) / max(new_qty, 1e-12)
                    except Exception:
                        new_cost = float(price_tao)
                    self.db.upsert_rows("paper_positions", [{
                        "id": pos.get("id"),
                        "qty": new_qty,
                        "avg_cost_tao": new_cost,
                    }], key_columns=["id"])
                else:
                    self.db.insert_rows("paper_positions", [{
                        "wallet_id": wallet_id,
                        "asset_type": "SUBNET",
                        "asset_id": int(asset_id),
                        "qty": float(qty),
                        "avg_cost_tao": float(price_tao),
                        "opened_at": _now_iso(),
                    }])
                _update_wallet(delta_tao=-cost_tao - float(fee_tao or 0.0))
                tr = {
                    "wallet_id": wallet_id,
                    "asset_type": "SUBNET",
                    "asset_id": int(asset_id),
                    "side": "BUY",
                    "qty": float(qty),
                    "price_tao": float(price_tao),
                    "fee_tao": float(fee_tao or 0.0),
                    "ts": _now_iso(),
                }
                tr["tao_usd"] = float(tao_usd)
                tr["price_usd"] = float(price_tao) * float(tao_usd)
                tr["notional_usd"] = float(qty) * tr["price_usd"]
                self.db.insert_rows("paper_trades", [tr])
                return TradeResult(True, trade=tr, wallet=wallet)
            else:  # SELL
                if qty is None and tao_amount is None:
                    return TradeResult(False, error="qty_or_tao_amount_required")
                if qty is None:
                    qty = float(tao_amount or 0.0) / float(price_tao)
                # Find open position
                posq = self.db.query(
                    "SELECT id,qty,avg_cost_tao FROM paper_positions WHERE wallet_id=? AND asset_type='SUBNET' AND asset_id=? AND (closed_at IS NULL OR closed_at='') LIMIT 1",
                    [wallet_id, int(asset_id)],
                    limit=1,
                )
                if not (posq.get("rows") or []):
                    return TradeResult(False, error="no_open_position")
                pos = posq["rows"][0]
                if float(pos.get("qty", 0.0)) + 1e-9 < float(qty):
                    return TradeResult(False, error="insufficient_position_qty")
                proceeds_tao = float(qty) * float(price_tao)
                new_qty = float(pos.get("qty", 0.0)) - float(qty)
                updates = {"id": pos.get("id"), "qty": new_qty}
                if new_qty <= 1e-12:
                    updates["closed_at"] = _now_iso()
                self.db.upsert_rows("paper_positions", [updates], key_columns=["id"])
                _update_wallet(delta_tao=proceeds_tao - float(fee_tao or 0.0))
                tr = {
                    "wallet_id": wallet_id,
                    "asset_type": "SUBNET",
                    "asset_id": int(asset_id),
                    "side": "SELL",
                    "qty": float(qty),
                    "price_tao": float(price_tao),
                    "fee_tao": float(fee_tao or 0.0),
                    "ts": _now_iso(),
                }
                tr["tao_usd"] = float(tao_usd)
                tr["price_usd"] = float(price_tao) * float(tao_usd)
                tr["notional_usd"] = float(qty) * tr["price_usd"]
                self.db.insert_rows("paper_trades", [tr])
                return TradeResult(True, trade=tr, wallet=wallet)

        return TradeResult(False, error="unsupported")

    # -------- Simulation (simple buy-and-hold) --------
    def simulate_buy_hold(self,
                          wallet_id: int,
                          netuids: List[int],
                          weights: Optional[List[float]],
                          start_unix: int,
                          end_unix: int,
                          interval: str = "1h",
                          fee_pct: Any = 0.0,
                          slippage_pct: Any = 0.0,
                          checkpoints: Optional[List[int]] = None) -> Dict[str, Any]:
        """Simulate allocating current TAO balance across subnets at start, value at end.

        Returns TAO and USD outcomes (using current TAO/USD price for reporting).
        """
        w = self.get_wallet(wallet_id)
        if not w.get("success"):
            return {"success": False, "error": "wallet_not_found"}
        tao_usd = _get_latest_tao_usd() or 0.0
        if tao_usd <= 0:
            return {"success": False, "error": "tao_price_unavailable"}

        wallet = w["wallet"]
        starting_tao = float(wallet.get("tao_balance", 0.0))
        if starting_tao <= 0:
            return {"success": False, "error": "no_tao_in_wallet"}
        n = len(netuids)
        if n == 0:
            return {"success": False, "error": "no_netuids"}
        if not weights or len(weights) != n:
            weights = [1.0 / n] * n
        # Normalize weights
        sw = sum(weights)
        weights = [w / sw for w in weights]

        # Clamp params
        # Normalize fee/slippage: allow scalar or per-subnet arrays
        fee_list: List[float]
        slip_list: List[float]
        def _norm_list(val: Any, n: int, default: float = 0.0) -> List[float]:
            try:
                if isinstance(val, (list, tuple)):
                    out = [max(0.0, float(x)) for x in list(val)[:n]]
                    if len(out) < n:
                        out += [default] * (n - len(out))
                    return out
                else:
                    v = max(0.0, float(val or default))
                    return [v] * n
            except Exception:
                return [default] * n
        fee_list = _norm_list(fee_pct, n, 0.0)
        slip_list = _norm_list(slippage_pct, n, 0.0)

        # Fetch start/end prices in TAO for each subnet and simulate with fees/slippage
        import sqlite3
        db = _market_db_path()
        res: List[Dict[str, Any]] = []
        total_fees_tao = 0.0
        slippage_effect_tao = 0.0
        # Prepare timeline checkpoints
        ts_list = sorted(set([int(end_unix)] + [int(t) for t in (checkpoints or []) if int(t) >= int(start_unix)]))

        with sqlite3.connect(db) as conn:
            cur = conn.cursor()
            # Prepare accumulators for timeline
            timeline_acc = {t: {"mtm_tao": 0.0, "liq_tao": 0.0} for t in ts_list}
            total_fee_buy_tao = 0.0
            for netuid, weight in zip(netuids, weights):
                try:
                    cur.execute(
                        "SELECT close FROM ohlc_1h WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                        (int(netuid), int(start_unix)),
                    )
                    rs = cur.fetchone()
                    cur.execute(
                        "SELECT close FROM ohlc_1h WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                        (int(netuid), int(end_unix)),
                    )
                    re = cur.fetchone()
                    if not rs or not re:
                        # fallback to 1m if 1h missing
                        cur.execute(
                            "SELECT close FROM ohlc_1m WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                            (int(netuid), int(start_unix)),
                        )
                        rs = cur.fetchone()
                        cur.execute(
                            "SELECT close FROM ohlc_1m WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                            (int(netuid), int(end_unix)),
                        )
                        re = cur.fetchone()
                    if not rs or not re:
                        continue
                    p_start, p_end = float(rs[0]), float(re[0])
                    alloc_tao = starting_tao * float(weight)
                    # Apply slippage on buy/sell
                    s = slip_list[netuids.index(netuid)] if netuid in netuids else 0.0
                    p_buy = p_start * (1.0 + s)
                    p_sell = p_end * (1.0 - s)
                    # Buy leg: fee on alloc, reduce effective capital
                    f = fee_list[netuids.index(netuid)] if netuid in netuids else 0.0
                    fee_buy = alloc_tao * f
                    alloc_net = max(alloc_tao - fee_buy, 0.0)
                    qty_alpha = alloc_net / max(p_buy, 1e-12)
                    # Sell leg: convert back to TAO and pay fee
                    end_tao_gross = qty_alpha * p_sell
                    fee_sell = end_tao_gross * f
                    end_tao = max(end_tao_gross - fee_sell, 0.0)
                    total_fees_tao += (fee_buy + fee_sell)
                    total_fee_buy_tao += fee_buy
                    # Track slippage effect approximated as difference using mid prices vs slipped prices
                    ideal_qty = alloc_tao / max(p_start, 1e-12)
                    ideal_end_tao = ideal_qty * p_end
                    slippage_effect_tao += max(ideal_end_tao - end_tao_gross, 0.0)
                    res.append({
                        "netuid": int(netuid),
                        "weight": float(weight),
                        "p_start_tao": p_start,
                        "p_end_tao": p_end,
                        "alloc_tao": alloc_tao,
                        "price_buy_tao": p_buy,
                        "price_sell_tao": p_sell,
                        "fee_buy_tao": fee_buy,
                        "fee_sell_tao": fee_sell,
                        "end_tao": end_tao,
                        "mtm_end_tao": ideal_end_tao,
                        "realized_pnl_tao": end_tao - alloc_tao,
                        "unrealized_pnl_tao": ideal_end_tao - end_tao,
                        "return_pct": ((p_end / p_start) - 1.0) * 100.0 if p_start > 0 else 0.0,
                    })

                    # Build timeline values for this netuid
                    for t in ts_list:
                        # price at or before t
                        cur.execute(
                            "SELECT close FROM ohlc_1h WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                            (int(netuid), int(t)),
                        )
                        rt = cur.fetchone()
                        if not rt:
                            cur.execute(
                                "SELECT close FROM ohlc_1m WHERE netuid=? AND timestamp_unix<=? ORDER BY timestamp_unix DESC LIMIT 1",
                                (int(netuid), int(t)),
                            )
                            rt = cur.fetchone()
                        if not rt:
                            continue
                        p_t = float(rt[0])
                        mtm_tao = qty_alpha * p_t
                        p_sell_t = p_t * (1.0 - s)
                        liq_gross = qty_alpha * p_sell_t
                        liq_fee = liq_gross * f
                        liq_tao = max(liq_gross - liq_fee, 0.0)
                        timeline_acc[t]["mtm_tao"] += mtm_tao
                        timeline_acc[t]["liq_tao"] += liq_tao
                except Exception as e:
                    logger.warning(f"simulate price fetch failed for {netuid}: {e}")
        total_end_tao = sum(r["end_tao"] for r in res)
        # Add USD equivalents for per-subnet results
        try:
            for r in res:
                r["realized_pnl_usd"] = float(r.get("realized_pnl_tao", 0.0)) * tao_usd
                r["unrealized_pnl_usd"] = float(r.get("unrealized_pnl_tao", 0.0)) * tao_usd
                r["mtm_end_usd"] = float(r.get("mtm_end_tao", 0.0)) * tao_usd
        except Exception:
            pass
        # Build timeline output
        timeline = []
        for t in ts_list:
            mtm_tao = timeline_acc[t]["mtm_tao"]
            liq_tao = timeline_acc[t]["liq_tao"]
            is_final = int(t) == int(ts_list[-1])
            realized_pnl_tao = (liq_tao - starting_tao) if is_final else -total_fee_buy_tao
            unrealized_pnl_tao = mtm_tao - (starting_tao - total_fee_buy_tao)
            timeline.append({
                "ts": int(t),
                "mtm_tao": mtm_tao,
                "mtm_usd": mtm_tao * tao_usd,
                "liquidation_tao": liq_tao,
                "liquidation_usd": liq_tao * tao_usd,
                "realized_pnl_tao": realized_pnl_tao,
                "realized_pnl_usd": realized_pnl_tao * tao_usd,
                "unrealized_pnl_tao": unrealized_pnl_tao,
                "unrealized_pnl_usd": unrealized_pnl_tao * tao_usd,
            })
        return {
            "success": True,
            "start_tao": starting_tao,
            "end_tao": total_end_tao,
            "start_usd": starting_tao * tao_usd,
            "end_usd": total_end_tao * tao_usd,
            "fee_pct": fee_pct,
            "slippage_pct": slippage_pct,
            "fees_tao_total": total_fees_tao,
            "fees_usd_total": total_fees_tao * tao_usd,
            "slippage_effect_tao": slippage_effect_tao,
            "rows": res,
            "timeline": timeline,
        }

    def leaderboard(self) -> Dict[str, Any]:
        """Return wallets sorted by current PnL (USD)."""
        q = self.db.query("SELECT id FROM paper_wallets")
        out: List[Dict[str, Any]] = []
        for row in q.get("rows") or []:
            wid = int(row.get("id"))
            port = self.portfolio(wid)
            if port.get("success"):
                out.append({
                    "wallet_id": wid,
                    "name": port["wallet"].get("name"),
                    "total_value_usd": port.get("total_value_usd"),
                    "pnl_usd": port.get("pnl_usd"),
                })
        out.sort(key=lambda r: float(r.get("pnl_usd") or 0.0), reverse=True)
        return {"success": True, "leaderboard": out}


_paper_service_singleton: Optional[PaperTradingService] = None


def get_paper_trading_service() -> PaperTradingService:
    global _paper_service_singleton
    if _paper_service_singleton is None:
        _paper_service_singleton = PaperTradingService()
    return _paper_service_singleton
