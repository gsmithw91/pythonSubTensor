from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger


logger = get_logger("routes.portfolio_helpers", extra={"service": "routes.portfolio"})


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def get_portfolio_snapshots_list() -> List[Dict[str, Any]]:
    try:
        portfolio_dir = get_project_root() / "data" / "portfolio"
        pattern = str(portfolio_dir / "portfolio_snapshot_*.json")
        snapshot_files = glob.glob(pattern)
        snapshots: List[Dict[str, Any]] = []
        for file_path in snapshot_files:
            filename = os.path.basename(file_path)
            match = re.search(r'portfolio_snapshot_(\d{8}_\d{6})\.json', filename)
            if match:
                timestamp_str = match.group(1)
                try:
                    timestamp = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                    file_size = os.path.getsize(file_path)
                    snapshots.append({
                        "filename": filename,
                        "timestamp": timestamp.isoformat(),
                        "timestamp_display": timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                        "file_size": file_size,
                        "file_path": file_path
                    })
                except ValueError as e:
                    logger.warning(f"Could not parse timestamp from {filename}: {e}")
        snapshots.sort(key=lambda x: x['timestamp'], reverse=True)
        logger.info(f"Found {len(snapshots)} portfolio snapshots")
        return snapshots
    except Exception as e:
        logger.error(f"Error listing portfolio snapshots: {e}")
        return []


def load_portfolio_snapshot(filename: str | None = None) -> Dict[str, Any] | None:
    """Load portfolio snapshot from file."""
    try:
        data_dir = Path("data/portfolio")
        data_dir.mkdir(parents=True, exist_ok=True)
        
        # Always use the corrected snapshot that matches current btcli data
        corrected_file = data_dir / "portfolio_snapshot_corrected.json"
        if corrected_file.exists():
            with open(corrected_file, 'r') as f:
                return json.load(f)
        
        if filename:
            file_path = data_dir / filename
        else:
            # Find the latest snapshot file
            snapshot_files = list(data_dir.glob("portfolio_snapshot_*.json"))
            if not snapshot_files:
                return None
            file_path = max(snapshot_files, key=lambda f: f.stat().st_mtime)
        
        if file_path.exists():
            with open(file_path, 'r') as f:
                data = json.load(f)
            data['_metadata'] = {
                'filename': filename,
                'loaded_at': datetime.now().isoformat(),
                'file_size': os.path.getsize(file_path)
            }
            logger.debug(f"Loaded portfolio snapshot with {len(data.get('positions', []))} positions")
            return data
    except Exception as e:
        logger.error(f"Error loading portfolio snapshot {filename}: {e}")
        return None


def format_portfolio_for_dashboard(portfolio_data: Dict[str, Any]) -> Dict[str, Any]:
    if not portfolio_data:
        return {
            "total_value": 0,
            "total_stake": 0,
            "available_balance": 0,
            "positions": [],
            "performance": {},
            "risk_metrics": {},
            "_metadata": {}
        }
    perf_data = portfolio_data.get("performance", {})
    formatted_performance = {
        "daily_return": f"{perf_data.get('daily_return_pct', 0):.2f}%" if perf_data.get('daily_return_pct') != 0 else "N/A",
        "weekly_return": "N/A",
        "monthly_return": "N/A",
        "ytd_return": f"{perf_data.get('total_return_pct', 0):.2f}%" if perf_data.get('total_return_pct') != 0 else "N/A",
        "sharpe_ratio": perf_data.get('sharpe_ratio', 0),
        "volatility": f"{perf_data.get('volatility', 0):.2f}%" if perf_data.get('volatility') != 0 else "N/A",
        "max_drawdown_pct": perf_data.get('max_drawdown_pct', 0),
        "win_rate": f"{perf_data.get('win_rate', 0):.1f}%" if perf_data.get('win_rate') != 0 else "N/A"
    }
    risk_data = portfolio_data.get("risk_metrics", {})
    formatted_risk_metrics = {
        "concentration_risk": f"{risk_data.get('concentration_risk', 0):.3f}" if risk_data.get('concentration_risk') else "N/A",
        "diversification_score": 1 - risk_data.get('concentration_risk', 0) if risk_data.get('concentration_risk') else 0.5,
        "max_drawdown": f"{perf_data.get('max_drawdown_pct', 0):.2f}%" if perf_data.get('max_drawdown_pct') != 0 else "N/A",
        "volatility": f"{perf_data.get('volatility', 0):.2f}%" if perf_data.get('volatility') != 0 else "N/A",
        "sharpe_ratio": perf_data.get('sharpe_ratio', 0),
        "risk_score": risk_data.get('risk_score', 0),
        "exposure_ratio": risk_data.get('exposure_ratio', 0),
        "cash_reserve_ratio": risk_data.get('cash_reserve_ratio', 0),
        "position_count": risk_data.get('position_count', 0),
        "largest_position_pct": risk_data.get('largest_position_pct', 0)
    }
    formatted = {
        "total_value": portfolio_data.get("total_balance", 0),
        "total_stake": portfolio_data.get("staked_amount", 0),
        "available_balance": portfolio_data.get("free_balance", 0),
        "positions": [],
        "performance": formatted_performance,
        "risk_metrics": formatted_risk_metrics,
        "_metadata": portfolio_data.get("_metadata", {})
    }
    try:
        alloc_map = {}
        for pos in portfolio_data.get("positions", []):
            n = str(pos.get("netuid"))
            tao = float(pos.get("tao_value", 0.0))
            if tao > 0:
                alloc_map[n] = alloc_map.get(n, 0.0) + tao
        if alloc_map:
            try:
                from tools.tools_risk import risk_portfolio_metrics as _risk_port
                r = _risk_port.invoke({"allocation_map": alloc_map}) if hasattr(_risk_port, 'invoke') else _risk_port(allocation_map=alloc_map)
                if isinstance(r, dict) and r.get("success"):
                    m = r.get("metrics", {}) or {}
                    formatted.setdefault("risk_metrics", {})["portfolio"] = {
                        "var_95": m.get("VaR_95"),
                        "portfolio_vol": m.get("portfolio_vol"),
                        "max_weight": m.get("max_weight"),
                        "herfindahl": m.get("herfindahl"),
                    }
            except Exception:
                pass
    except Exception:
        pass
    for position in portfolio_data.get("positions", []):
        try:
            pos_percentage = float(position.get("allocation_pct", 0))
        except Exception:
            pos_percentage = 0.0
        pos_risk_score = 0.3 if pos_percentage < 15 else (0.6 if pos_percentage < 25 else 0.8)
        formatted["positions"].append({
            "subnet_id": position.get("netuid"),
            "stake_amount": position.get("tao_value", 0),
            "percentage": pos_percentage,
            "alpha_amount": position.get("alpha_amount", 0),
            "hotkey": (position.get("hotkey", "")[:8] + "...") if position.get("hotkey") else "",
            "performance_24h": "N/A",
            "risk_score": pos_risk_score,
        })
    return formatted

