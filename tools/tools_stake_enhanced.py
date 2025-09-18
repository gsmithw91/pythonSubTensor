"""
Enhanced Staking Tools - Advanced staking operations toolkit with batch processing, risk management, portfolio monitoring, and automated rebalancing capabilities. Provides sophisticated portfolio management features for the stake_agent with comprehensive risk controls and execution tracking.

Core Functions:
- get_portfolio_status
- batch_stake_operations
- validate_batch_risk_limits
- get_risk_config
- update_risk_config
- auto_rebalance_portfolio
- calculate_position_sizes
- monitor_portfolio_performance
- execute_stop_loss_orders
- generate_portfolio_report
- validate_stake_operation
- record_execution_history
- calculate_rebalance_targets

LangChain Tools:
- get_portfolio_status()
- batch_stake_operations()
- validate_batch_risk_limits()
- get_risk_config()
- update_risk_config()
- auto_rebalance_portfolio()
- calculate_position_sizes()
- monitor_portfolio_performance()
- execute_stop_loss_orders()
- generate_portfolio_report()
- validate_stake_operation()
- record_execution_history()
- calculate_rebalance_targets()

Type: Core
Status: Production
Priority: High
Used by: stake_agent, decision_agent, risk_agent, orchestrator_agent


Documentation: tools_stake_enhanced.md
"""
# Function Documentation Guidelines:
# - Comprehensive parameter validation with risk checks
# - Return value specifications with portfolio metrics
# - Usage examples for batch operations and risk management
# - Error handling for btcli failures and validation errors
# - Risk management considerations and safety checks
# - Portfolio performance tracking and reporting
# - Execution history and audit trail maintenance


import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
import os
from typing import Dict, List, Any, Optional, Union
from functools import wraps
import pandas as pd
import numpy as np

try:
    from langchain_core.tools import tool as _lc_tool
except ImportError:
    def _lc_tool(func):
        return func

from . import stakeTools as st
from .tools_btcli import btcli_stake_list, btcli_wallet_balance, btcli_stake_add, btcli_stake_remove
from logs.logger import log_tool_call, log_stake_operation
from config.logging_config import get_logger
stake_logger = get_logger("stake_tools_enhanced", extra={"service":"stake"})
# Dedicated execution tracer (goes to STAKE_EXEC_LOG_FILE if configured)
stake_exec_logger = get_logger("stake_exec", extra={"service":"stake"})
from tools.response_formatter import ResponseFormatter
from tools.tools_database import record_trade_ledger_entry as _db_record_ledger

# Portfolio monitoring storage
PORTFOLIO_DIR = Path("data/portfolio")
PORTFOLIO_DIR.mkdir(exist_ok=True)

# Risk management configuration (defaults)
DEFAULT_RISK_CONFIG: Dict[str, Union[float, int]] = {
    "max_position_size_pct": 20.0,  # Max 20% of portfolio in single subnet
    "max_total_exposure_pct": 80.0,  # Max 80% of wallet staked
    "min_cash_reserve_pct": 20.0,   # Keep 20% cash reserve
    "rebalance_threshold_pct": 5.0,  # Rebalance if allocation drifts >5%
    "stop_loss_pct": 15.0,          # Stop loss at 15% drawdown
    "max_daily_trades": 10,         # Limit daily trading activity
}

# Backing store for risk profiles
RISK_PROFILES_PATH = PORTFOLIO_DIR / "risk_config_profiles.json"
ACTIVE_PROFILE_PATH = PORTFOLIO_DIR / "risk_active_profile.txt"

def _load_risk_profiles() -> Dict[str, Dict[str, Union[float, int]]]:
    try:
        if RISK_PROFILES_PATH.exists():
            with open(RISK_PROFILES_PATH, 'r') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data  # name -> config
    except Exception:
        pass
    # Seed with a default profile if none exist
    return {"default": dict(DEFAULT_RISK_CONFIG)}

def _save_risk_profiles(profiles: Dict[str, Dict[str, Union[float, int]]]) -> None:
    try:
        with open(RISK_PROFILES_PATH, 'w') as f:
            json.dump(profiles, f, indent=2)
    except Exception:
        # Avoid hard failure for file I/O issues
        pass

def _get_active_profile_name() -> str:
    # Env override takes precedence
    env_profile = os.getenv("RISK_PROFILE")
    if env_profile:
        return env_profile
    try:
        if ACTIVE_PROFILE_PATH.exists():
            return ACTIVE_PROFILE_PATH.read_text().strip() or "default"
    except Exception:
        pass
    return "default"

def _set_active_profile_name(name: str) -> None:
    try:
        ACTIVE_PROFILE_PATH.write_text(name)
    except Exception:
        pass

# Initialize profiles and active config at import-time
_RISK_PROFILES: Dict[str, Dict[str, Union[float, int]]] = _load_risk_profiles()
_ACTIVE_PROFILE: str = _get_active_profile_name()
if _ACTIVE_PROFILE not in _RISK_PROFILES:
    _RISK_PROFILES[_ACTIVE_PROFILE] = dict(DEFAULT_RISK_CONFIG)
    _save_risk_profiles(_RISK_PROFILES)

# This is the live config used by tools (kept for backward compatibility)
RISK_CONFIG: Dict[str, Union[float, int]] = dict(_RISK_PROFILES.get(_ACTIVE_PROFILE, DEFAULT_RISK_CONFIG))

def stake_logger_wrapper(func_name: str):
    """Decorator for logging enhanced stake operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            stake_logger.info(f"Starting enhanced stake operation: {func_name}")
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                stake_logger.info(f"Enhanced stake operation completed: {func_name} - {duration:.2f}s")
                return result
            except Exception as e:
                stake_logger.error(f"Enhanced stake operation failed: {func_name} - {str(e)}")
                raise
        return wrapper
    return decorator


@_lc_tool
@stake_logger_wrapper("batch_stake_operations")
def batch_stake_operations(
    stake_operations: List[Dict[str, Any]], 
    validate_before_execution: bool = True,
    max_concurrent: int = 3,
    workflow_id: Optional[str] = None,
    orchestrator_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Execute multiple stake operations in batch with validation and risk checks.
    
    Args:
        stake_operations: List of dicts with 'netuid', 'amount', optional 'wallet_name'
        validate_before_execution: Check risk limits before executing
        max_concurrent: Maximum concurrent operations (for safety)
        
    Returns:
        Dict containing batch execution results
    """
    try:
        if not stake_operations:
            return {"success": False, "error": "No stake operations provided"}

        # Defensive filter: ensure we only process TAO-based add operations here.
        # If an operation contains 'alpha' or 'alpha_amount', it is likely intended
        # for an unstake flow and should not be treated as a TAO amount.
        try:
            taobased_ops: List[Dict[str, Any]] = []
            skipped_alpha_ops: List[Dict[str, Any]] = []
            for op in stake_operations:
                if any(k in op for k in ("alpha", "alpha_amount")):
                    skipped_alpha_ops.append(op)
                    continue
                taobased_ops.append(op)
            if skipped_alpha_ops:
                stake_exec_logger.warning(
                    f"Skipping {len(skipped_alpha_ops)} alpha-based operation(s) in batch_stake_operations; "
                    f"expected TAO amounts for adds. Netuids={ [op.get('netuid') for op in skipped_alpha_ops] }"
                )
            stake_operations = taobased_ops
            if not stake_operations:
                return {"success": False, "error": "No TAO-based add operations to execute"}
        except Exception:
            # In case filtering fails for unexpected shapes, proceed with original list
            pass
        
        # Resolve max_concurrent from YAML (fallback env) if provided
        try:
            try:
                _cfg = load_cfg()
                _mc_env = int(get_int(_cfg, "stake.max_concurrent_ops", env_name="MAX_CONCURRENT_STAKE_OPS", default=max_concurrent))
            except Exception:
                _mc_env = int(os.getenv("MAX_CONCURRENT_STAKE_OPS", str(max_concurrent)))
            if _mc_env > 0:
                max_concurrent = _mc_env
        except Exception:
            pass
        
        stake_exec_logger.info(f"batch_stake_operations: received {len(stake_operations)} ops; validate={validate_before_execution}; max_concurrent={max_concurrent}")

        # Funds safeguard: ensure total requested amount does not exceed available free balance
        try:
            # Determine wallet name from operations or defaults
            wallet_name = None
            for op in stake_operations:
                if op.get("wallet_name"):
                    wallet_name = op.get("wallet_name")
                    break
            if wallet_name is None:
                from config.config import get_default_wallet_name
                wallet_name = get_default_wallet_name()
            # Fetch free balance
            bal = btcli_wallet_balance.invoke({"wallet_name": wallet_name}) if hasattr(btcli_wallet_balance, 'invoke') else btcli_wallet_balance(wallet_name)
            free = 0.0
            if isinstance(bal, dict):
                totals = bal.get("totals") or {}
                free = float(totals.get("free_tao", 0.0) or 0.0)
            # Sum requested
            total_req = 0.0
            for op in stake_operations:
                try:
                    total_req += float(op.get("amount", 0) or 0)
                except Exception:
                    pass
            if total_req > free and total_req > 0:
                scale = free / total_req if total_req > 0 else 0.0
                stake_exec_logger.info(f"Scaling batch stake amounts by {scale:.6f} to fit free balance {free} (requested {total_req})")
                for op in stake_operations:
                    try:
                        amt = float(op.get("amount", 0) or 0)
                        op["amount"] = round(amt * scale, 6)
                    except Exception:
                        continue
        except Exception as e:
            stake_exec_logger.warning(f"Funds safeguard check skipped due to error: {e}")

        results = {
            "batch_id": f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "total_operations": len(stake_operations),
            "successful": 0,
            "failed": 0,
            "operations": [],
            "total_amount": 0.0,
            "risk_checks": {"passed": True, "warnings": []}
        }
        
        # Pre-execution validation
        if validate_before_execution:
            try:
                inv = getattr(validate_batch_risk_limits, 'invoke', None)
                if callable(inv):
                    risk_check = inv({"stake_operations": stake_operations})
                else:
                    risk_check = validate_batch_risk_limits(stake_operations=stake_operations)  # type: ignore[misc]
            except Exception as e:
                stake_logger.error(f"Risk validation invocation failed: {e}")
                risk_check = {"passed": False, "issues": [str(e)]}
            results["risk_checks"] = risk_check
            stake_exec_logger.info(f"risk_validation: passed={risk_check.get('passed')} issues={len(risk_check.get('issues', [])) if isinstance(risk_check, dict) else 'n/a'}")
            
            if not risk_check["passed"]:
                stake_exec_logger.warning(f"batch aborted: risk validation failed | issues={risk_check.get('issues')}")
                return {
                    "success": False,
                    "error": "Batch failed risk validation",
                    "risk_issues": risk_check["issues"],
                    "results": results
                }
        
        # Execute operations in chunks of size max_concurrent for safety
        def _chunks(lst, n):
            for i in range(0, len(lst), n):
                yield lst[i:i+n]

        op_index = 0
        for chunk in _chunks(stake_operations, max_concurrent):
            # execute this chunk sequentially (or could parallelize in future)
            for operation in chunk:
                i = op_index
                op_result = {
                    "operation_index": i,
                    "netuid": operation.get("netuid"),
                    "amount": operation.get("amount"),
                    "timestamp": datetime.now().isoformat(),
                    "success": False,
                    "error": None,
                    "execution_result": None
                }
                
                try:
                    stake_exec_logger.info(f"execute op idx={i} netuid={operation.get('netuid')} amount={operation.get('amount')} wallet={operation.get('wallet_name')}")
                    # Execute single stake operation using LangChain invoke
                    exec_result = btcli_stake_add.invoke({
                        "netuid": operation["netuid"],
                        "amount": str(operation["amount"]),
                        "wallet_name": operation.get("wallet_name"),
                        "wallet_hotkey": operation.get("wallet_hotkey"),
                        "auto_confirm": True
                    })
                    op_result["execution_result"] = exec_result
                    op_result["success"] = exec_result.get("returncode") == 0
                    
                    if op_result["success"]:
                        results["successful"] += 1
                        results["total_amount"] += float(operation["amount"])
                        # Record ledger entry (best-effort) with current price snapshot
                        try:
                            price = None
                            try:
                                from tools.tools_subnet import fetch_subnets_live
                                rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
                                for r in rows:
                                    if int(r.get('netuid')) == int(operation["netuid"]):
                                        price = float(r.get('price_tao_per_alpha', 0.0) or 0.0)
                                        break
                            except Exception:
                                price = None
                            from config.config import get_default_wallet_config
                            cfg = get_default_wallet_config()
                            _ = _db_record_ledger.invoke({
                                "wallet_name": operation.get("wallet_name") or cfg.get("default_wallet_name"),
                                "wallet_hotkey": operation.get("wallet_hotkey") or cfg.get("default_wallet_hotkey"),
                                "netuid": int(operation["netuid"]),
                                "action": "stake_add",
                                "tao_amount": float(operation.get("amount", 0.0) or 0.0),
                                "alpha_amount": None,
                                "price_tao_per_alpha": price,
                                "tx_id": (exec_result.get("tx_id") if isinstance(exec_result, dict) else None),
                                "notes": "batch_stake_operations",
                            }) if hasattr(_db_record_ledger, 'invoke') else _db_record_ledger(
                                wallet_name=operation.get("wallet_name") or cfg.get("default_wallet_name"),
                                wallet_hotkey=operation.get("wallet_hotkey") or cfg.get("default_wallet_hotkey"),
                                netuid=int(operation["netuid"]),
                                action="stake_add",
                                tao_amount=float(operation.get("amount", 0.0) or 0.0),
                                alpha_amount=None,
                                price_tao_per_alpha=price,
                                tx_id=(exec_result.get("tx_id") if isinstance(exec_result, dict) else None),
                                notes="batch_stake_operations",
                            )
                        except Exception:
                            pass
                    else:
                        results["failed"] += 1
                        op_result["error"] = exec_result.get("stderr", "Unknown error")
                        stake_exec_logger.error(f"op failed idx={i} netuid={operation.get('netuid')} err={op_result['error']}")
                    
                except Exception as e:
                    op_result["error"] = str(e)
                    results["failed"] += 1
                    stake_exec_logger.exception(f"exception executing op idx={i} netuid={operation.get('netuid')}: {e}")
                
                results["operations"].append(op_result)
                op_index += 1

            # Brief delay between chunks for safety
            time.sleep(1)
        
        # Update portfolio tracking
        update_portfolio_tracking(results)
        
        stake_logger.info(f"Batch operation completed: {results['successful']}/{results['total_operations']} successful")
        stake_exec_logger.info(f"batch completed: {results['successful']}/{results['total_operations']} success; total_amount={results['total_amount']:.6f} TAO")
        # Explicit unit summary for readability in live logs
        try:
            stake_exec_logger.info(f"staking_total: {results['total_amount']:.6f} TAO")
        except Exception:
            pass
        
        # Prepare compact operation results for response (limit size)
        op_summaries = []
        for op in results["operations"][:50]:
            op_summaries.append({
                "index": op.get("operation_index"),
                "netuid": op.get("netuid"),
                "amount": op.get("amount"),
                "success": op.get("success"),
                "error": (op.get("error") or None),
            })

        # UI-friendly execution summary (aggregated by netuid)
        per_subnet: Dict[int, Dict[str, Any]] = {}
        for op in results["operations"]:
            n = int(op.get("netuid", -1)) if op.get("netuid") is not None else -1
            if n < 0:
                continue
            per_subnet.setdefault(n, {"netuid": n, "amount_tao": 0.0, "success_count": 0, "failure_count": 0})
            try:
                per_subnet[n]["amount_tao"] += float(op.get("amount") or 0.0)
            except Exception:
                pass
            if op.get("success"):
                per_subnet[n]["success_count"] += 1
            else:
                per_subnet[n]["failure_count"] += 1
        ui_execution_summary = {
            "total_staked_tao": round(results["total_amount"], 6),
            "operation_count": results["total_operations"],
            "successful": results["successful"],
            "failed": results["failed"],
            "per_subnet": list(per_subnet.values())
        }

        return ResponseFormatter.format_stake_response(
            operation="batch_stake",
            success=True,
            data={
                "batch_id": results["batch_id"],
                "summary": {
                    "total_operations": results["total_operations"],
                    "successful_operations": results["successful"],
                    "failed_operations": results["failed"],
                    "total_amount": results["total_amount"]
                },
                "operations": op_summaries
                ,
                "ui_execution_summary": ui_execution_summary
            },
            message=f"Batch completed: {results['successful']}/{results['total_operations']} operations successful; staking {results['total_amount']:.6f} TAO",
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        ).to_dict()

    except Exception as e:
        stake_logger.error(f"Batch stake operation failed: {str(e)}")
        return {"success": False, "error": str(e)}


# ---------------------------------------------
# Name/ID aware convenience tools (add/remove)
# ---------------------------------------------

def _resolve_identifier_to_netuid(identifier: Any) -> Dict[str, Any]:
    try:
        # Numeric fast-path
        try:
            n = int(identifier)  # type: ignore[arg-type]
            return {"success": True, "netuid": n, "name": None}
        except Exception:
            pass
        # Resolve by name using subnetTools
        from tools.subnetTools import resolve_subnet_identifier
        res = resolve_subnet_identifier(identifier)
        return res if isinstance(res, dict) else {"success": False}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("stake_add_by_identifier")
def stake_add_by_identifier(
    identifier: Any,
    tao_amount: float,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    auto_confirm: bool = True,
) -> Dict[str, Any]:
    """Stake TAO to a subnet using a human-friendly identifier (name or netuid)."""
    try:
        res = _resolve_identifier_to_netuid(identifier)
        if not res.get("success"):
            return {"success": False, "error": "identifier_ambiguous", "matches": res.get("matches")}
        netuid = int(res.get("netuid"))

        # Normalize wallet defaults
        from config.config import get_default_wallet_config
        cfg = get_default_wallet_config()
        wallet_name = wallet_name or cfg.get("default_wallet_name")
        wallet_hotkey = wallet_hotkey or cfg.get("default_wallet_hotkey")

        # Execute add via btcli tool
        _inv = getattr(btcli_stake_add, 'invoke', None)
        exec_res = _inv({
            "netuid": netuid,
            "amount": str(tao_amount),
            "wallet_name": wallet_name,
            "wallet_hotkey": wallet_hotkey,
            "auto_confirm": auto_confirm,
        }) if callable(_inv) else btcli_stake_add(
            netuid=netuid,
            amount=str(tao_amount),
            wallet_name=wallet_name,
            wallet_hotkey=wallet_hotkey,
            auto_confirm=auto_confirm,
        )

        ok = bool((exec_res or {}).get('returncode', 1) == 0)
        return ResponseFormatter.format_stake_response(
            operation="stake_add_by_identifier",
            success=ok,
            data={"netuid": netuid, "identifier": identifier, "amount_tao": float(tao_amount), "exec": exec_res},
            message=("Stake added" if ok else (exec_res or {}).get('stderr', 'Stake add failed')),
        ).to_dict()
    except Exception as e:
        return {"success": False, "error": str(e)}


def _find_alpha_for_netuid(stake_info: Dict[str, Any], netuid: int) -> Optional[float]:
    """Best-effort extraction of alpha (stake_value/alpha_amount) for a given netuid from btcli_stake_list output."""
    try:
        # Common structure: {"stake_info": { hotkey_addr: [ {"netuid": N, "stake_value": a, ...}, ... ] } }
        data = stake_info.get("stake_info") if isinstance(stake_info, dict) else None
        if isinstance(data, dict):
            for _, stakes in data.items():
                for s in stakes or []:
                    try:
                        if int(s.get("netuid")) == int(netuid):
                            # prefer explicit alpha field names
                            if s.get("alpha_amount") is not None:
                                return float(s.get("alpha_amount") or 0.0)
                            return float(s.get("stake_value") or 0.0)
                    except Exception:
                        continue
        # Alternate shapes (list of stakes)
        if isinstance(stake_info, list):
            for s in stake_info:
                try:
                    if int(s.get("netuid")) == int(netuid):
                        return float(s.get("stake_value") or s.get("alpha_amount") or 0.0)
                except Exception:
                    continue
    except Exception:
        pass
    return None


@_lc_tool
@stake_logger_wrapper("stake_remove_by_identifier")
def stake_remove_by_identifier(
    identifier: Any,
    alpha_amount: Optional[float] = None,
    percent: Optional[float] = None,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    auto_confirm: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Remove (unstake) using a name or netuid. Provide either absolute alpha_amount (ᚦ) or percent in [0,1].
    When percent is provided, fetch current alpha and compute round(alpha*percent, 3). Enforce a minimum
    alpha step (env STAKE_MIN_ALPHA_STEP, default 0.005) to avoid AmountTooLow.
    """
    try:
        res = _resolve_identifier_to_netuid(identifier)
        if not res.get("success"):
            return {"success": False, "error": "identifier_ambiguous", "matches": res.get("matches")}
        netuid = int(res.get("netuid"))

        # Normalize wallet defaults
        from config.config import get_default_wallet_config
        cfg = get_default_wallet_config()
        wallet_name = wallet_name or cfg.get("default_wallet_name")
        wallet_hotkey = wallet_hotkey or cfg.get("default_wallet_hotkey")

        # Normalize percent/alpha inputs
        def _parse_percent(val: Any) -> Optional[float]:
            try:
                if val is None:
                    return None
                if isinstance(val, str):
                    v = val.strip().lower()
                    # Accept markers like %, $, words
                    v = v.replace("percent", "").replace("pct", "").replace(" ", "")
                    if v.endswith("%") or v.endswith("$"):
                        v = v[:-1]
                    f = float(v)
                else:
                    f = float(val)
                # If user provided 10 -> 10% => 0.10; if 0.1 keep as fraction
                return (f / 100.0) if f > 1 else f
            except Exception:
                return None

        # If alpha_amount is a string with percent markers, treat it as percent input
        if percent is None and isinstance(alpha_amount, str):
            _p = _parse_percent(alpha_amount)
            if _p is not None:
                percent = _p
                alpha_amount = None

        # If percent provided, normalize it
        if percent is not None:
            percent = _parse_percent(percent)

        # Determine alpha to remove
        alpha_to_remove: Optional[float] = None
        if percent is not None:
            _inv = getattr(btcli_stake_list, 'invoke', None)
            stake_info = _inv({"wallet_name": wallet_name}) if callable(_inv) else btcli_stake_list(wallet_name=wallet_name)
            current_alpha = _find_alpha_for_netuid(stake_info, netuid)
            if current_alpha is None:
                return {"success": False, "error": "position_not_found", "netuid": netuid}
            alpha_to_remove = round(float(current_alpha) * float(percent), 3)
        else:
            try:
                alpha_to_remove = float(alpha_amount or 0.0)
            except Exception:
                alpha_to_remove = 0.0

        if not alpha_to_remove or alpha_to_remove <= 0:
            return {"success": False, "error": "invalid_alpha_amount"}

        # Minimum step guard
        try:
            MIN_ALPHA_STEP = float(os.getenv("STAKE_MIN_ALPHA_STEP", "0.005"))
        except Exception:
            MIN_ALPHA_STEP = 0.005
        if alpha_to_remove < MIN_ALPHA_STEP:
            alpha_to_remove = MIN_ALPHA_STEP

        if dry_run:
            return {
                "success": True,
                "plan": {
                    "netuid": netuid,
                    "identifier": identifier,
                    "alpha": float(alpha_to_remove),
                    **({"percent": float(percent)} if percent is not None else {}),
                }
            }

        # Execute removal via btcli tool
        _inv2 = getattr(btcli_stake_remove, 'invoke', None)
        exec_res = _inv2({
            "netuid": netuid,
            "amount": str(alpha_to_remove),
            "wallet_name": wallet_name,
            "wallet_hotkey": wallet_hotkey,
            "auto_confirm": auto_confirm,
            "get_stake_info_first": False,
        }) if callable(_inv2) else btcli_stake_remove(
            netuid=netuid,
            amount=str(alpha_to_remove),
            wallet_name=wallet_name,
            wallet_hotkey=wallet_hotkey,
            auto_confirm=auto_confirm,
            get_stake_info_first=False,
        )

        ok = bool((exec_res or {}).get('returncode', 1) == 0)
        return ResponseFormatter.format_stake_response(
            operation="stake_remove_by_identifier",
            success=ok,
            data={
                "netuid": netuid,
                "identifier": identifier,
                "alpha": float(alpha_to_remove),
                **({"percent": float(percent)} if percent is not None else {}),
                "exec": exec_res
            },
            message=("Stake removed" if ok else (exec_res or {}).get('stderr', 'Stake remove failed')),
        ).to_dict()
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("batch_stake_remove")
def batch_stake_remove(
    operations: List[Dict[str, Any]],
    wallet_name: Optional[str] = None,
    validate_risk: bool = False,
    workflow_id: Optional[str] = None,
    orchestrator_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Remove/unstake from multiple subnets in batch using ALPHA amounts.

    Args:
        operations: List of dicts with 'netuid' and 'alpha' (or 'alpha_amount')
        wallet_name: Optional wallet name
        validate_risk: Placeholder (not enforced for removals)
    """
    try:
        if not operations:
            return {"success": False, "error": "No operations provided"}
        from config.config import get_default_wallet_config
        cfg = get_default_wallet_config()
        if not wallet_name:
            wallet_name = cfg.get("default_wallet_name")

        results = {
            "batch_id": f"batch_rm_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "total_operations": len(operations),
            "successful": 0,
            "failed": 0,
            "operations": [],
            "total_alpha": 0.0,
        }
        for i, op in enumerate(operations):
            netuid = op.get("netuid")
            if not netuid:
                subnet_name = op.get("subnet_name")
                if subnet_name:
                    netuid = resolve_subnet_name(subnet_name)
                    if not netuid:
                        results["failed"] += 1
                        results["operations"].append({
                            "operation_index": i,
                            "netuid": None,
                            "alpha": None,
                            "success": False,
                            "error": f"Failed to resolve subnet name '{subnet_name}'"
                        })
                        continue
                else:
                    results["failed"] += 1
                    results["operations"].append({
                        "operation_index": i,
                        "netuid": None,
                        "alpha": None,
                        "success": False,
                        "error": "Missing 'netuid' and 'subnet_name'"
                    })
                    continue
            alpha = op.get("alpha") or op.get("alpha_amount") or op.get("amount")
            if isinstance(alpha, str) and alpha.endswith("%"):
                alpha_value = float(alpha[:-1])
                alpha_amount = get_alpha_amount(netuid, alpha_value)
                if alpha_amount is None:
                    results["failed"] += 1
                    results["operations"].append({
                        "operation_index": i,
                        "netuid": netuid,
                        "alpha": alpha,
                        "success": False,
                        "error": f"Failed to get alpha amount for subnet {netuid}"
                    })
                    continue
                alpha = str(alpha_amount)
            try:
                alpha_f = float(alpha)
            except Exception:
                alpha_f = 0.0
            rec = {"operation_index": i, "netuid": netuid, "alpha": alpha_f, "success": False}
            try:
                exec_res = btcli_stake_remove.invoke({
                    "netuid": netuid,
                    "amount": str(alpha_f),
                    "wallet_name": wallet_name,
                    "wallet_hotkey": cfg.get("default_wallet_hotkey"),
                    "auto_confirm": True,
                    "get_stake_info_first": False,
                })
                rec["execution_result"] = exec_res
                ok = bool((exec_res or {}).get("returncode", 1) == 0)
                rec["success"] = ok
                results["successful"] += 1 if ok else 0
                results["failed"] += 0 if ok else 1
                if ok:
                    results["total_alpha"] += alpha_f
                    # Ledger entry for removal
                    try:
                        _ = _db_record_ledger.invoke({
                            "wallet_name": wallet_name,
                            "wallet_hotkey": cfg.get("default_wallet_hotkey"),
                            "netuid": int(netuid),
                            "action": "stake_remove",
                            "tao_amount": None,
                            "alpha_amount": float(alpha_f),
                            "price_tao_per_alpha": None,
                            "tx_id": (exec_res.get("tx_id") if isinstance(exec_res, dict) else None),
                            "notes": "batch_stake_remove",
                        }) if hasattr(_db_record_ledger, 'invoke') else _db_record_ledger(
                            wallet_name=wallet_name,
                            wallet_hotkey=cfg.get("default_wallet_hotkey"),
                            netuid=int(netuid),
                            action="stake_remove",
                            tao_amount=None,
                            alpha_amount=float(alpha_f),
                            price_tao_per_alpha=None,
                            tx_id=(exec_res.get("tx_id") if isinstance(exec_res, dict) else None),
                            notes="batch_stake_remove",
                        )
                    except Exception:
                        pass
            except Exception as e:
                rec["error"] = str(e)
                results["failed"] += 1
            results["operations"].append(rec)
            if i < len(operations) - 1:
                time.sleep(1)

        # Explicit unit summary for readability in live logs
        try:
            stake_exec_logger.info(f"removing_total: {results['total_alpha']:.6f} α")
        except Exception:
            pass

        return ResponseFormatter.format_stake_response(
            operation="batch_stake_remove",
            success=True,
            data={
                "batch_id": results["batch_id"],
                "summary": {
                    "total_operations": results["total_operations"],
                    "successful_operations": results["successful"],
                    "failed_operations": results["failed"],
                    "total_alpha": results["total_alpha"],
                }
            },
            message=f"Batch remove completed: {results['successful']}/{results['total_operations']} succeeded; removing {results['total_alpha']:.6f} α",
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        ).to_dict()
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("get_portfolio_status")
def get_portfolio_status(
    wallet_name: Optional[str] = None,
    include_performance: bool = True,
    include_risk_metrics: bool = True,
    workflow_id: Optional[str] = None,
    orchestrator_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Get comprehensive portfolio status with performance and risk metrics.
    
    Args:
        wallet_name: Optional wallet name
        include_performance: Calculate performance metrics
        include_risk_metrics: Calculate risk metrics
        
    Returns:
        Dict containing comprehensive portfolio status
    """
    try:
        # Ensure we have a wallet name to avoid interactive prompts
        from config.config import get_default_wallet_name
        if not wallet_name:
            wallet_name = get_default_wallet_name()
        
        # Get current stakes - use direct function call to avoid LangChain wrapper conflicts
        try:
            from . import tools_btcli
            stakes_result = tools_btcli.btcli_stake_list.__wrapped__(wallet_name=wallet_name) if hasattr(tools_btcli.btcli_stake_list, '__wrapped__') else tools_btcli.btcli_stake_list(wallet_name=wallet_name)
        except Exception as e:
            logger.warning(f"Direct stake list call failed: {e}, trying invoke method")
            _inv = getattr(btcli_stake_list, 'invoke', None)
            stakes_result = _inv({"wallet_name": wallet_name}) if callable(_inv) else btcli_stake_list(wallet_name=wallet_name)
        
        if not stakes_result.get("success", True):
            return {"success": False, "error": "Failed to get stake list"}
        
        # Get wallet balance - use direct function call to avoid LangChain wrapper conflicts
        try:
            from . import tools_btcli
            balance_result = tools_btcli.btcli_wallet_balance.__wrapped__(wallet_name=wallet_name) if hasattr(tools_btcli.btcli_wallet_balance, '__wrapped__') else tools_btcli.btcli_wallet_balance(wallet_name=wallet_name)
        except Exception as e:
            logger.warning(f"Direct wallet balance call failed: {e}, trying invoke method")
            _inv2 = getattr(btcli_wallet_balance, 'invoke', None)
            balance_result = _inv2({"wallet_name": wallet_name}) if callable(_inv2) else btcli_wallet_balance(wallet_name=wallet_name)
        if not balance_result.get("success", True):
            return {"success": False, "error": "Failed to get wallet balance"}
        
        # Parse portfolio data
        portfolio = {
            "timestamp": datetime.now().isoformat(),
            "wallet_name": wallet_name or "default",
            "total_balance": 0.0,
            "staked_amount": 0.0,
            "free_balance": 0.0,
            "positions": [],
            "allocation": {},
            "risk_metrics": {},
            "performance": {},
            "recommendations": []
        }
        
        # Extract balance information from fixed wallet_balance_json format
        if "totals" in balance_result:
            portfolio["total_balance"] = float(balance_result["totals"].get("total_tao", 0))
            portfolio["free_balance"] = float(balance_result["totals"].get("free_tao", 0))
        
        # Extract stake positions
        if "stake_info" in stakes_result:
            for hotkey_addr, stakes in stakes_result["stake_info"].items():
                for stake in stakes:
                    position = {
                        "netuid": stake.get("netuid"),
                        "tao_value": float(stake.get("value", 0)),
                        "alpha_amount": float(stake.get("stake_value", 0)),
                        "hotkey": hotkey_addr,
                        "allocation_pct": 0.0  # Will calculate below
                    }
                    portfolio["positions"].append(position)
                    portfolio["staked_amount"] += position["tao_value"]
        
        # Calculate allocations
        if portfolio["total_balance"] > 0:
            for position in portfolio["positions"]:
                position["allocation_pct"] = (position["tao_value"] / portfolio["total_balance"]) * 100
                
                netuid = position["netuid"]
                if netuid not in portfolio["allocation"]:
                    portfolio["allocation"][netuid] = 0.0
                portfolio["allocation"][netuid] += position["allocation_pct"]
        
        # Calculate risk metrics
        if include_risk_metrics:
            portfolio["risk_metrics"] = calculate_risk_metrics(portfolio)
        
        # Calculate performance metrics
        if include_performance:
            portfolio["performance"] = calculate_performance_metrics(portfolio)
        
        portfolio_status = {
            "staked_amount": portfolio["staked_amount"],
            "free_balance": portfolio["free_balance"],
            "total_balance": portfolio["total_balance"],
            "positions": portfolio["positions"],
            "allocation": portfolio["allocation"],
            "risk_metrics": portfolio["risk_metrics"],
            "performance": portfolio["performance"],
            "recommendations": generate_portfolio_recommendations(portfolio)
        }
        
        # Save portfolio snapshot
        save_portfolio_snapshot(portfolio)
        
        # Format for frontend consumption (avoid self-referential structures)
        formatted_portfolio = ResponseFormatter.format_portfolio_status(portfolio_status)
        # Build a separate frontend payload; do NOT nest it inside formatted_portfolio
        frontend_payload = None
        try:
            frontend_payload = ResponseFormatter.frontend_payload(
                output_type="portfolio_status",
                data=dict(formatted_portfolio),  # shallow copy to avoid accidental cycles
                message="Portfolio status",
                success=True
            )
        except Exception:
            frontend_payload = None

        return ResponseFormatter.format_stake_response(
            operation="portfolio_status",
            success=True,
            data={
                "portfolio": formatted_portfolio,
                **({"frontend": frontend_payload} if frontend_payload else {})
            },
            message=f"Portfolio retrieved: {portfolio_status.get('staked_amount', 0):.3f} TAO staked across {len(portfolio_status.get('positions', []))} positions",
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        ).to_dict()
    except RecursionError as e:
        stake_logger.error(f"Recursion error in get_portfolio_status: {e}")
        return {"success": False, "error": "recursion_error", "message": str(e)}
    except Exception as e:
        stake_logger.error(f"Failed to get portfolio status: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("validate_batch_risk_limits")
def validate_batch_risk_limits(stake_operations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate batch operations against risk management rules.
    
    Args:
        stake_operations: List of stake operations to validate
        
    Returns:
        Dict containing validation results
    """
    try:
        # Get current portfolio status directly to avoid recursion
        from config.config import get_default_wallet_name
        wallet_name = get_default_wallet_name()
        
        # Get current stakes using LangChain invoke
        stakes_result = btcli_stake_list.invoke({"wallet_name": wallet_name})
        if not stakes_result.get("success", True):
            return {"passed": False, "issues": ["Failed to get stake list"]}
        
        # Get wallet balance using LangChain invoke
        balance_result = btcli_wallet_balance.invoke({"wallet_name": wallet_name})
        if not balance_result.get("success", True):
            return {"passed": False, "issues": ["Failed to get wallet balance"]}
        
        # Build minimal portfolio data for validation
        portfolio = {
            "total_balance": 0.0,
            "staked_amount": 0.0,
            "free_balance": 0.0,
            "allocation": {}
        }
        
        # Extract balance information
        if "totals" in balance_result:
            portfolio["total_balance"] = float(balance_result["totals"].get("total_tao", 0))
            portfolio["free_balance"] = float(balance_result["totals"].get("free_tao", 0))
        
        # Extract stake positions for allocation calculation
        if "stake_info" in stakes_result:
            for hotkey_addr, stakes in stakes_result["stake_info"].items():
                for stake in stakes:
                    tao_value = float(stake.get("value", 0))
                    netuid = stake.get("netuid")
                    portfolio["staked_amount"] += tao_value
                    
                    if portfolio["total_balance"] > 0:
                        allocation_pct = (tao_value / portfolio["total_balance"]) * 100
                        if netuid not in portfolio["allocation"]:
                            portfolio["allocation"][netuid] = 0.0
                        portfolio["allocation"][netuid] += allocation_pct
        
        validation = {
            "passed": True,
            "issues": [],
            "warnings": [],
            "risk_checks": {}
        }
        
        # Calculate total new investment
        total_new_investment = sum(float(op["amount"]) for op in stake_operations)
        
        # Check 1: Cash reserve requirement
        available_cash = portfolio["free_balance"]
        required_reserve = portfolio["total_balance"] * (RISK_CONFIG["min_cash_reserve_pct"] / 100)
        
        if (available_cash - total_new_investment) < required_reserve:
            validation["issues"].append(
                f"Insufficient cash reserve. Need {required_reserve:.2f} TAO reserve, "
                f"would have {available_cash - total_new_investment:.2f} TAO after operations"
            )
            validation["passed"] = False
        
        # Check 2: Maximum exposure limit
        current_exposure_pct = (portfolio["staked_amount"] / portfolio["total_balance"]) * 100 if portfolio["total_balance"] > 0 else 0
        new_exposure_pct = ((portfolio["staked_amount"] + total_new_investment) / portfolio["total_balance"]) * 100 if portfolio["total_balance"] > 0 else 0
        
        if new_exposure_pct > RISK_CONFIG["max_total_exposure_pct"]:
            validation["issues"].append(
                f"Total exposure would exceed limit. Max: {RISK_CONFIG['max_total_exposure_pct']}%, "
                f"would be: {new_exposure_pct:.1f}%"
            )
            validation["passed"] = False
        
        # Check 3: Position size limits per subnet
        for op in stake_operations:
            netuid = op["netuid"]
            amount = float(op["amount"])
            
            # Current allocation for this subnet
            current_allocation = portfolio["allocation"].get(netuid, 0.0)
            new_allocation_pct = ((amount / portfolio["total_balance"]) * 100) + current_allocation if portfolio["total_balance"] > 0 else 0
            
            if new_allocation_pct > RISK_CONFIG["max_position_size_pct"]:
                validation["issues"].append(
                    f"Subnet {netuid} position would exceed limit. Max: {RISK_CONFIG['max_position_size_pct']}%, "
                    f"would be: {new_allocation_pct:.1f}%"
                )
                validation["passed"] = False
        
        # Check 4: Daily trading limits
        daily_trades = get_daily_trade_count()
        if daily_trades + len(stake_operations) > RISK_CONFIG["max_daily_trades"]:
            validation["warnings"].append(
                f"Approaching daily trade limit. Current: {daily_trades}, "
                f"limit: {RISK_CONFIG['max_daily_trades']}"
            )
        
        validation["risk_checks"] = {
            "total_new_investment": total_new_investment,
            "available_cash": available_cash,
            "required_reserve": required_reserve,
            "current_exposure_pct": current_exposure_pct,
            "new_exposure_pct": new_exposure_pct,
            "daily_trades": daily_trades
        }
        
        return validation
        
    except Exception as e:
        return {"passed": False, "issues": [f"Risk validation failed: {str(e)}"]}


@_lc_tool
@stake_logger_wrapper("auto_rebalance_portfolio")
def auto_rebalance_portfolio(
    target_allocations: Dict[int, float],
    wallet_name: Optional[str] = None,
    dry_run: bool = True,
    rebalance_threshold: float = 5.0
) -> Dict[str, Any]:
    """
    Automatically rebalance portfolio to target allocations.
    
    Args:
        target_allocations: Dict mapping netuid to target percentage
        wallet_name: Optional wallet name
        dry_run: If True, only calculate rebalancing actions without executing
        rebalance_threshold: Minimum drift percentage to trigger rebalancing
        
    Returns:
        Dict containing rebalancing plan and results
    """
    try:
        # Get current portfolio
        portfolio_wrapped = get_portfolio_status.invoke({"wallet_name": wallet_name})
        if not portfolio_wrapped or (isinstance(portfolio_wrapped, dict) and not portfolio_wrapped.get("success", True)):
            return {"success": False, "error": "Failed to get portfolio status"}
        # Unwrap formatted response
        portfolio = None
        try:
            if isinstance(portfolio_wrapped, dict):
                data_block = portfolio_wrapped.get("data") or {}
                portfolio = data_block.get("portfolio")
        except Exception:
            portfolio = None
        if not isinstance(portfolio, dict):
            return {"success": False, "error": "Portfolio payload missing"}
        
        rebalance_plan = {
            "timestamp": datetime.now().isoformat(),
            "dry_run": dry_run,
            "current_allocations": portfolio["allocation"],
            "target_allocations": target_allocations,
            "actions": [],
            "total_trades": 0,
            "needs_rebalancing": False
        }
        
        # Calculate required actions
        for netuid, target_pct in target_allocations.items():
            current_pct = portfolio["allocation"].get(netuid, 0.0)
            drift = abs(current_pct - target_pct)
            
            if drift > rebalance_threshold:
                rebalance_plan["needs_rebalancing"] = True
                
                # Calculate required TAO amount
                target_tao = (target_pct / 100) * portfolio["total_balance"]
                current_tao = sum(pos["tao_value"] for pos in portfolio["positions"] if pos["netuid"] == netuid)
                tao_diff = target_tao - current_tao
                
                if tao_diff > 0.01:  # Need to add stake
                    action = {
                        "type": "add_stake",
                        "netuid": netuid,
                        "amount": f"{tao_diff:.6f}",
                        "current_pct": current_pct,
                        "target_pct": target_pct,
                        "drift": drift
                    }
                    rebalance_plan["actions"].append(action)
                    rebalance_plan["total_trades"] += 1
                
                elif tao_diff < -0.01:  # Need to remove stake
                    # Find alpha amount to remove
                    alpha_to_remove = 0.0
                    for pos in portfolio["positions"]:
                        if pos["netuid"] == netuid:
                            alpha_to_remove += pos["alpha_amount"]
                    
                    # Calculate proportional removal
                    removal_ratio = abs(tao_diff) / current_tao if current_tao > 0 else 0
                    alpha_amount = alpha_to_remove * removal_ratio
                    
                    action = {
                        "type": "remove_stake",
                        "netuid": netuid,
                        "amount": f"{alpha_amount:.6f}",
                        "current_pct": current_pct,
                        "target_pct": target_pct,
                        "drift": drift
                    }
                    rebalance_plan["actions"].append(action)
                    rebalance_plan["total_trades"] += 1
        
        # Execute rebalancing if not dry run
        if not dry_run and rebalance_plan["needs_rebalancing"]:
            execution_results = []
            for action in rebalance_plan["actions"]:
                try:
                    if action["type"] == "add_stake":
                        result = btcli_stake_add.invoke({
                            "netuid": action["netuid"],
                            "amount": action["amount"],
                            "wallet_name": wallet_name,
                            "auto_confirm": True
                        })
                        # Ledger entry
                        try:
                            price = None
                            try:
                                from tools.tools_subnet import fetch_subnets_live
                                rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
                                for r in rows:
                                    if int(r.get('netuid')) == int(action["netuid"]):
                                        price = float(r.get('price_tao_per_alpha', 0.0) or 0.0)
                                        break
                            except Exception:
                                price = None
                            from config.config import get_default_wallet_config
                            cfg = get_default_wallet_config()
                            amt = float(action.get("amount", 0.0) or 0.0)
                            _ = _db_record_ledger.invoke({
                                "wallet_name": wallet_name or cfg.get("default_wallet_name"),
                                "wallet_hotkey": cfg.get("default_wallet_hotkey"),
                                "netuid": int(action["netuid"]),
                                "action": "stake_add",
                                "tao_amount": amt,
                                "alpha_amount": None,
                                "price_tao_per_alpha": price,
                                "tx_id": (result.get("tx_id") if isinstance(result, dict) else None),
                                "notes": "auto_rebalance_portfolio",
                            }) if hasattr(_db_record_ledger, 'invoke') else _db_record_ledger(
                                wallet_name=wallet_name or cfg.get("default_wallet_name"),
                                wallet_hotkey=cfg.get("default_wallet_hotkey"),
                                netuid=int(action["netuid"]),
                                action="stake_add",
                                tao_amount=amt,
                                alpha_amount=None,
                                price_tao_per_alpha=price,
                                tx_id=(result.get("tx_id") if isinstance(result, dict) else None),
                                notes="auto_rebalance_portfolio",
                            )
                        except Exception:
                            pass
                    else:  # remove_stake
                        result = btcli_stake_remove.invoke({
                            "netuid": action["netuid"],
                            "amount": action["amount"],
                            "wallet_name": wallet_name,
                            "auto_confirm": True
                        })
                        # Ledger entry for removal (alpha-based)
                        try:
                            from config.config import get_default_wallet_config
                            cfg = get_default_wallet_config()
                            _ = _db_record_ledger.invoke({
                                "wallet_name": wallet_name or cfg.get("default_wallet_name"),
                                "wallet_hotkey": cfg.get("default_wallet_hotkey"),
                                "netuid": int(action["netuid"]),
                                "action": "stake_remove",
                                "tao_amount": None,
                                "alpha_amount": float(action.get("amount", 0.0) or 0.0),
                                "price_tao_per_alpha": None,
                                "tx_id": (result.get("tx_id") if isinstance(result, dict) else None),
                                "notes": "auto_rebalance_portfolio",
                            }) if hasattr(_db_record_ledger, 'invoke') else _db_record_ledger(
                                wallet_name=wallet_name or cfg.get("default_wallet_name"),
                                wallet_hotkey=cfg.get("default_wallet_hotkey"),
                                netuid=int(action["netuid"]),
                                action="stake_remove",
                                tao_amount=None,
                                alpha_amount=float(action.get("amount", 0.0) or 0.0),
                                price_tao_per_alpha=None,
                                tx_id=(result.get("tx_id") if isinstance(result, dict) else None),
                                notes="auto_rebalance_portfolio",
                            )
                        except Exception:
                            pass
                    execution_results.append({
                        "action": action,
                        "success": result.get("returncode") == 0,
                        "result": result
                    })
                except Exception as e:
                    execution_results.append({
                        "action": action,
                        "success": False,
                        "error": str(e)
                    })
            rebalance_plan["execution_results"] = execution_results
        
        return ResponseFormatter.format_stake_response(
            operation="auto_rebalance_portfolio",
            success=True,
            data=rebalance_plan,
            message=f"Rebalancing completed: {rebalance_plan['total_trades']} trades executed"
        ).to_dict()
        
    except Exception as e:
        stake_logger.error(f"Auto rebalancing failed: {str(e)}")
        return {"success": False, "error": str(e)}


def calculate_risk_metrics(portfolio: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate portfolio risk metrics"""
    try:
        risk_metrics = {
            "concentration_risk": 0.0,
            "exposure_ratio": 0.0,
            "cash_reserve_ratio": 0.0,
            "position_count": len(portfolio["positions"]),
            "largest_position_pct": 0.0,
            "risk_score": 0.0  # 0-100, lower is better
        }
        
        if portfolio["total_balance"] > 0:
            # Exposure ratio
            risk_metrics["exposure_ratio"] = portfolio["staked_amount"] / portfolio["total_balance"]
            
            # Cash reserve ratio
            risk_metrics["cash_reserve_ratio"] = portfolio["free_balance"] / portfolio["total_balance"]
            
            # Concentration risk (Herfindahl index)
            allocations = list(portfolio["allocation"].values())
            if allocations:
                risk_metrics["concentration_risk"] = sum((pct/100)**2 for pct in allocations)
                risk_metrics["largest_position_pct"] = max(allocations)
            
            # Risk score calculation
            risk_score = 0
            if risk_metrics["exposure_ratio"] > 0.8:
                risk_score += 30
            if risk_metrics["cash_reserve_ratio"] < 0.2:
                risk_score += 25
            if risk_metrics["concentration_risk"] > 0.5:
                risk_score += 25
            if risk_metrics["largest_position_pct"] > 30:
                risk_score += 20
            
            risk_metrics["risk_score"] = risk_score
        
        return risk_metrics
        
    except Exception:
        return {"error": "Failed to calculate risk metrics"}


def calculate_performance_metrics(portfolio: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate portfolio performance metrics"""
    try:
        # This would require historical data - placeholder for now
        performance = {
            "total_return_pct": 0.0,
            "daily_return_pct": 0.0,
            "volatility": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown_pct": 0.0,
            "win_rate": 0.0
        }
        
        # TODO: Implement with historical portfolio data
        return performance
        
    except Exception:
        return {"error": "Failed to calculate performance metrics"}


def generate_portfolio_recommendations(portfolio: Dict[str, Any]) -> List[str]:
    """Generate portfolio optimization recommendations"""
    recommendations = []
    
    try:
        risk_metrics = portfolio.get("risk_metrics", {})
        
        # Risk-based recommendations
        if risk_metrics.get("exposure_ratio", 0) > 0.8:
            recommendations.append("Consider reducing total exposure - currently above 80%")
        
        if risk_metrics.get("cash_reserve_ratio", 0) < 0.2:
            recommendations.append("Increase cash reserves - maintain at least 20% liquid")
        
        if risk_metrics.get("concentration_risk", 0) > 0.5:
            recommendations.append("Diversify holdings - portfolio is highly concentrated")
        
        if risk_metrics.get("largest_position_pct", 0) > 30:
            recommendations.append("Reduce largest position size - exceeds 30% allocation")
        
        # Position count recommendations
        if risk_metrics.get("position_count", 0) < 3:
            recommendations.append("Consider diversifying across more subnets")
        elif risk_metrics.get("position_count", 0) > 10:
            recommendations.append("Consider consolidating positions for easier management")
        
        if not recommendations:
            recommendations.append("Portfolio allocation looks well-balanced")
        
        return recommendations
        
    except Exception:
        return ["Unable to generate recommendations"]


def update_portfolio_tracking(batch_results: Dict[str, Any]) -> None:
    """Update portfolio tracking with batch operation results"""
    try:
        tracking_file = PORTFOLIO_DIR / "portfolio_tracking.json"
        
        # Load existing tracking data
        tracking_data = {"operations": [], "daily_stats": {}}
        if tracking_file.exists():
            with open(tracking_file, 'r') as f:
                tracking_data = json.load(f)
        
        # Add new operation
        tracking_data["operations"].append({
            "timestamp": datetime.now().isoformat(),
            "type": "batch_stake",
            "batch_id": batch_results["batch_id"],
            "total_operations": batch_results["total_operations"],
            "successful": batch_results["successful"],
            "failed": batch_results["failed"],
            "total_amount": batch_results["total_amount"]
        })
        
        # Update daily stats
        today = datetime.now().strftime("%Y-%m-%d")
        if today not in tracking_data["daily_stats"]:
            tracking_data["daily_stats"][today] = {"trades": 0, "volume": 0.0}
        
        tracking_data["daily_stats"][today]["trades"] += batch_results["total_operations"]
        tracking_data["daily_stats"][today]["volume"] += batch_results["total_amount"]
        
        # Save updated tracking
        with open(tracking_file, 'w') as f:
            json.dump(tracking_data, f, indent=2)
            
    except Exception as e:
        stake_logger.error(f"Failed to update portfolio tracking: {str(e)}")


def save_portfolio_snapshot(portfolio: Dict[str, Any]) -> None:
    """Save portfolio snapshot for historical tracking"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_file = PORTFOLIO_DIR / f"portfolio_snapshot_{timestamp}.json"
        
        with open(snapshot_file, 'w') as f:
            json.dump(portfolio, f, indent=2)
        
        # Optional: also write snapshot to shared DB if enabled
        try:
            if os.getenv("PORTFOLIO_DB_ENABLE", "1") in ("1","true","True"):
                from services.core.generic_db_service import get_generic_db_service
                db = get_generic_db_service()
                # Ensure table exists
                db.create_table(
                    table="portfolio_snapshots",
                    schema={
                        "ts": "TEXT",
                        "wallet_name": "TEXT",
                        "staked_amount": "REAL",
                        "free_balance": "REAL",
                        "total_balance": "REAL",
                        "positions_json": "TEXT"
                    },
                    primary_key=["ts","wallet_name"],
                    if_not_exists=True,
                )
                row = {
                    "ts": portfolio.get("timestamp"),
                    "wallet_name": portfolio.get("wallet_name", "default"),
                    "staked_amount": float(portfolio.get("staked_amount", 0.0)),
                    "free_balance": float(portfolio.get("free_balance", 0.0)),
                    "total_balance": float(portfolio.get("total_balance", 0.0)),
                    "positions_json": json.dumps(portfolio.get("positions", [])),
                }
                db.upsert_rows("portfolio_snapshots", [row], key_columns=["ts","wallet_name"])
        except Exception as e:
            stake_logger.warning(f"Portfolio DB write failed (non-fatal): {e}")

        # Cleanup old snapshots (keep last 100)
        snapshots = sorted(PORTFOLIO_DIR.glob("portfolio_snapshot_*.json"))
        if len(snapshots) > 100:
            for old_snapshot in snapshots[:-100]:
                old_snapshot.unlink()
                
    except Exception as e:
        stake_logger.error(f"Failed to save portfolio snapshot: {str(e)}")


def get_daily_trade_count() -> int:
    """Get number of trades executed today"""
    try:
        tracking_file = PORTFOLIO_DIR / "portfolio_tracking.json"
        if not tracking_file.exists():
            return 0
        
        with open(tracking_file, 'r') as f:
            tracking_data = json.load(f)
        
        today = datetime.now().strftime("%Y-%m-%d")
        return tracking_data.get("daily_stats", {}).get(today, {}).get("trades", 0)
        
    except Exception:
        return 0


@_lc_tool
@stake_logger_wrapper("get_risk_config")
def get_risk_config() -> Dict[str, Any]:
    """Get current risk management configuration"""
    try:
        return {
            "success": True,
            "risk_config": RISK_CONFIG,
            "active_profile": _ACTIVE_PROFILE,
            "available_profiles": list(_RISK_PROFILES.keys()),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("update_risk_config")
def update_risk_config(new_config: Dict[str, float]) -> Dict[str, Any]:
    """Update risk management configuration"""
    try:
        global RISK_CONFIG, _RISK_PROFILES
        # Update live config
        RISK_CONFIG.update(new_config)
        # Persist into the active profile
        _RISK_PROFILES[_ACTIVE_PROFILE] = dict(RISK_CONFIG)
        _save_risk_profiles(_RISK_PROFILES)
        return {
            "success": True,
            "updated_config": RISK_CONFIG,
            "active_profile": _ACTIVE_PROFILE,
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("list_risk_profiles")
def list_risk_profiles() -> Dict[str, Any]:
    """List available risk profiles and the active one"""
    try:
        return {
            "success": True,
            "active_profile": _ACTIVE_PROFILE,
            "profiles": {name: cfg for name, cfg in _RISK_PROFILES.items()}
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("save_risk_profile")
def save_risk_profile(name: str, config: Optional[Dict[str, Union[float, int]]] = None, make_active: bool = False) -> Dict[str, Any]:
    """Create or update a named risk profile. Optionally activate it."""
    try:
        global _RISK_PROFILES, _ACTIVE_PROFILE, RISK_CONFIG
        if not name or not isinstance(name, str):
            return {"success": False, "error": "Profile name is required"}
        base = dict(DEFAULT_RISK_CONFIG)
        if isinstance(config, dict):
            base.update({k: v for k, v in config.items() if k in DEFAULT_RISK_CONFIG})
        _RISK_PROFILES[name] = base
        _save_risk_profiles(_RISK_PROFILES)
        if make_active:
            _ACTIVE_PROFILE = name
            _set_active_profile_name(name)
            RISK_CONFIG = dict(_RISK_PROFILES[name])
        return {
            "success": True,
            "profile": name,
            "active_profile": _ACTIVE_PROFILE,
            "config": _RISK_PROFILES[name]
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("activate_risk_profile")
def activate_risk_profile(name: str) -> Dict[str, Any]:
    """Activate an existing risk profile by name."""
    try:
        global _RISK_PROFILES, _ACTIVE_PROFILE, RISK_CONFIG
        if name not in _RISK_PROFILES:
            return {"success": False, "error": f"Profile '{name}' not found"}
        _ACTIVE_PROFILE = name
        _set_active_profile_name(name)
        RISK_CONFIG = dict(_RISK_PROFILES[name])
        return {
            "success": True,
            "active_profile": _ACTIVE_PROFILE,
            "risk_config": RISK_CONFIG
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("delete_risk_profile")
def delete_risk_profile(name: str) -> Dict[str, Any]:
    """Delete a non-active risk profile."""
    try:
        global _RISK_PROFILES, _ACTIVE_PROFILE
        if name == _ACTIVE_PROFILE:
            return {"success": False, "error": "Cannot delete the active profile"}
        if name not in _RISK_PROFILES:
            return {"success": False, "error": f"Profile '{name}' not found"}
        del _RISK_PROFILES[name]
        _save_risk_profiles(_RISK_PROFILES)
        return {"success": True, "deleted": name}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_logger_wrapper("batch_stake_add")
def batch_stake_add(
    operations: List[Dict[str, Any]], 
    wallet_name: Optional[str] = None,
    validate_risk: bool = True,
    workflow_id: Optional[str] = None,
    orchestrator_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Add stake to multiple subnets in batch.
    
    Args:
        operations: List of dicts with 'netuid' and 'amount'
        wallet_name: Optional wallet name
        validate_risk: Whether to validate against risk limits
        
    Returns:
        Dict containing batch execution results
    """
    try:
        # Ensure we have a wallet name
        from config.config import get_default_wallet_config
        if not wallet_name:
            config = get_default_wallet_config()
            wallet_name = config.get("coldkey_wallet_name", "STSCryptoVid")
        
        # Add wallet_name to each operation if not present
        for op in operations:
            if "wallet_name" not in op:
                op["wallet_name"] = wallet_name
            if "wallet_hotkey" not in op:
                op["wallet_hotkey"] = "TestHotKey"  # Default hotkey

        try:
            stake_exec_logger.info(f"batch_stake_add: prepared {len(operations)} ops -> sample={operations[:3]}")
        except Exception:
            pass
        
        # Use the existing batch_stake_operations tool (invoke when available)
        try:
            inv = getattr(batch_stake_operations, 'invoke', None)
            if callable(inv):
                return inv({
                    "stake_operations": operations,
                    "validate_before_execution": validate_risk,
                    "workflow_id": workflow_id,
                    "orchestrator_context": orchestrator_context,
                })
        except Exception:
            pass
        # Fallback to direct call if not a LangChain tool
        return batch_stake_operations(
            stake_operations=operations,
            validate_before_execution=validate_risk,
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        )
        
    except Exception as e:
        stake_logger.error(f"Batch stake add failed: {str(e)}")
        return {"success": False, "error": str(e)}
