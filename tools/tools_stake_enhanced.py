"""
Enhanced staking tools with batch operations, risk management, and portfolio monitoring.
Provides advanced capabilities for the stake agent.
"""

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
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
from logs.logger import log_tool_call, log_stake_operation, stake_logger
from tools.response_formatter import ResponseFormatter

# Portfolio monitoring storage
PORTFOLIO_DIR = Path("data/portfolio")
PORTFOLIO_DIR.mkdir(exist_ok=True)

# Risk management configuration
RISK_CONFIG = {
    "max_position_size_pct": 20.0,  # Max 20% of portfolio in single subnet
    "max_total_exposure_pct": 80.0,  # Max 80% of wallet staked
    "min_cash_reserve_pct": 20.0,   # Keep 20% cash reserve
    "rebalance_threshold_pct": 5.0,  # Rebalance if allocation drifts >5%
    "stop_loss_pct": 15.0,          # Stop loss at 15% drawdown
    "max_daily_trades": 10,         # Limit daily trading activity
}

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
        
        # Validate batch size
        if len(stake_operations) > max_concurrent:
            return {
                "success": False, 
                "error": f"Batch size {len(stake_operations)} exceeds maximum {max_concurrent}"
            }
        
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
            risk_check = validate_batch_risk_limits(stake_operations)
            results["risk_checks"] = risk_check
            
            if not risk_check["passed"]:
                return {
                    "success": False,
                    "error": "Batch failed risk validation",
                    "risk_issues": risk_check["issues"],
                    "results": results
                }
        
        # Execute operations sequentially for safety
        for i, operation in enumerate(stake_operations):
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
                # Execute single stake operation using LangChain invoke
                exec_result = btcli_stake_add.invoke({
                    "netuid": operation["netuid"],
                    "amount": operation["amount"],
                    "wallet_name": operation.get("wallet_name"),
                    "wallet_hotkey": operation.get("wallet_hotkey"),
                    "auto_confirm": True
                })
                op_result["execution_result"] = exec_result
                op_result["success"] = exec_result.get("returncode") == 0
                
                if op_result["success"]:
                    results["successful"] += 1
                    results["total_amount"] += float(operation["amount"])
                else:
                    results["failed"] += 1
                    op_result["error"] = exec_result.get("stderr", "Unknown error")
                
            except Exception as e:
                op_result["error"] = str(e)
                results["failed"] += 1
            
            results["operations"].append(op_result)
            
            # Brief delay between operations for safety
            if i < len(stake_operations) - 1:
                time.sleep(1)
        
        # Update portfolio tracking
        update_portfolio_tracking(results)
        
        stake_logger.info(f"Batch operation completed: {results['successful']}/{results['total_operations']} successful")
        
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
                }
            },
            message=f"Batch completed: {results['successful']}/{results['total_operations']} operations successful",
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        ).to_dict()
        
    except Exception as e:
        stake_logger.error(f"Batch stake operation failed: {str(e)}")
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
        
        # Get current stakes using LangChain invoke
        stakes_result = btcli_stake_list.invoke({"wallet_name": wallet_name})
        if not stakes_result.get("success", True):
            return {"success": False, "error": "Failed to get stake list"}
        
        # Get wallet balance using LangChain invoke (now guaranteed to have wallet_name)
        balance_result = btcli_wallet_balance.invoke({"wallet_name": wallet_name})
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
        portfolio_result = get_portfolio_status.invoke({"wallet_name": wallet_name})
        if not portfolio_result["success"]:
            return {"success": False, "error": "Failed to get portfolio status"}
        
        portfolio = portfolio_result["portfolio"]
        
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
                    else:  # remove_stake
                        result = btcli_stake_remove.invoke({
                            "netuid": action["netuid"],
                            "amount": action["amount"],
                            "wallet_name": wallet_name,
                            "auto_confirm": True
                        })
                    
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
    return {"success": True, "risk_config": RISK_CONFIG}


@_lc_tool
@stake_logger_wrapper("update_risk_config")
def update_risk_config(new_config: Dict[str, float]) -> Dict[str, Any]:
    """Update risk management configuration"""
    try:
        global RISK_CONFIG
        RISK_CONFIG.update(new_config)
        
        # Save to file for persistence
        config_file = PORTFOLIO_DIR / "risk_config.json"
        with open(config_file, 'w') as f:
            json.dump(RISK_CONFIG, f, indent=2)
        
        return {"success": True, "updated_config": RISK_CONFIG}
        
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
        
        # Use the existing batch_stake_operations function
        return batch_stake_operations(
            stake_operations=operations,
            validate_before_execution=validate_risk,
            workflow_id=workflow_id,
            orchestrator_context=orchestrator_context
        )
        
    except Exception as e:
        stake_logger.error(f"Batch stake add failed: {str(e)}")
        return {"success": False, "error": str(e)}
