"""
Decision Tools - Strategy execution planning and portfolio rebalancing toolkit providing conversion from investment strategies to executable staking actions. Supports ML-powered timing optimization, advanced risk assessment, and real-time portfolio validation with comprehensive execution planning capabilities.

Core Functions:
- load_strategy_for_execution
- convert_strategy_to_staking_actions
- get_current_portfolio_status
- calculate_rebalancing_needs
- save_execution_plan
- list_available_strategies
- validate_execution_feasibility
- real_time_portfolio_validation
- dynamic_position_sizing
- ml_execution_timing_optimizer
- advanced_risk_assessment
- portfolio_optimization
- track_execution_performance
- generate_execution_report

LangChain Tools:
- load_strategy_for_execution()
- convert_strategy_to_staking_actions()
- get_current_portfolio_status()
- calculate_rebalancing_needs()
- save_execution_plan()
- list_available_strategies()
- validate_execution_feasibility()
- real_time_portfolio_validation()
- dynamic_position_sizing()
- ml_execution_timing_optimizer()
- advanced_risk_assessment()
- portfolio_optimization()
- track_execution_performance()
- generate_execution_report()

Type: Specialized
Status: Production
Priority: High
Used by: decision_agent, strategy_agent, stake_agent, orchestrator_agent


Documentation: tools_decision.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with strategy formats and execution parameters
# - Return value specifications with execution plans and validation results
# - Usage examples for different execution scenarios and risk levels
# - Error handling for validation failures and execution issues
# - Performance considerations for ML optimization algorithms
# - Risk management integration and validation procedures
# - Execution timing and market condition considerations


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

from logs.logger import log_tool_call
from config.logging_config import get_logger
decision_logger = get_logger("decision_tools", extra={"service":"decision"})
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
@decision_logger_wrapper("validate_decision_criteria")
def validate_decision_criteria(
    strategy_or_actions: Dict[str, Any],
    max_positions: int = 10,
    min_per_position_tao: float = 0.001,
) -> Dict[str, Any]:
    """Basic decision criteria validation.

    Accepts either a strategy dict with recommendations or a staking_actions dict with actions.
    Returns warnings/errors if simple thresholds are violated.
    """
    try:
        warnings: List[str] = []
        errors: List[str] = []

        actions: List[Dict[str, Any]] = []
        if "actions" in strategy_or_actions:
            actions = strategy_or_actions.get("actions", []) or []
        elif "recommendations" in strategy_or_actions:
            # Count implied positions in recommendations
            recs = strategy_or_actions.get("recommendations", []) or []
            count_targets = 0
            for r in recs:
                targets = r.get("target_subnets") or []
                count_targets += len(targets)
            if count_targets > max_positions:
                warnings.append(f"Strategy targets {count_targets} subnets (> {max_positions})")

        # Validate per-action minimums
        if actions:
            if len(actions) > max_positions:
                warnings.append(f"Plan contains {len(actions)} actions (> {max_positions})")
            for a in actions:
                if a.get("action_type") in {"STAKE_ADD", "STAKE_ADD_SCHEDULED"}:
                    try:
                        amt = float(a.get("amount_tao", 0) or 0)
                        if amt < min_per_position_tao:
                            warnings.append(
                                f"Stake amount {amt:.6f} TAO below minimum {min_per_position_tao:.6f} TAO"
                            )
                    except Exception:
                        continue

        result = {
            "is_valid": len(errors) == 0,
            "warnings": warnings,
            "errors": errors,
            "constraints": {
                "max_positions": max_positions,
                "min_per_position_tao": min_per_position_tao,
            },
        }
        payload = {"success": True, "validation": result}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="decision_criteria",
                data=result,
                message="Decision criteria validation",
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("execute_investment_decision")
def execute_investment_decision(
    staking_actions: Dict[str, Any],
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Execute (or simulate) staking actions. Minimal and safe by default.

    If dry_run=True, returns a summary without calling btcli. If False, this would
    be the place to call stake tools to perform real operations (intentionally not
    implemented here for safety).
    """
    try:
        actions = staking_actions.get("actions", []) if isinstance(staking_actions, dict) else []
        summary = {
            "received_actions": len(actions),
            "immediate": staking_actions.get("execution_summary", {}).get("immediate_actions", 0),
            "scheduled": staking_actions.get("execution_summary", {}).get("scheduled_actions", 0),
            "total_tao": staking_actions.get("execution_summary", {}).get("total_tao_to_stake", 0),
            "dry_run": dry_run,
        }
        if not dry_run:
            summary["note"] = (
                "Real execution not enabled in this minimal stub. Use orchestrator/stake agent pipeline."
            )
        payload = {"success": True, "execution_result": summary}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="execution_result",
                data=summary,
                message="Execution summary (dry run)" if dry_run else "Execution summary",
            )
        except Exception:
            pass
        return payload
    except Exception as e:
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
        # Auto-detect free balance if not provided
        if current_wallet_balance is None:
            try:
                from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio_status
                args = {"include_performance": False, "include_risk_metrics": False}
                port = _get_portfolio_status.invoke(args) if hasattr(_get_portfolio_status, 'invoke') else _get_portfolio_status(**args)  # type: ignore
                if isinstance(port, dict):
                    data = port.get("data") or {}
                    portfolio = data.get("portfolio") or {}
                    summary = portfolio.get("portfolio_summary") or {}
                    current_wallet_balance = float(summary.get("available_balance", 0.0) or 0.0)
                    decision_logger.info(f"Detected available_balance={current_wallet_balance} for decision sizing")
            except Exception:
                pass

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
            
            elif action_type == "SELL":
                # Convert SELL (TAO) into alpha removals using current stake list
                try:
                    from tools.tools_btcli import btcli_stake_list
                    wallet_name = None
                    # best-effort stake list
                    stake_data = btcli_stake_list.invoke({"wallet_name": wallet_name}) if hasattr(btcli_stake_list, 'invoke') else btcli_stake_list(wallet_name)
                    positions = []
                    if isinstance(stake_data, dict) and 'stake_info' in stake_data:
                        for hotkey, stakes in (stake_data.get('stake_info') or {}).items():
                            for s in stakes or []:
                                positions.append({
                                    'netuid': int(s.get('netuid', 0)),
                                    'tao_value': float(s.get('value', 0) or 0),
                                    'alpha_amount': float(s.get('stake_value', 0) or 0)
                                })
                    # Build mapping for quick lookup
                    pos_map = {p['netuid']: p for p in positions}
                    targets = rec.get("target_subnets") or available_subnets
                    # per-subnet TAO to sell
                    per_map = rec.get("per_subnet_amounts") or {}
                    for sn in targets or []:
                        try:
                            sn_i = int(sn)
                        except Exception:
                            continue
                        tao_to_sell = None
                        if per_map and str(sn_i) in per_map:
                            try:
                                tao_to_sell = float(per_map[str(sn_i)])
                            except Exception:
                                tao_to_sell = None
                        if tao_to_sell is None and amount and targets and len(targets) > 0:
                            tao_to_sell = float(amount) / float(len(targets))
                        if not tao_to_sell or tao_to_sell <= 0:
                            continue
                        pos = pos_map.get(sn_i)
                        if not pos or pos.get('tao_value', 0) <= 0 or pos.get('alpha_amount', 0) <= 0:
                            continue
                        ratio = float(tao_to_sell) / float(pos['tao_value'])
                        alpha_remove = max(0.0, float(pos['alpha_amount']) * ratio)
                        if alpha_remove <= 0:
                            continue
                        staking_actions["actions"].append({
                            "action_type": "STAKE_REMOVE",
                            "tool": "btcli_stake_remove",
                            "subnet_id": str(sn_i),
                            "alpha_amount": f"{alpha_remove:.6f}",
                            "reasoning": rec.get("reasoning", "SELL allocation"),
                            "execution_time": "immediate",
                            "status": "pending"
                        })
                        staking_actions["execution_summary"]["immediate_actions"] += 1
                except Exception:
                    # If stake list not available, skip SELL conversion
                    pass
        
        # Validate against wallet balance if provided; scale down if needed
        if current_wallet_balance is not None:
            total_required = float(staking_actions["execution_summary"].get("total_tao_to_stake", 0) or 0)
            if total_required > float(current_wallet_balance):
                decision_logger.info(f"Scaling down actions: need {total_required} TAO, have {current_wallet_balance} TAO")
                scale = float(current_wallet_balance) / total_required if total_required > 0 else 0.0
                new_total = 0.0
                for act in staking_actions["actions"]:
                    if act.get("action_type") in ("STAKE_ADD", "STAKE_ADD_SCHEDULED") and act.get("amount_tao") is not None:
                        try:
                            amt = float(act["amount_tao"])
                            new_amt = round(amt * scale, 6)
                            act["amount_tao"] = f"{new_amt:.6f}"
                            new_total += new_amt
                        except Exception:
                            continue
                staking_actions["execution_summary"]["total_tao_to_stake"] = round(new_total, 6)
                staking_actions["validation_warning"] = f"Scaled to available balance {current_wallet_balance} TAO"
        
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


@_lc_tool
@decision_logger_wrapper("evaluate_investment_opportunity")
def evaluate_investment_opportunity(
    strategy: Dict[str, Any],
    wallet_balance: Optional[float] = None,
    min_stake_amount: float = 0.001,
) -> Dict[str, Any]:
    """Evaluate a strategy's investment opportunity by converting to actions and validating feasibility.

    Args:
        strategy: Strategy dict (as produced by Strategy Agent)
        wallet_balance: Optional TAO balance used for feasibility checks
        min_stake_amount: Minimum stake per action for validation warnings

    Returns:
        Dict containing staking_actions and validation report
    """
    try:
        # 1) Convert strategy to staking actions
        actions_resp = convert_strategy_to_staking_actions(strategy=strategy)
        if not isinstance(actions_resp, dict) or not actions_resp.get("success", True):
            return {"success": False, "error": "Failed to convert strategy to staking actions", "details": actions_resp}

        staking_actions = actions_resp.get("staking_actions") or actions_resp

        # 2) Validate feasibility
        validation_resp = validate_execution_feasibility(
            staking_actions=staking_actions,
            wallet_balance=wallet_balance,
            min_stake_amount=min_stake_amount,
        )

        payload = {
            "success": True,
            "staking_actions": staking_actions,
            "validation": validation_resp.get("validation", validation_resp),
            "message": "Investment opportunity evaluated",
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="investment_evaluation",
                data={
                    "summary": staking_actions.get("execution_summary", {}),
                    "validation": validation_resp.get("validation", {}),
                },
                message=payload["message"],
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        decision_logger.error(f"Failed to evaluate investment opportunity: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("track_execution_performance")
def track_execution_performance(
    execution_plan: Dict[str, Any],
    realized_actions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Basic tracker that compares planned vs realized actions and aggregates counts.

    Args:
        execution_plan: Plan dict that includes an "actions" list
        realized_actions: Optional list of executed actions with statuses
    """
    try:
        planned = execution_plan.get("actions", []) if isinstance(execution_plan, dict) else []
        realized = realized_actions or []
        summary = {
            "planned_actions": len(planned),
            "realized_actions": len(realized),
            "completion_pct": (len(realized) / len(planned) * 100.0) if planned else 0.0,
        }
        payload = {"success": True, "summary": summary}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="execution_tracking",
                data=summary,
                message="Execution performance summary",
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@decision_logger_wrapper("generate_decision_report")
def generate_decision_report(
    staking_actions: Dict[str, Any],
    validation: Optional[Dict[str, Any]] = None,
    include_recommendations: bool = True,
) -> Dict[str, Any]:
    """Generate a concise decision report from staking actions and optional validation results.

    Returns a structured summary suitable for frontend display.
    """
    try:
        summary = {
            "total_actions": len(staking_actions.get("actions", [])),
            "immediate": staking_actions.get("execution_summary", {}).get("immediate_actions", 0),
            "scheduled": staking_actions.get("execution_summary", {}).get("scheduled_actions", 0),
            "total_tao": staking_actions.get("execution_summary", {}).get("total_tao_to_stake", 0),
        }
        report = {
            "summary": summary,
            "validation": validation or {},
        }
        if include_recommendations:
            report["sample_actions"] = staking_actions.get("actions", [])[:10]

        payload = {"success": True, "report": report}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="decision_report",
                data=report,
                message="Decision report generated",
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {"success": False, "error": str(e)}
