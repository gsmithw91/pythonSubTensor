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

from logs.logger import setup_logger

logger = setup_logger("strategy_alert_handler", "logs/strategy_alert_handler.log")

class StrategyAlertHandler:
    """Handles alert-triggered strategy execution."""
    
    def __init__(self, 
                 alert_db_path: str = "data/alerts/alerts.db",
                 automation_dir: str = "data/strategy_automation",
                 check_interval: int = 30):
        self.alert_db_path = alert_db_path
        self.automation_dir = Path(automation_dir)
        self.automation_dir.mkdir(parents=True, exist_ok=True)
        self.check_interval = check_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._execution_callbacks: List[Callable] = []
        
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
