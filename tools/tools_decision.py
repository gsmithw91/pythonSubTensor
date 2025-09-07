"""
Decision-making tools for converting investment strategies into executable staking actions.
Bridges Strategy Agent outputs with Stake Agent execution.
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
from langchain_core.tools import tool as _lc_tool

from logs.logger import log_tool_call, decision_logger
from tools.response_formatter import ResponseFormatter

# Decision storage directory
DECISION_DIR = Path("data/decisions")
DECISION_DIR.mkdir(exist_ok=True)


def decision_logger_wrapper(func_name: str):
    """Decorator for logging decision operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            decision_logger.info(f"Starting decision operation: {func_name}")
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                decision_logger.info(f"Decision operation completed: {func_name} - {duration:.2f}s")
                return result
            except Exception as e:
                decision_logger.error(f"Decision operation failed: {func_name} - {str(e)}")
                raise
        return wrapper
    return decorator


@_lc_tool
@decision_logger_wrapper("load_strategy_for_execution")
def load_strategy_for_execution(strategy_file_path: str) -> Dict[str, Any]:
    """
    Load a strategy file and prepare it for execution planning.
    
    Args:
        strategy_file_path: Path to the strategy JSON file
        
    Returns:
        Dictionary containing loaded strategy with execution metadata
    """
    try:
        if not Path(strategy_file_path).exists():
            return {"success": False, "error": f"Strategy file not found: {strategy_file_path}"}
        
        with open(strategy_file_path, 'r') as f:
            strategy = json.load(f)
        
        # Add execution metadata
        execution_plan = {
            "strategy": strategy,
            "loaded_at": datetime.now().isoformat(),
            "execution_status": "pending",
            "total_recommendations": len(strategy.get("recommendations", [])),
            "total_investment": strategy.get("investment_amount", 0),
            "ready_for_execution": True
        }
        
        decision_logger.info(f"Strategy loaded for execution: {strategy.get('strategy_id', 'unknown')} with {len(strategy.get('recommendations', []))} recommendations")
        formatted_plan = ResponseFormatter.format_execution_plan(execution_plan)
        resp = ResponseFormatter.format_decision_response(
            operation="create_execution_plan",
            success=True,
            data=formatted_plan,
            message=f"Execution plan created: {len(execution_plan.get('actions', []))} actions for {execution_plan.get('total_investment', 0):.2f} TAO"
        ).to_dict()
        try:
            resp["frontend"] = ResponseFormatter.frontend_payload(
                output_type="decision_plan",
                data={
                    "decision_id": execution_plan.get("decision_id"),
                    "strategy_id": execution_plan.get("strategy", {}).get("strategy_id"),
                    "summary": {
                        "total_recommendations": execution_plan.get("total_recommendations"),
                        "total_investment": execution_plan.get("total_investment")
                    },
                    "actions": execution_plan.get("actions", [])[:50]
                },
                message="Execution plan created"
            )
        except Exception:
            pass
        return resp
        
    except Exception as e:
        decision_logger.error(f"Failed to load strategy for execution: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("convert_strategy_to_staking_actions")
def convert_strategy_to_staking_actions(
    strategy: Dict[str, Any],
    available_subnets: List[int] = [82, 94],
    current_wallet_balance: Optional[float] = None,
    diversification_mode: str = "equal_weight"
) -> Dict[str, Any]:
    """
    Convert strategy recommendations into specific staking actions.
    
    Args:
        strategy: Strategy dictionary from Strategy Agent
        available_subnets: List of subnet IDs to stake on
        current_wallet_balance: Current TAO balance (for validation)
        diversification_mode: How to distribute across subnets (equal_weight, weighted, single)
        
    Returns:
        Dictionary containing executable staking actions
    """
    try:
        staking_actions = {
            "decision_id": f"decision_{int(time.time())}",
            "strategy_id": strategy.get("strategy_id", "unknown"),
            "created_at": datetime.now().isoformat(),
            "total_investment": strategy.get("investment_amount", 0),
            "actions": [],
            "execution_summary": {
                "immediate_actions": 0,
                "scheduled_actions": 0,
                "total_tao_to_stake": 0
            }
        }
        
        recommendations = strategy.get("recommendations", [])

        # If strategy already contains an explicit allocation map, prefer those targets
        if (not available_subnets) and isinstance(strategy.get("allocation"), dict) and strategy["allocation"]:
            try:
                available_subnets = [int(k) for k in strategy["allocation"].keys()]
            except Exception:
                pass
        
        for rec in recommendations:
            action_type = rec.get("action", "").upper()
            allocation = rec.get("allocation", 0)
            amount = rec.get("amount", 0)
            
            # Normalize strategy-specific staking actions to BUY semantics
            if action_type.startswith("STAKE_"):
                # Derive target subnets and amounts
                targets = rec.get("target_subnets") or available_subnets
                amount = rec.get("amount") or rec.get("total_amount") or 0
                per = rec.get("per_subnet_amount") or (amount / max(len(targets), 1) if amount else 0)
                # Generate immediate stake actions
                if targets and per:
                    for subnet_id in targets:
                        staking_actions["actions"].append({
                            "action_type": "STAKE_ADD",
                            "tool": "btcli_stake_add",
                            "subnet_id": str(subnet_id),
                            "amount_tao": f"{float(per):.6f}",
                            "reasoning": rec.get("reasoning", "Stake allocation"),
                            "execution_time": "immediate",
                            "status": "pending",
                        })
                        staking_actions["execution_summary"]["immediate_actions"] += 1
                        staking_actions["execution_summary"]["total_tao_to_stake"] += float(per)
                continue

            if action_type == "BUY":
                # Respect explicit per-subnet amounts if provided
                per_map = rec.get("per_subnet_amounts") or {}
                if per_map:
                    for sn_str, amt in per_map.items():
                        try:
                            subnet_id = int(sn_str)
                            amt_f = float(amt)
                        except Exception:
                            continue
                        action = {
                            "action_type": "STAKE_ADD",
                            "tool": "btcli_stake_add",
                            "subnet_id": str(subnet_id),
                            "amount_tao": f"{amt_f:.6f}",
                            "reasoning": rec.get("reasoning", "BUY allocation"),
                            "execution_time": "immediate",
                            "status": "pending",
                        }
                        # Optional triggers
                        sl = rec.get("stop_loss_pct", {}).get(str(subnet_id)) if isinstance(rec.get("stop_loss_pct"), dict) else None
                        if sl is not None:
                            action["stop_loss_pct"] = sl
                        staking_actions["actions"].append(action)
                        staking_actions["execution_summary"]["immediate_actions"] += 1
                        staking_actions["execution_summary"]["total_tao_to_stake"] += amt_f
                    continue
                # Convert BUY recommendation to immediate staking actions
                stake_actions = _create_buy_staking_actions(
                    amount, available_subnets, diversification_mode, rec
                )
                staking_actions["actions"].extend(stake_actions)
                staking_actions["execution_summary"]["immediate_actions"] += len(stake_actions)
                staking_actions["execution_summary"]["total_tao_to_stake"] += amount
                
            elif action_type == "DCA":
                # Convert DCA to scheduled staking actions
                dca_actions = _create_dca_staking_actions(
                    amount, available_subnets, diversification_mode, rec
                )
                staking_actions["actions"].extend(dca_actions)
                staking_actions["execution_summary"]["scheduled_actions"] += len(dca_actions)
                staking_actions["execution_summary"]["total_tao_to_stake"] += amount
                
            elif action_type == "HOLD_CASH":
                # Create cash reserve tracking
                cash_action = {
                    "action_type": "RESERVE_CASH",
                    "amount_tao": amount,
                    "reasoning": rec.get("reasoning", "Cash reserve"),
                    "execution_time": "immediate",
                    "status": "pending"
                }
                staking_actions["actions"].append(cash_action)
        
        # Validate against wallet balance if provided
        if current_wallet_balance is not None:
            total_required = staking_actions["execution_summary"]["total_tao_to_stake"]
            if total_required > current_wallet_balance:
                staking_actions["validation_warning"] = f"Strategy requires {total_required} TAO but wallet has {current_wallet_balance} TAO"
        
        decision_logger.info(f"Converted strategy to {len(staking_actions['actions'])} staking actions")
        payload = {"success": True, "staking_actions": staking_actions}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="decision_plan",
                data={
                    "decision_id": staking_actions["decision_id"],
                    "strategy_id": staking_actions["strategy_id"],
                    "summary": staking_actions["execution_summary"],
                    "actions": staking_actions["actions"][:50]
                },
                message="Decision plan ready"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to convert strategy to staking actions: {str(e)}")
        return {"success": False, "error": str(e)}


def _create_buy_staking_actions(amount: float, subnets: List[int], mode: str, recommendation: Dict) -> List[Dict]:
    """Create immediate staking actions for BUY recommendations"""
    actions = []
    
    if mode == "equal_weight":
        amount_per_subnet = amount / len(subnets)
        for subnet_id in subnets:
            action = {
                "action_type": "STAKE_ADD",
                "tool": "btcli_stake_add",
                "subnet_id": str(subnet_id),
                "amount_tao": f"{amount_per_subnet:.6f}",
                "reasoning": f"Equal weight distribution: {recommendation.get('reasoning', 'BUY strategy')}",
                "execution_time": "immediate",
                "status": "pending",
                "target_price": recommendation.get("target_price"),
                "stop_loss": recommendation.get("stop_loss")
            }
            actions.append(action)
    
    elif mode == "single":
        # Stake all on primary subnet (first in list)
        action = {
            "action_type": "STAKE_ADD",
            "tool": "btcli_stake_add",
            "subnet_id": str(subnets[0]),
            "amount_tao": f"{amount:.6f}",
            "reasoning": f"Single subnet focus: {recommendation.get('reasoning', 'BUY strategy')}",
            "execution_time": "immediate",
            "status": "pending",
            "target_price": recommendation.get("target_price"),
            "stop_loss": recommendation.get("stop_loss")
        }
        actions.append(action)
    
    return actions


def _create_dca_staking_actions(amount: float, subnets: List[int], mode: str, recommendation: Dict) -> List[Dict]:
    """Create scheduled staking actions for DCA recommendations"""
    actions = []
    
    frequency = recommendation.get("frequency", "weekly")
    duration = recommendation.get("duration", "12_weeks")
    
    # Parse duration
    if "_" in duration:
        num_periods = int(duration.split("_")[0])
    else:
        num_periods = 12  # default
    
    amount_per_period = amount / num_periods
    
    # Calculate schedule
    for period in range(num_periods):
        if frequency == "weekly":
            execution_date = datetime.now() + timedelta(weeks=period)
        elif frequency == "daily":
            execution_date = datetime.now() + timedelta(days=period)
        else:  # monthly
            execution_date = datetime.now() + timedelta(days=period * 30)
        
        if mode == "equal_weight":
            amount_per_subnet = amount_per_period / len(subnets)
            for subnet_id in subnets:
                action = {
                    "action_type": "STAKE_ADD_SCHEDULED",
                    "tool": "btcli_stake_add",
                    "subnet_id": str(subnet_id),
                    "amount_tao": f"{amount_per_subnet:.6f}",
                    "reasoning": f"DCA period {period + 1}/{num_periods}: {recommendation.get('reasoning', 'DCA strategy')}",
                    "execution_time": execution_date.isoformat(),
                    "status": "scheduled",
                    "dca_period": period + 1,
                    "total_periods": num_periods
                }
                actions.append(action)
    
    return actions


@_lc_tool
@decision_logger_wrapper("get_current_portfolio_status")
def get_current_portfolio_status() -> Dict[str, Any]:
    """
    Get current staking portfolio status by calling stake list tools.
    This would integrate with the Stake Agent's btcli_stake_list functionality.
    
    Returns:
        Dictionary containing current portfolio status
    """
    try:
        # This is a placeholder - in real implementation, this would call
        # the Stake Agent's btcli_stake_list tool to get current positions
        portfolio_status = {
            "timestamp": datetime.now().isoformat(),
            "total_staked_tao": 0.0,
            "positions": [],
            "available_balance": 0.0,
            "subnet_allocations": {},
            "status": "placeholder_implementation"
        }
        
        # TODO: Integrate with actual Stake Agent tools
        decision_logger.info("Portfolio status retrieved (placeholder implementation)")
        payload = {"success": True, "portfolio": portfolio_status}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="portfolio_status",
                data=portfolio_status,
                message="Current portfolio status"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to get portfolio status: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("calculate_rebalancing_needs")
def calculate_rebalancing_needs(
    target_strategy: Dict[str, Any],
    current_portfolio: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Calculate what rebalancing actions are needed to align current portfolio with target strategy.
    
    Args:
        target_strategy: Target strategy from Strategy Agent
        current_portfolio: Current portfolio status
        
    Returns:
        Dictionary containing rebalancing actions needed
    """
    try:
        rebalancing_plan = {
            "rebalance_id": f"rebalance_{int(time.time())}",
            "created_at": datetime.now().isoformat(),
            "target_strategy_id": target_strategy.get("strategy_id", "unknown"),
            "actions_needed": [],
            "summary": {
                "stakes_to_add": 0,
                "stakes_to_remove": 0,
                "stakes_to_move": 0,
                "net_tao_change": 0
            }
        }
        
        # Calculate target allocations
        target_investment = target_strategy.get("investment_amount", 0)
        current_total = current_portfolio.get("total_staked_tao", 0)
        
        # Simple rebalancing logic (can be enhanced)
        if target_investment > current_total:
            additional_needed = target_investment - current_total
            rebalancing_plan["actions_needed"].append({
                "action": "ADD_STAKE",
                "amount_tao": additional_needed,
                "reasoning": f"Increase total stake from {current_total} to {target_investment} TAO"
            })
            rebalancing_plan["summary"]["stakes_to_add"] = 1
            rebalancing_plan["summary"]["net_tao_change"] = additional_needed
        
        elif target_investment < current_total:
            excess_amount = current_total - target_investment
            rebalancing_plan["actions_needed"].append({
                "action": "REMOVE_STAKE",
                "amount_tao": excess_amount,
                "reasoning": f"Reduce total stake from {current_total} to {target_investment} TAO"
            })
            rebalancing_plan["summary"]["stakes_to_remove"] = 1
            rebalancing_plan["summary"]["net_tao_change"] = -excess_amount
        
        decision_logger.info(f"Rebalancing plan created with {len(rebalancing_plan['actions_needed'])} actions")
        payload = {"success": True, "rebalancing_plan": rebalancing_plan}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="rebalancing_plan",
                data=rebalancing_plan,
                message="Rebalancing plan"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to calculate rebalancing needs: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("save_execution_plan")
def save_execution_plan(execution_plan: Dict[str, Any], filename: Optional[str] = None) -> Dict[str, Any]:
    """
    Save execution plan to JSON file for tracking and audit.
    
    Args:
        execution_plan: Execution plan dictionary
        filename: Optional custom filename
        
    Returns:
        Dictionary with save status and file path
    """
    try:
        if not filename:
            decision_id = execution_plan.get("decision_id", f"decision_{int(time.time())}")
            filename = f"{decision_id}.json"
        
        file_path = DECISION_DIR / filename
        
        with open(file_path, 'w') as f:
            json.dump(execution_plan, f, indent=2, default=str)
        
        decision_logger.info(f"Execution plan saved: {file_path}")
        payload = {"success": True, "file_path": str(file_path), "decision_id": execution_plan.get("decision_id")}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="decision_saved",
                data={"file": str(file_path)},
                message="Execution plan saved"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to save execution plan: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("list_available_strategies")
def list_available_strategies() -> Dict[str, Any]:
    """
    List all available strategies for execution.
    
    Returns:
        Dictionary containing available strategies
    """
    try:
        strategies_dir = Path("data/strategies")
        if not strategies_dir.exists():
            return {"success": False, "error": "Strategies directory not found"}
        
        strategies = []
        
        for strategy_file in strategies_dir.glob("*.json"):
            try:
                with open(strategy_file, 'r') as f:
                    strategy = json.load(f)
                
                strategies.append({
                    "file_path": str(strategy_file),
                    "strategy_id": strategy.get("strategy_id", "unknown"),
                    "strategy_type": strategy.get("strategy_type", "unknown"),
                    "created_at": strategy.get("created_at", "unknown"),
                    "investment_amount": strategy.get("investment_amount", 0),
                    "recommendations_count": len(strategy.get("recommendations", [])),
                    "file_size_kb": strategy_file.stat().st_size / 1024
                })
            except Exception as e:
                decision_logger.warning(f"Could not read strategy file {strategy_file}: {str(e)}")
        
        # Sort by creation time (newest first)
        strategies.sort(key=lambda x: x["created_at"], reverse=True)
        
        decision_logger.info(f"Found {len(strategies)} available strategies")
        payload = {"success": True, "strategies": strategies, "count": len(strategies)}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_list",
                data={"strategies": strategies},
                message=f"Found {len(strategies)} strategies"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to list strategies: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("validate_execution_feasibility")
def validate_execution_feasibility(
    staking_actions: Dict[str, Any],
    wallet_balance: Optional[float] = None,
    min_stake_amount: float = 0.001
) -> Dict[str, Any]:
    """
    Validate if the execution plan is feasible given current constraints.
    
    Args:
        staking_actions: Staking actions plan
        wallet_balance: Current wallet balance in TAO
        min_stake_amount: Minimum stake amount per transaction
        
    Returns:
        Dictionary containing validation results
    """
    try:
        validation = {
            "validation_id": f"validation_{int(time.time())}",
            "timestamp": datetime.now().isoformat(),
            "is_feasible": True,
            "warnings": [],
            "errors": [],
            "recommendations": []
        }
        
        total_required = staking_actions.get("execution_summary", {}).get("total_tao_to_stake", 0)
        
        # Balance validation
        if wallet_balance is not None:
            if total_required > wallet_balance:
                validation["is_feasible"] = False
                validation["errors"].append(f"Insufficient balance: need {total_required} TAO, have {wallet_balance} TAO")
            elif total_required > wallet_balance * 0.9:
                validation["warnings"].append(f"Using {(total_required/wallet_balance)*100:.1f}% of available balance")
        
        # Minimum stake validation
        actions = staking_actions.get("actions", [])
        for action in actions:
            if action.get("action_type") in ["STAKE_ADD", "STAKE_ADD_SCHEDULED"]:
                amount = float(action.get("amount_tao", 0))
                if amount < min_stake_amount:
                    validation["warnings"].append(f"Stake amount {amount} TAO is below minimum {min_stake_amount} TAO")
        
        # Timing validation
        immediate_actions = len([a for a in actions if a.get("execution_time") == "immediate"])
        if immediate_actions > 10:
            validation["warnings"].append(f"Large number of immediate actions ({immediate_actions}) may cause rate limiting")
        
        if not validation["errors"]:
            validation["recommendations"].append("Execution plan is feasible and ready for implementation")
        
        decision_logger.info(f"Validation completed: feasible={validation['is_feasible']}, {len(validation['warnings'])} warnings, {len(validation['errors'])} errors")
        payload = {"success": True, "validation": validation}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="execution_validation",
                data=validation,
                message="Execution feasibility"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        decision_logger.error(f"Failed to validate execution feasibility: {str(e)}")
        return {"success": False, "error": str(e)}
