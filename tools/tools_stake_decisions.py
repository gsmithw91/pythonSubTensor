"""
Stake decision loading and execution tools for the Stake Agent.
Enables Stake Agent to consume Decision Agent outputs and execute staking actions.
"""

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
from functools import wraps

from langchain_core.tools import tool as _lc_tool

from config.logging_config import get_logger
decision_logger = get_logger("stake_decisions_tools", extra={"service":"decision"})


def stake_decision_logger_wrapper(func_name: str):
    """Decorator for logging stake decision operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            decision_logger.info(f"Starting stake decision operation: {func_name}")
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                decision_logger.info(f"Stake decision operation completed: {func_name} - {duration:.2f}s")
                return result
            except Exception as e:
                decision_logger.error(f"Stake decision operation failed: {func_name} - {str(e)}")
                raise
        return wrapper
    return decorator


@_lc_tool
@stake_decision_logger_wrapper("list_pending_stake_decisions")
def list_pending_stake_decisions() -> Dict[str, Any]:
    """
    List all pending stake decisions from the Decision Agent.
    
    Returns:
        Dictionary containing available decision files for execution
    """
    try:
        decisions_dir = Path("data/decisions")
        if not decisions_dir.exists():
            return {"success": False, "error": "Decisions directory not found"}
        
        pending_decisions = []
        
        for decision_file in decisions_dir.glob("*.json"):
            try:
                with open(decision_file, 'r') as f:
                    decision = json.load(f)
                
                # Check if decision has pending actions
                actions = decision.get("actions", [])
                pending_actions = [a for a in actions if a.get("status") == "pending"]
                immediate_actions = [a for a in pending_actions if a.get("execution_time") == "immediate"]
                
                if pending_actions:
                    pending_decisions.append({
                        "file_path": str(decision_file),
                        "decision_id": decision.get("decision_id", "unknown"),
                        "strategy_id": decision.get("strategy_id", "unknown"),
                        "created_at": decision.get("created_at", "unknown"),
                        "total_actions": len(actions),
                        "pending_actions": len(pending_actions),
                        "immediate_actions": len(immediate_actions),
                        "total_investment": decision.get("total_investment", 0),
                        "file_size_kb": decision_file.stat().st_size / 1024
                    })
            except Exception as e:
                decision_logger.warning(f"Could not read decision file {decision_file}: {str(e)}")
        
        # Sort by creation time (newest first)
        pending_decisions.sort(key=lambda x: x["created_at"], reverse=True)
        
        decision_logger.info(f"Found {len(pending_decisions)} pending stake decisions")
        return {"success": True, "decisions": pending_decisions, "count": len(pending_decisions)}
        
    except Exception as e:
        decision_logger.error(f"Failed to list pending decisions: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("load_stake_decision")
def load_stake_decision(decision_file_path: str) -> Dict[str, Any]:
    """
    Load a specific stake decision file for execution.
    
    Args:
        decision_file_path: Path to the decision JSON file
        
    Returns:
        Dictionary containing the loaded decision with execution metadata
    """
    try:
        if not Path(decision_file_path).exists():
            return {"success": False, "error": f"Decision file not found: {decision_file_path}"}
        
        with open(decision_file_path, 'r') as f:
            decision = json.load(f)
        
        # Add execution metadata
        execution_info = {
            "decision": decision,
            "loaded_at": datetime.now().isoformat(),
            "file_path": decision_file_path,
            "ready_for_execution": True
        }
        
        # Analyze actions
        actions = decision.get("actions", [])
        pending_actions = [a for a in actions if a.get("status") == "pending"]
        immediate_actions = [a for a in pending_actions if a.get("execution_time") == "immediate"]
        scheduled_actions = [a for a in pending_actions if a.get("execution_time") != "immediate"]
        
        execution_info["action_summary"] = {
            "total_actions": len(actions),
            "pending_actions": len(pending_actions),
            "immediate_actions": len(immediate_actions),
            "scheduled_actions": len(scheduled_actions)
        }
        
        decision_logger.info(f"Decision loaded: {decision.get('decision_id', 'unknown')} with {len(pending_actions)} pending actions")
        return {"success": True, "execution_info": execution_info}
        
    except Exception as e:
        decision_logger.error(f"Failed to load decision: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("get_immediate_stake_actions")
def get_immediate_stake_actions(decision_file_path: str) -> Dict[str, Any]:
    """
    Get all immediate staking actions from a decision file.
    
    Args:
        decision_file_path: Path to the decision JSON file
        
    Returns:
        Dictionary containing immediate staking actions ready for execution
    """
    try:
        load_result = load_stake_decision(decision_file_path)
        if not load_result["success"]:
            return load_result
        
        decision = load_result["execution_info"]["decision"]
        actions = decision.get("actions", [])
        
        # Filter for immediate pending actions
        immediate_actions = [
            action for action in actions 
            if action.get("status") == "pending" and action.get("execution_time") == "immediate"
        ]
        
        # Convert to stake commands
        stake_commands = []
        for action in immediate_actions:
            if action.get("action_type") in ["STAKE_ADD", "STAKE_ADD_SCHEDULED"]:
                stake_command = {
                    "tool": action.get("tool", "btcli_stake_add"),
                    "subnet_id": action.get("subnet_id"),
                    "amount": action.get("amount_tao"),
                    "reasoning": action.get("reasoning", "Decision Agent execution"),
                    "original_action": action
                }
                stake_commands.append(stake_command)
        
        execution_plan = {
            "decision_id": decision.get("decision_id"),
            "strategy_id": decision.get("strategy_id"),
            "immediate_commands": stake_commands,
            "total_commands": len(stake_commands),
            "total_tao_amount": sum(float(cmd.get("amount", 0)) for cmd in stake_commands),
            "execution_timestamp": datetime.now().isoformat()
        }
        
        decision_logger.info(f"Generated {len(stake_commands)} immediate stake commands totaling {execution_plan['total_tao_amount']} TAO")
        return {"success": True, "execution_plan": execution_plan}
        
    except Exception as e:
        decision_logger.error(f"Failed to get immediate actions: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("mark_action_executed")
def mark_action_executed(
    decision_file_path: str,
    action_index: int,
    execution_result: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Mark a specific action as executed and update the decision file.
    
    Args:
        decision_file_path: Path to the decision JSON file
        action_index: Index of the action in the actions array
        execution_result: Result of the execution (success, error, etc.)
        
    Returns:
        Dictionary with update status
    """
    try:
        if not Path(decision_file_path).exists():
            return {"success": False, "error": f"Decision file not found: {decision_file_path}"}
        
        # Load decision
        with open(decision_file_path, 'r') as f:
            decision = json.load(f)
        
        actions = decision.get("actions", [])
        if action_index >= len(actions):
            return {"success": False, "error": f"Action index {action_index} out of range"}
        
        # Update action status
        action = actions[action_index]
        action["status"] = "executed" if execution_result.get("success", False) else "failed"
        action["executed_at"] = datetime.now().isoformat()
        action["execution_result"] = execution_result
        
        # Save updated decision
        with open(decision_file_path, 'w') as f:
            json.dump(decision, f, indent=2, default=str)
        
        decision_logger.info(f"Action {action_index} marked as {action['status']} in {decision_file_path}")
        return {"success": True, "action_status": action["status"]}
        
    except Exception as e:
        decision_logger.error(f"Failed to mark action executed: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("get_scheduled_actions_due")
def get_scheduled_actions_due(
    decision_file_path: str,
    check_window_hours: int = 1
) -> Dict[str, Any]:
    """
    Get scheduled actions that are due for execution within the specified time window.
    
    Args:
        decision_file_path: Path to the decision JSON file
        check_window_hours: Hours ahead to check for due actions
        
    Returns:
        Dictionary containing due scheduled actions
    """
    try:
        load_result = load_stake_decision(decision_file_path)
        if not load_result["success"]:
            return load_result
        
        decision = load_result["execution_info"]["decision"]
        actions = decision.get("actions", [])
        
        # Get current time and window
        now = datetime.now()
        window_end = now + timedelta(hours=check_window_hours)
        
        due_actions = []
        for i, action in enumerate(actions):
            if action.get("status") != "pending":
                continue
            
            execution_time_str = action.get("execution_time")
            if execution_time_str == "immediate":
                continue
            
            try:
                execution_time = datetime.fromisoformat(execution_time_str.replace('Z', '+00:00'))
                if now <= execution_time <= window_end:
                    due_action = {
                        "action_index": i,
                        "action": action,
                        "due_in_minutes": (execution_time - now).total_seconds() / 60,
                        "execution_time": execution_time.isoformat()
                    }
                    due_actions.append(due_action)
            except (ValueError, AttributeError):
                decision_logger.warning(f"Invalid execution time format: {execution_time_str}")
        
        result = {
            "decision_id": decision.get("decision_id"),
            "due_actions": due_actions,
            "count": len(due_actions),
            "check_window_hours": check_window_hours,
            "checked_at": now.isoformat()
        }
        
        decision_logger.info(f"Found {len(due_actions)} actions due within {check_window_hours} hours")
        return {"success": True, "scheduled_actions": result}
        
    except Exception as e:
        decision_logger.error(f"Failed to get scheduled actions: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("validate_stake_command")
def validate_stake_command(
    stake_command: Dict[str, Any],
    current_wallet_balance: Optional[float] = None
) -> Dict[str, Any]:
    """
    Validate a stake command before execution.
    
    Args:
        stake_command: Stake command to validate
        current_wallet_balance: Current wallet balance for validation
        
    Returns:
        Dictionary containing validation results
    """
    try:
        validation = {
            "is_valid": True,
            "warnings": [],
            "errors": [],
            "command": stake_command
        }
        
        # Check required fields
        required_fields = ["tool", "subnet_id", "amount"]
        for field in required_fields:
            if not stake_command.get(field):
                validation["is_valid"] = False
                validation["errors"].append(f"Missing required field: {field}")
        
        # Validate amount
        try:
            amount = float(stake_command.get("amount", 0))
            if amount <= 0:
                validation["is_valid"] = False
                validation["errors"].append(f"Invalid amount: {amount}")
            elif amount < 0.001:
                validation["warnings"].append(f"Amount {amount} TAO is very small")
        except (ValueError, TypeError):
            validation["is_valid"] = False
            validation["errors"].append(f"Invalid amount format: {stake_command.get('amount')}")
        
        # Validate subnet ID
        try:
            subnet_id = int(stake_command.get("subnet_id", 0))
            if subnet_id < 0:
                validation["is_valid"] = False
                validation["errors"].append(f"Invalid subnet ID: {subnet_id}")
        except (ValueError, TypeError):
            validation["is_valid"] = False
            validation["errors"].append(f"Invalid subnet ID format: {stake_command.get('subnet_id')}")
        
        # Balance validation
        if current_wallet_balance is not None and validation["is_valid"]:
            try:
                amount = float(stake_command.get("amount", 0))
                if amount > current_wallet_balance:
                    validation["is_valid"] = False
                    validation["errors"].append(f"Insufficient balance: need {amount} TAO, have {current_wallet_balance} TAO")
                elif amount > current_wallet_balance * 0.9:
                    validation["warnings"].append(f"Using {(amount/current_wallet_balance)*100:.1f}% of available balance")
            except (ValueError, TypeError):
                pass  # Already handled above
        
        decision_logger.info(f"Command validation: valid={validation['is_valid']}, {len(validation['warnings'])} warnings, {len(validation['errors'])} errors")
        return {"success": True, "validation": validation}
        
    except Exception as e:
        decision_logger.error(f"Failed to validate stake command: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@stake_decision_logger_wrapper("get_decision_execution_summary")
def get_decision_execution_summary(decision_file_path: str) -> Dict[str, Any]:
    """
    Get execution summary for a decision file showing progress and status.
    
    Args:
        decision_file_path: Path to the decision JSON file
        
    Returns:
        Dictionary containing execution summary and progress
    """
    try:
        load_result = load_stake_decision(decision_file_path)
        if not load_result["success"]:
            return load_result
        
        decision = load_result["execution_info"]["decision"]
        actions = decision.get("actions", [])
        
        # Count action statuses
        status_counts = {}
        total_tao_by_status = {}
        
        for action in actions:
            status = action.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
            
            # Sum TAO amounts by status
            if action.get("action_type") in ["STAKE_ADD", "STAKE_ADD_SCHEDULED"]:
                amount = float(action.get("amount_tao", 0))
                total_tao_by_status[status] = total_tao_by_status.get(status, 0) + amount
        
        # Calculate progress
        total_actions = len(actions)
        executed_actions = status_counts.get("executed", 0)
        failed_actions = status_counts.get("failed", 0)
        pending_actions = status_counts.get("pending", 0)
        
        progress_percentage = (executed_actions / total_actions * 100) if total_actions > 0 else 0
        
        summary = {
            "decision_id": decision.get("decision_id"),
            "strategy_id": decision.get("strategy_id"),
            "total_investment": decision.get("total_investment", 0),
            "progress": {
                "total_actions": total_actions,
                "executed": executed_actions,
                "failed": failed_actions,
                "pending": pending_actions,
                "progress_percentage": round(progress_percentage, 1)
            },
            "tao_amounts": total_tao_by_status,
            "status_counts": status_counts,
            "created_at": decision.get("created_at"),
            "summary_generated_at": datetime.now().isoformat()
        }
        
        decision_logger.info(f"Execution summary: {progress_percentage:.1f}% complete ({executed_actions}/{total_actions} actions)")
        return {"success": True, "summary": summary}
        
    except Exception as e:
        decision_logger.error(f"Failed to get execution summary: {str(e)}")
        return {"success": False, "error": str(e)}
