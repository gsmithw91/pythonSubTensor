#!/usr/bin/env python3
"""
Strategy Automation Tools

Enhanced strategy selection, execution, and alert-driven automation capabilities.
Integrates with existing alert service for intelligent monitoring and execution.
"""

import time
import uuid
import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from functools import wraps

from langchain_core.tools import tool as _lc_tool
from logs.logger import log_tool_call
from config.logging_config import get_logger
from logs.logger import setup_logger
strategy_auto_logger = get_logger("strategy_automation_tools", extra={"service":"strategy"})

# Setup logging
automation_logger = setup_logger("strategy_automation", "logs/strategy_automation.log")

def automation_logger_wrapper(tool_name: str):
    """Decorator for logging strategy automation tool calls."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            automation_logger.info(f"Starting {tool_name} operation")
            
            try:
                result = func(*args, **kwargs)
                elapsed_time = time.time() - start_time
                automation_logger.info(f"{tool_name} operation completed successfully - {elapsed_time:.2f}s")
                return result
            except Exception as e:
                elapsed_time = time.time() - start_time
                automation_logger.error(f"{tool_name} operation failed after {elapsed_time:.2f}s: {str(e)}")
                raise
        return wrapper
    return decorator

# Strategy automation storage
AUTOMATION_DIR = Path("data/strategy_automation")
AUTOMATION_DIR.mkdir(parents=True, exist_ok=True)

@dataclass
class StrategyExecution:
    """Strategy execution configuration with alert integration."""
    execution_id: str
    strategy_id: str
    strategy_file: str
    execution_mode: str  # "immediate", "conditional", "scheduled"
    conditions: Dict[str, Any]  # Alert conditions for conditional execution
    status: str  # "pending", "monitoring", "executing", "completed", "failed"
    created_at: str
    scheduled_at: Optional[str] = None
    executed_at: Optional[str] = None
    alert_rules: List[str] = None  # Alert rule IDs for monitoring
    execution_results: Dict[str, Any] = None

    def __post_init__(self):
        if self.alert_rules is None:
            self.alert_rules = []
        if self.execution_results is None:
            self.execution_results = {}


@_lc_tool
@automation_logger_wrapper("select_and_execute_strategy")
def select_and_execute_strategy(
    strategy_id: Optional[str] = None,
    strategy_file: Optional[str] = None,
    execution_mode: str = "immediate",
    conditions: Optional[Dict[str, Any]] = None,
    auto_create_alerts: bool = True
) -> Dict[str, Any]:
    """
    Select a strategy and configure it for execution with optional alert-based monitoring.
    
    Args:
        strategy_id: ID of strategy to execute (if known)
        strategy_file: Path to strategy file (alternative to strategy_id)
        execution_mode: "immediate", "conditional", "scheduled"
        conditions: Conditions for conditional execution (price changes, volume spikes, etc.)
        auto_create_alerts: Whether to automatically create monitoring alerts
    
    Returns:
        Dict with execution configuration and status
    """
    try:
        from tools.tools_strategy import list_available_strategies, load_strategy
        from tools.tools_alerts import create_alert_rule
        
        # Find strategy if not specified
        if not strategy_id and not strategy_file:
            strategies_result = list_available_strategies.invoke({})
            if not strategies_result.get("success") or not strategies_result.get("strategies"):
                return {"success": False, "error": "No strategies available"}
            
            # Select most recent strategy by default
            latest_strategy = max(strategies_result["strategies"], key=lambda s: s.get("created_at", ""))
            strategy_file = latest_strategy["file_path"]
            strategy_id = latest_strategy["strategy_id"]
        
        # Load strategy
        if strategy_file:
            strategy_result = load_strategy.invoke({"strategy_file_path": strategy_file})
        else:
            # Find strategy file by ID
            strategies_result = list_available_strategies.invoke({})
            if strategies_result.get("success"):
                matching = [s for s in strategies_result["strategies"] if s["strategy_id"] == strategy_id]
                if matching:
                    strategy_file = matching[0]["file_path"]
                    strategy_result = load_strategy.invoke({"strategy_file_path": strategy_file})
                else:
                    return {"success": False, "error": f"Strategy ID {strategy_id} not found"}
            else:
                return {"success": False, "error": "Cannot access strategy list"}
        
        if not strategy_result.get("success"):
            return {"success": False, "error": f"Failed to load strategy: {strategy_result.get('error')}"}
        
        strategy = strategy_result["strategy"]
        execution_id = str(uuid.uuid4())
        
        # Create execution configuration
        execution_config = StrategyExecution(
            execution_id=execution_id,
            strategy_id=strategy.get("strategy_id", strategy_id or "unknown"),
            strategy_file=strategy_file,
            execution_mode=execution_mode,
            conditions=conditions or {},
            status="pending",
            created_at=datetime.now().isoformat()
        )
        
        # Create monitoring alerts if conditions specified and auto_create_alerts is True
        if auto_create_alerts and conditions and execution_mode == "conditional":
            alert_rules = []
            
            # Create price monitoring alerts
            if "price_changes" in conditions:
                for netuid, price_condition in conditions["price_changes"].items():
                    alert_rule = create_alert_rule.invoke({
                        "name": f"Strategy_{execution_id}_Price_Monitor_Subnet_{netuid}",
                        "rule_type": "price_change",
                        "conditions": {
                            "netuid": int(netuid),
                            "threshold_percent": price_condition.get("threshold", 5.0),
                            "direction": price_condition.get("direction", "both"),
                            "timeframe_minutes": price_condition.get("timeframe", 15)
                        },
                        "notification_channels": ["console"],
                        "cooldown_minutes": 1  # Short cooldown for strategy execution
                    })
                    
                    if alert_rule.get("success"):
                        alert_rules.append(alert_rule["rule_id"])
            
            # Create volume monitoring alerts  
            if "volume_spikes" in conditions:
                for netuid, volume_condition in conditions["volume_spikes"].items():
                    alert_rule = create_alert_rule.invoke({
                        "name": f"Strategy_{execution_id}_Volume_Monitor_Subnet_{netuid}",
                        "rule_type": "volume_spike", 
                        "conditions": {
                            "netuid": int(netuid),
                            "spike_threshold": volume_condition.get("spike_threshold", 2.0),
                            "baseline_hours": volume_condition.get("baseline_hours", 24)
                        },
                        "notification_channels": ["console"],
                        "cooldown_minutes": 5
                    })
                    
                    if alert_rule.get("success"):
                        alert_rules.append(alert_rule["rule_id"])
            
            execution_config.alert_rules = alert_rules
            execution_config.status = "monitoring" if alert_rules else "pending"
        
        # Save execution configuration
        config_file = AUTOMATION_DIR / f"execution_{execution_id}.json"
        with open(config_file, 'w') as f:
            json.dump(asdict(execution_config), f, indent=2)
        
        # Execute immediately if mode is "immediate"
        if execution_mode == "immediate":
            execution_result = execute_strategy_now.invoke({"execution_id": execution_id})
            return execution_result
        
        automation_logger.info(f"Created strategy execution configuration: {execution_id}")
        
        return {
            "success": True,
            "execution_id": execution_id,
            "strategy_id": execution_config.strategy_id,
            "execution_mode": execution_mode,
            "status": execution_config.status,
            "alert_rules_created": len(execution_config.alert_rules),
            "message": f"Strategy execution configured. Mode: {execution_mode}"
        }
        
    except Exception as e:
        automation_logger.error(f"Failed to configure strategy execution: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@automation_logger_wrapper("execute_strategy_now")
def execute_strategy_now(execution_id: str) -> Dict[str, Any]:
    """
    Execute a configured strategy immediately.
    
    Args:
        execution_id: ID of the execution configuration
    
    Returns:
        Dict with execution results
    """
    try:
        from tools.tools_decision import convert_strategy_to_staking_actions, validate_execution_feasibility
        # Corrected import to enhanced staking tools
        from tools.tools_stake_enhanced import batch_stake_operations
        
        # Load execution configuration
        config_file = AUTOMATION_DIR / f"execution_{execution_id}.json"
        if not config_file.exists():
            return {"success": False, "error": f"Execution configuration {execution_id} not found"}
        
        with open(config_file, 'r') as f:
            config_data = json.load(f)
        
        execution_config = StrategyExecution(**config_data)
        
        # Load strategy
        with open(execution_config.strategy_file, 'r') as f:
            strategy = json.load(f)
        
        # Convert strategy to staking actions
        conversion_result = convert_strategy_to_staking_actions.invoke({
            "strategy": strategy,
            "diversification_mode": "equal_weight"
        })
        
        if not conversion_result.get("success"):
            execution_config.status = "failed"
            execution_config.execution_results = {"error": "Strategy conversion failed"}
            _save_execution_config(execution_config)
            return {"success": False, "error": "Failed to convert strategy to actions"}
        
        # Support payload key 'staking_actions' (tools_decision)
        execution_plan = conversion_result.get("execution_plan") or conversion_result.get("staking_actions") or {}
        
        # Validate execution feasibility
        validation_result = validate_execution_feasibility.invoke({
            "execution_plan": execution_plan
        })
        
        if not validation_result.get("success") or not validation_result.get("feasible", False):
            execution_config.status = "failed"
            execution_config.execution_results = {"error": "Execution not feasible", "validation": validation_result}
            _save_execution_config(execution_config)
            return {"success": False, "error": "Execution not feasible", "validation": validation_result}
        
        # Execute staking actions
        execution_config.status = "executing"
        execution_config.executed_at = datetime.now().isoformat()
        _save_execution_config(execution_config)
        
        stake_add_ops = []
        stake_remove_ops = []
        for action in execution_plan.get("actions", []):
            at = (action.get("action_type") or action.get("action") or "").lower()
            if at in {"stake_add", "buy", "add"}:
                # Accept both TAO and generic amount fields
                amt = float(action.get("amount_tao") or action.get("amount") or 0)
                n = int(action.get("subnet_id") or action.get("netuid") or 0)
                if n and amt > 0:
                    stake_add_ops.append({"netuid": n, "amount": amt, "action": "add"})
            elif at in {"stake_remove", "sell", "remove", "unstake"}:
                # For removals we expect alpha amount if provided; fall back to amount
                alpha = action.get("alpha_amount") or action.get("amount")
                try:
                    alpha_f = float(alpha) if alpha is not None else 0.0
                except Exception:
                    alpha_f = 0.0
                n = int(action.get("subnet_id") or action.get("netuid") or 0)
                if n and alpha_f > 0:
                    stake_remove_ops.append({"netuid": n, "alpha": alpha_f, "action": "remove"})

        batch_result = {"success": True, "message": "No operations"}
        if stake_add_ops:
            batch_result = batch_stake_operations.invoke({
                "operations": stake_add_ops,
                "wallet_name": "default"
            })
        # Optional: handle removals if any (best-effort)
        if stake_remove_ops:
            try:
                from tools.tools_stake_enhanced import batch_stake_remove
                rem_res = batch_stake_remove.invoke({
                    "operations": stake_remove_ops,
                    "wallet_name": "default"
                })
                # Merge messages
                batch_result = {
                    "success": bool(batch_result.get("success", True)) and bool(rem_res.get("success", True)),
                    "add": batch_result,
                    "remove": rem_res,
                }
            except Exception:
                pass
            
            execution_config.status = "completed" if batch_result.get("success") else "failed"
            execution_config.execution_results = batch_result
        else:
            execution_config.status = "completed"
            execution_config.execution_results = {"message": "No staking operations required"}
        
        _save_execution_config(execution_config)
        automation_logger.info(f"Strategy execution {execution_id} completed with status: {execution_config.status}")
        
        return {
            "success": execution_config.status == "completed",
            "execution_id": execution_id,
            "status": execution_config.status,
            "results": execution_config.execution_results
        }
        
    except Exception as e:
        automation_logger.error(f"Failed to execute strategy immediately: {str(e)}")
        return {"success": False, "error": str(e)}


def _save_execution_config(execution_config: StrategyExecution):
    """Helper function to save execution configuration to disk."""
    config_file = AUTOMATION_DIR / f"execution_{execution_config.execution_id}.json"
    with open(config_file, 'w') as f:
        json.dump(asdict(execution_config), f, indent=2)


@_lc_tool
@automation_logger_wrapper("create_conditional_strategy_alerts")
def create_conditional_strategy_alerts(
    strategy_id: str,
    price_conditions: Dict[str, Any],
    timeframes: List[str] = None,
    execution_params: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Create multi-timeframe alerts for conditional strategy execution.
    
    Args:
        strategy_id: Strategy to execute when conditions are met
        price_conditions: Price monitoring conditions per subnet
        timeframes: List of timeframes to monitor ["15m", "5m", "1m"]
        execution_params: Additional parameters for strategy execution
    
    Returns:
        Dict with created alert configurations
    """
    try:
        from tools.tools_alerts import create_alert_rule
        
        if timeframes is None:
            timeframes = ["15m", "5m", "1m"]
        
        # Convert timeframes to minutes
        timeframe_minutes = {
            "1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60
        }
        
        alert_configs = []
        execution_id = str(uuid.uuid4())
        
        # Create alerts for each timeframe and subnet
        for timeframe in timeframes:
            minutes = timeframe_minutes.get(timeframe, 15)
            
            for netuid, conditions in price_conditions.items():
                alert_name = f"Strategy_{strategy_id}_Conditional_{timeframe}_Subnet_{netuid}"
                
                alert_result = create_alert_rule.invoke({
                    "name": alert_name,
                    "rule_type": "price_change",
                    "conditions": {
                        "netuid": int(netuid),
                        "threshold_percent": conditions.get("threshold", 3.0),
                        "direction": conditions.get("direction", "up"),
                        "timeframe_minutes": minutes,
                        "strategy_execution_id": execution_id,
                        "strategy_id": strategy_id
                    },
                    "notification_channels": ["console"],
                    "cooldown_minutes": max(1, minutes // 5)  # Dynamic cooldown based on timeframe
                })
                
                if alert_result.get("success"):
                    alert_configs.append({
                        "alert_id": alert_result["rule"]["rule_id"],
                        "netuid": netuid,
                        "timeframe": timeframe,
                        "conditions": conditions
                    })
        
        # Create execution configuration for when alerts trigger
        execution_config = StrategyExecution(
            execution_id=execution_id,
            strategy_id=strategy_id,
            strategy_file="",  # Will be resolved when executed
            execution_mode="conditional",
            conditions=price_conditions,
            status="monitoring",
            created_at=datetime.now().isoformat(),
            alert_rules=[config["alert_id"] for config in alert_configs]
        )
        
        config_file = AUTOMATION_DIR / f"execution_{execution_id}.json"
        with open(config_file, 'w') as f:
            json.dump(asdict(execution_config), f, indent=2)
        
        automation_logger.info(f"Created {len(alert_configs)} conditional alerts for strategy {strategy_id}")
        
        return {
            "success": True,
            "execution_id": execution_id,
            "alerts_created": len(alert_configs),
            "alert_configs": alert_configs,
            "timeframes": timeframes,
            "message": f"Monitoring {len(price_conditions)} subnets across {len(timeframes)} timeframes"
        }
        
    except Exception as e:
        automation_logger.error(f"Failed to create conditional strategy alerts: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@automation_logger_wrapper("list_strategy_executions")
def list_strategy_executions(status_filter: Optional[str] = None) -> Dict[str, Any]:
    """
    List all strategy execution configurations.
    
    Args:
        status_filter: Filter by status ("pending", "monitoring", "executing", "completed", "failed")
    
    Returns:
        Dict with list of execution configurations
    """
    try:
        executions = []
        
        for config_file in AUTOMATION_DIR.glob("execution_*.json"):
            try:
                with open(config_file, 'r') as f:
                    config_data = json.load(f)
                
                if status_filter and config_data.get("status") != status_filter:
                    continue
                
                executions.append(config_data)
            except Exception as e:
                automation_logger.warning(f"Could not read execution config {config_file}: {str(e)}")
        
        # Sort by created_at descending
        executions.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        
        return {
            "success": True,
            "executions": executions,
            "count": len(executions),
            "status_filter": status_filter
        }
        
    except Exception as e:
        automation_logger.error(f"Failed to list strategy executions: {str(e)}")
        return {"success": False, "error": str(e)}


def _save_execution_config(execution_config: StrategyExecution):
    """Helper to save execution configuration."""
    config_file = AUTOMATION_DIR / f"execution_{execution_config.execution_id}.json"
    with open(config_file, 'w') as f:
        json.dump(asdict(execution_config), f, indent=2)


# Export all tools
__all__ = [
    "select_and_execute_strategy",
    "execute_strategy_now", 
    "create_conditional_strategy_alerts",
    "list_strategy_executions"
]
