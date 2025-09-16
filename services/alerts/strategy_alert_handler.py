#!/usr/bin/env python3
"""
Strategy Alert Handler

Service that listens for alert triggers and executes strategies based on conditions.
Integrates with existing alert service to enable automated strategy execution.
"""

import json
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
import sqlite3
import os

from config.logging_config import get_logger
from logs.logger import setup_logger
strategy_alert_handler_logger = get_logger("strategy_alert_handler", extra={"service":"alerts"})

logger = setup_logger("strategy_alert_handler", "logs/strategy_alert_handler.log")

class StrategyAlertHandler:
    """Handles alert-triggered strategy execution."""
    # Standardized metadata
    name: str = "strategy_alert_handler"
    version: str = "0.1.0"
    
    def __init__(self, 
                 alert_db_path: str = None,
                 automation_dir: str = "data/strategy_automation",
                 check_interval: int = 30,
                 discord_service: Any = None):
        # Default to the shared generic DB if available
        try:
            from config.services_config_loader import get_services_config
            default_db = get_services_config("database.generic_db_path", "GENERIC_DB_PATH", "data/system.db")
        except ImportError:
            default_db = os.getenv("GENERIC_DB_PATH", "data/system.db")
        self.alert_db_path = alert_db_path or default_db
        self.automation_dir = Path(automation_dir)
        self.automation_dir.mkdir(parents=True, exist_ok=True)
        self.check_interval = check_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._execution_callbacks: List[Callable] = []
        self._discord = discord_service
        self._last_portfolio: Dict[str, Any] = {}
        
        # Create alerts database if it doesn't exist
        self._init_alerts_db()
    
    def _init_alerts_db(self):
        """Initialize alerts database with strategy execution tracking."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                
                # Create strategy_executions table for tracking
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS strategy_executions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id TEXT UNIQUE NOT NULL,
                        strategy_id TEXT NOT NULL,
                        alert_rule_id TEXT NOT NULL,
                        trigger_conditions TEXT NOT NULL,
                        execution_status TEXT DEFAULT 'pending',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        executed_at TIMESTAMP,
                        execution_results TEXT,
                        FOREIGN KEY (alert_rule_id) REFERENCES alert_rules (rule_id)
                    )
                """)
                
                # Create alert_triggers table for execution tracking
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS alert_triggers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        rule_id TEXT NOT NULL,
                        trigger_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        trigger_data TEXT,
                        strategy_execution_id TEXT,
                        processed BOOLEAN DEFAULT FALSE,
                        FOREIGN KEY (rule_id) REFERENCES alert_rules (rule_id)
                    )
                """)
                
                conn.commit()
                logger.info("Strategy alert handler database initialized")
                
        except Exception as e:
            logger.error(f"Failed to initialize alerts database: {e}")
    
    def start(self):
        """Start the alert monitoring service."""
        if self._running:
            logger.warning("Strategy alert handler already running")
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._monitor_alerts, daemon=True)
        self._thread.start()
        logger.info(f"Strategy alert handler started with {self.check_interval}s interval")
    
    def stop(self):
        """Stop the alert monitoring service."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("Strategy alert handler stopped")
    
    def add_execution_callback(self, callback: Callable):
        """Add callback for strategy execution events."""
        self._execution_callbacks.append(callback)

    def set_discord_service(self, discord_service: Any) -> None:
        """Inject Discord service at runtime for notifications."""
        self._discord = discord_service
    
    def _monitor_alerts(self):
        """Main monitoring loop for alert-triggered strategy execution."""
        while self._running:
            try:
                self._process_triggered_alerts()
                time.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"Error in alert monitoring loop: {e}")
                time.sleep(self.check_interval)
    
    def _process_triggered_alerts(self):
        """Process alerts that have been triggered and may need strategy execution."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                
                # Find unprocessed alert triggers with strategy execution context
                cursor.execute("""
                    SELECT at.id, at.rule_id, at.trigger_time, at.trigger_data,
                           ar.conditions, ar.name
                    FROM alert_triggers at
                    JOIN alert_rules ar ON at.rule_id = ar.rule_id
                    WHERE at.processed = FALSE
                    AND ar.conditions LIKE '%strategy_execution_id%'
                    ORDER BY at.trigger_time DESC
                    LIMIT 50
                """)
                
                triggers = cursor.fetchall()
                
                for trigger in triggers:
                    trigger_id, rule_id, trigger_time, trigger_data, conditions_json, rule_name = trigger
                    
                    try:
                        conditions = json.loads(conditions_json) if conditions_json else {}
                        execution_id = conditions.get("strategy_execution_id")
                        
                        if execution_id:
                            logger.info(f"Processing strategy trigger for execution {execution_id}")
                            self._execute_conditional_strategy(execution_id, rule_id, trigger_data)
                        
                        # Mark as processed
                        cursor.execute("""
                            UPDATE alert_triggers 
                            SET processed = TRUE, strategy_execution_id = ?
                            WHERE id = ?
                        """, (execution_id, trigger_id))
                        
                    except Exception as e:
                        logger.error(f"Error processing trigger {trigger_id}: {e}")
                        # Mark as processed to avoid infinite loops
                        cursor.execute("""
                            UPDATE alert_triggers SET processed = TRUE WHERE id = ?
                        """, (trigger_id,))
                
                conn.commit()
                
        except Exception as e:
            logger.error(f"Error processing triggered alerts: {e}")
    
    def _execute_conditional_strategy(self, execution_id: str, rule_id: str, trigger_data: str):
        """Execute a strategy based on alert trigger."""
        try:
            # Optional: reactive micro-adjustment on alert (buy/sell)
            try:
                import os
                reactive_enable = os.getenv('ALERT_REACTIVE_ENABLE', '1') in ('1','true','True')
                if reactive_enable:
                    self._reactive_adjustment(rule_id, trigger_data)
            except Exception as e:
                logger.warning(f"Reactive adjustment failed (non-fatal): {e}")

            # Load execution configuration
            config_file = self.automation_dir / f"execution_{execution_id}.json"
            if not config_file.exists():
                logger.error(f"Execution configuration {execution_id} not found")
                return
            
            with open(config_file, 'r') as f:
                config_data = json.load(f)
            
            # Check if already executed
            if config_data.get("status") in ["executing", "completed"]:
                logger.info(f"Strategy {execution_id} already executed, skipping")
                return
            
            # Update status to executing
            config_data["status"] = "executing" 
            config_data["executed_at"] = datetime.now().isoformat()
            config_data["trigger_alert_id"] = rule_id
            config_data["trigger_data"] = trigger_data
            
            with open(config_file, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            # Execute the strategy
            from tools.tools_strategy_automation import execute_strategy_now
            
            result = execute_strategy_now.invoke({"execution_id": execution_id})
            
            # Notify Discord (best-effort)
            try:
                summary = result or {}
                total_add = 0.0
                try:
                    s = ((summary.get('results') or {}).get('summary') or {})
                    total_add = float(s.get('total_amount') or 0.0)
                except Exception:
                    pass
                alert_payload = {
                    "title": "Strategy Executed",
                    "netuid": None,
                    "change_pct": None,
                    "suggested_amount": total_add,
                    "description": f"Execution {execution_id} completed",
                }
                if self._discord is not None:
                    try:
                        # Use generic notify if trade_alert signature differs
                        if hasattr(self._discord, 'notify_trade_alert'):
                            self._discord.notify_trade_alert(alert_payload)
                        elif hasattr(self._discord, 'notify_message'):
                            self._discord.notify_message(f"✅ Strategy {execution_id} executed: {total_add:.6f} TAO")
                    except Exception:
                        pass
            except Exception:
                pass

            # Schedule 5-minute post-execution reevaluation
            try:
                import threading as _th
                _th.Timer(300.0, self._post_execution_check, args=(execution_id,)).start()
            except Exception:
                pass

            # Record execution in database
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO strategy_executions 
                    (execution_id, strategy_id, alert_rule_id, trigger_conditions, 
                     execution_status, executed_at, execution_results)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    execution_id,
                    config_data.get("strategy_id", "unknown"),
                    rule_id,
                    trigger_data or "{}",
                    "completed" if result.get("success") else "failed",
                    datetime.now().isoformat(),
                    json.dumps(result)
                ))
                conn.commit()
            
            # Notify callbacks
            for callback in self._execution_callbacks:
                try:
                    callback({
                        "execution_id": execution_id,
                        "strategy_id": config_data.get("strategy_id"),
                        "alert_rule_id": rule_id,
                        "result": result,
                        "timestamp": datetime.now().isoformat()
                    })
                except Exception as e:
                    logger.error(f"Error in execution callback: {e}")
            
            logger.info(f"Strategy execution {execution_id} completed: {result.get('success', False)}")
            
        except Exception as e:
            logger.error(f"Error executing conditional strategy {execution_id}: {e}")

    def _reactive_adjustment(self, rule_id: str, trigger_data: str) -> None:
        """Small reactive buy/sell based on alert direction and netuid, executed immediately.

        Uses env tunables:
        - ALERT_REACTIVE_BUY_TAO (default 0.1)
        - ALERT_REACTIVE_SELL_TAO (default 0.1)
        - ALERT_REACTIVE_ENABLE (default 1)
        """
        try:
            import json as _json
            import os
            buy_amt = float(os.getenv('ALERT_REACTIVE_BUY_TAO', '0.1') or 0.1)
            sell_amt = float(os.getenv('ALERT_REACTIVE_SELL_TAO', '0.1') or 0.1)
            # Load rule conditions to identify netuid/direction
            conds = {}
            with sqlite3.connect(self.alert_db_path) as conn:
                cur = conn.cursor()
                cur.execute("SELECT conditions FROM alert_rules WHERE rule_id=?", (rule_id,))
                row = cur.fetchone()
                if row and row[0]:
                    try:
                        conds = _json.loads(row[0])
                    except Exception:
                        conds = {}
            tdata = {}
            try:
                tdata = _json.loads(trigger_data) if trigger_data else {}
            except Exception:
                tdata = {}
            netuid = None
            direction = None
            try:
                netuid = int(conds.get('netuid')) if conds.get('netuid') is not None else None
            except Exception:
                pass
            if netuid is None:
                try:
                    netuid = int(tdata.get('netuid')) if tdata.get('netuid') is not None else None
                except Exception:
                    pass
            direction = conds.get('direction') or (('increase' if (tdata.get('change_pct') or 0) > 0 else 'decrease') if tdata.get('change_pct') is not None else None)
            if netuid is None or direction is None:
                return
            # Build micro strategy
            strat = {
                "strategy_id": f"reactive_{int(time.time())}",
                "investment_amount": float(buy_amt if direction in ('increase','any','up') else sell_amt),
                "recommendations": []
            }
            if direction in ('increase','any','up'):
                strat["recommendations"].append({
                    "action": "BUY",
                    "reasoning": "Reactive buy on positive alert",
                    "per_subnet_amounts": {str(netuid): float(buy_amt)},
                    "target_subnets": [int(netuid)]
                })
            else:
                strat["recommendations"].append({
                    "action": "SELL",
                    "reasoning": "Reactive sell on negative alert",
                    "per_subnet_amounts": {str(netuid): float(sell_amt)},
                    "target_subnets": [int(netuid)]
                })
            # Convert to actions
            from tools.tools_decision import convert_strategy_to_staking_actions
            conv = convert_strategy_to_staking_actions.invoke({"strategy": strat}) if hasattr(convert_strategy_to_staking_actions, 'invoke') else convert_strategy_to_staking_actions(strategy=strat)
            if not isinstance(conv, dict) or not conv.get('success'):
                return
            actions = (conv.get('staking_actions') or {}).get('actions') or []
            if not actions:
                return
            # Split to add/remove and execute
            add_ops = []
            rm_ops = []
            for a in actions:
                at = (a.get('action_type') or '').upper()
                if at == 'STAKE_ADD':
                    try:
                        add_ops.append({"netuid": int(a.get('subnet_id')), "amount": float(a.get('amount_tao'))})
                    except Exception:
                        continue
                elif at == 'STAKE_REMOVE':
                    try:
                        rm_ops.append({"netuid": int(a.get('subnet_id')), "alpha": float(a.get('alpha_amount'))})
                    except Exception:
                        continue
            if add_ops:
                try:
                    from tools.tools_stake_enhanced import batch_stake_operations
                    _ = batch_stake_operations.invoke({"stake_operations": add_ops}) if hasattr(batch_stake_operations, 'invoke') else batch_stake_operations(stake_operations=add_ops)
                except Exception as e:
                    logger.warning(f"Reactive add failed: {e}")
            if rm_ops:
                try:
                    from tools.tools_stake_enhanced import batch_stake_remove
                    _ = batch_stake_remove.invoke({"operations": rm_ops}) if hasattr(batch_stake_remove, 'invoke') else batch_stake_remove(operations=rm_ops)
                except Exception as e:
                    logger.warning(f"Reactive remove failed: {e}")
            # Discord notify
            try:
                if self._discord is not None and hasattr(self._discord, 'notify_message'):
                    self._discord.notify_message(f"Reactive {direction} executed for subnet {netuid}.")
            except Exception:
                pass
        except Exception as e:
            logger.warning(f"Reactive adjustment error: {e}")

    def _post_execution_check(self, execution_id: str):
        """Re-read portfolio, apply guardrails, and optionally rebalance."""
        try:
            from tools.tools_stake_enhanced import get_portfolio_status, auto_rebalance_portfolio
            # Fetch latest portfolio
            port = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            portfolio = (port or {}).get('portfolio') or {}
            free = float(((portfolio or {}).get('free_balance')) or 0.0)
            total = float(((portfolio or {}).get('total_balance')) or 0.0)
            staked = float(((portfolio or {}).get('staked_amount')) or 0.0)

            # Loss guard thresholds
            import os
            min_free = float(os.getenv('GUARD_MIN_FREE_TAO', '0.0') or 0.0)
            dd_warn = float(os.getenv('GUARD_DRAWDOWN_WARN_PCT', '10.0') or 10.0)
            auto_rebal = os.getenv('AUTO_REBALANCE_ENABLE', '0') in ('1','true','True')

            # Compute simple drawdown relative to last seen total (if present)
            last_total = float(self._last_portfolio.get('total_balance') or 0.0)
            drawdown_pct = 0.0
            if last_total > 0:
                drawdown_pct = max(0.0, (last_total - total) / last_total * 100.0)
            # Update last snapshot
            self._last_portfolio = {"total_balance": total, "free_balance": free, "staked_amount": staked}

            # Build status message
            msg_lines = [
                f"Post-Execution Check (5m): free={free:.4f}, staked={staked:.4f}, total={total:.4f}",
                f"Drawdown vs last: {drawdown_pct:.2f}%",
            ]
            actions_taken = False

            # Free cash guard
            if free < min_free:
                msg_lines.append(f"⚠️ Free TAO below guard ({free:.4f} < {min_free:.4f})")

            # Drawdown warning
            if drawdown_pct >= dd_warn:
                msg_lines.append(f"⚠️ Drawdown exceeds {dd_warn:.1f}% threshold")

            # Optional rebalance
            if auto_rebal:
                try:
                    # Simple equal-weight target across existing netuids
                    alloc: Dict[int, float] = {}
                    nets = [int(p.get('netuid')) for p in (portfolio.get('positions') or []) if p.get('netuid') is not None]
                    if nets:
                        eq = 100.0 / max(1, len(nets))
                        alloc = {n: eq for n in nets}
                        _ = auto_rebalance_portfolio.invoke({"target_allocations": alloc, "dry_run": True})
                        msg_lines.append("ℹ️ Auto-rebalance (dry-run) computed; review suggested actions in logs")
                except Exception:
                    pass

            # Send Discord summary
            try:
                content = "\n".join(msg_lines)
                if self._discord is not None and hasattr(self._discord, 'notify_message'):
                    self._discord.notify_message(content)
            except Exception:
                pass
        except Exception as e:
            logger.error(f"Post-execution check failed: {e}")
    
    def get_execution_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent strategy execution history."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT execution_id, strategy_id, alert_rule_id, trigger_conditions,
                           execution_status, created_at, executed_at, execution_results
                    FROM strategy_executions
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (limit,))
                
                rows = cursor.fetchall()
                return [
                    {
                        "execution_id": row[0],
                        "strategy_id": row[1], 
                        "alert_rule_id": row[2],
                        "trigger_conditions": json.loads(row[3]) if row[3] else {},
                        "execution_status": row[4],
                        "created_at": row[5],
                        "executed_at": row[6],
                        "execution_results": json.loads(row[7]) if row[7] else {}
                    }
                    for row in rows
                ]
                
        except Exception as e:
            logger.error(f"Error getting execution history: {e}")
            return []
    
    def register_alert_trigger(self, rule_id: str, trigger_data: Dict[str, Any]) -> bool:
        """Manually register an alert trigger for testing."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO alert_triggers (rule_id, trigger_data, processed)
                    VALUES (?, ?, FALSE)
                """, (rule_id, json.dumps(trigger_data)))
                conn.commit()
            
            logger.info(f"Manually registered alert trigger for rule {rule_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error registering alert trigger: {e}")
            return False
    
    def status(self) -> Dict[str, Any]:
        """Get current handler status."""
        return {
            "running": self._running,
            "check_interval": self.check_interval,
            "automation_dir": str(self.automation_dir),
            "alert_db_path": self.alert_db_path,
            "callbacks_registered": len(self._execution_callbacks)
        }

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "callbacks_registered": int(len(self._execution_callbacks)),
                "check_interval": int(self.check_interval),
            }
        except Exception:
            return {}


# Global handler instance
_strategy_alert_handler: Optional[StrategyAlertHandler] = None

def get_strategy_alert_handler() -> StrategyAlertHandler:
    """Get global strategy alert handler instance."""
    global _strategy_alert_handler
    if _strategy_alert_handler is None:
        _strategy_alert_handler = StrategyAlertHandler()
    return _strategy_alert_handler

def start_strategy_alert_handler():
    """Start the global strategy alert handler."""
    handler = get_strategy_alert_handler()
    handler.start()
    return handler

def stop_strategy_alert_handler():
    """Stop the global strategy alert handler."""
    global _strategy_alert_handler
    if _strategy_alert_handler:
        _strategy_alert_handler.stop()
        _strategy_alert_handler = None
