#!/usr/bin/env python3
"""
Multi-Timeframe Alert Manager

Advanced alert system that monitors market conditions across multiple timeframes
(15m, 5m, 1m) and triggers strategy execution based on coordinated signals.
"""

import json
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
import sqlite3
from dataclasses import dataclass, asdict

from config.logging_config import get_logger
from logs.logger import setup_logger
multi_tf_alerts_logger = get_logger("multi_timeframe_alert_manager", extra={"service":"alerts"})

logger = setup_logger("multi_timeframe_alert_manager", "logs/multi_timeframe_alert_manager.log")

@dataclass
class TimeframeAlert:
    """Configuration for a timeframe-specific alert."""
    alert_id: str
    netuid: int
    timeframe: str  # "1m", "5m", "15m", "30m", "1h"
    alert_type: str  # "price_change", "volume_spike", "trend_reversal"
    conditions: Dict[str, Any]
    strategy_execution_id: Optional[str] = None
    cooldown_minutes: int = 5
    created_at: str = None
    last_triggered: Optional[str] = None
    trigger_count: int = 0
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()

@dataclass
class MultiTimeframeCondition:
    """Conditions that must be met across multiple timeframes."""
    condition_id: str
    strategy_execution_id: str
    required_timeframes: List[str]  # Timeframes that must trigger
    coordination_window_minutes: int  # Window for coordinated signals
    timeframe_alerts: List[TimeframeAlert]
    status: str = "monitoring"  # "monitoring", "triggered", "executed", "expired"
    created_at: str = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()

class MultiTimeframeAlertManager:
    """Manages alerts across multiple timeframes with coordinated execution."""
    
    # Standardized metadata
    name: str = "multi_timeframe_alert_manager"
    version: str = "0.1.0"

    def __init__(self, 
                 alert_db_path: str = "data/alerts/alerts.db",
                 timeframe_data_dir: str = "data/timeframe_alerts",
                 check_interval: int = 15):
        self.alert_db_path = alert_db_path
        self.timeframe_data_dir = Path(timeframe_data_dir)
        self.timeframe_data_dir.mkdir(parents=True, exist_ok=True)
        self.check_interval = check_interval
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._timeframe_alerts: Dict[str, TimeframeAlert] = {}
        self._multi_conditions: Dict[str, MultiTimeframeCondition] = {}
        self._execution_callbacks: List[Callable] = []
        
        # Initialize database
        self._init_database()
        
        # Load existing configurations
        self._load_configurations()
    
    def _init_database(self):
        """Initialize database tables for multi-timeframe alerts."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                
                # Timeframe alerts table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS timeframe_alerts (
                        alert_id TEXT PRIMARY KEY,
                        netuid INTEGER NOT NULL,
                        timeframe TEXT NOT NULL,
                        alert_type TEXT NOT NULL,
                        conditions TEXT NOT NULL,
                        strategy_execution_id TEXT,
                        cooldown_minutes INTEGER DEFAULT 5,
                        created_at TEXT NOT NULL,
                        last_triggered TEXT,
                        trigger_count INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active'
                    )
                """)
                
                # Multi-timeframe conditions table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS multi_timeframe_conditions (
                        condition_id TEXT PRIMARY KEY,
                        strategy_execution_id TEXT NOT NULL,
                        required_timeframes TEXT NOT NULL,
                        coordination_window_minutes INTEGER DEFAULT 30,
                        status TEXT DEFAULT 'monitoring',
                        created_at TEXT NOT NULL,
                        triggered_at TEXT,
                        executed_at TEXT
                    )
                """)
                
                # Timeframe triggers table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS timeframe_triggers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        alert_id TEXT NOT NULL,
                        condition_id TEXT,
                        trigger_time TEXT NOT NULL,
                        trigger_data TEXT,
                        coordinated BOOLEAN DEFAULT FALSE,
                        processed BOOLEAN DEFAULT FALSE
                    )
                """)
                
                conn.commit()
                logger.info("Multi-timeframe alert database initialized")
                
        except Exception as e:
            logger.error(f"Error initializing multi-timeframe alert database: {e}")
    
    def create_multi_timeframe_alert(self,
                                   strategy_execution_id: str,
                                   netuid: int,
                                   timeframes: List[str],
                                   price_conditions: Dict[str, Any],
                                   coordination_window_minutes: int = 30) -> Dict[str, Any]:
        """
        Create coordinated alerts across multiple timeframes.
        
        Args:
            strategy_execution_id: Strategy to execute when conditions are met
            netuid: Subnet to monitor
            timeframes: List of timeframes to monitor ["15m", "5m", "1m"]
            price_conditions: Price change conditions for each timeframe
            coordination_window_minutes: Time window for coordinated signals
        
        Returns:
            Dict with created alert configuration
        """
        try:
            condition_id = f"multi_{strategy_execution_id}_{netuid}_{int(time.time())}"
            timeframe_alerts = []
            
            # Create individual timeframe alerts
            for timeframe in timeframes:
                alert_id = f"tf_{timeframe}_{netuid}_{condition_id}"
                
                # Get timeframe-specific conditions
                tf_conditions = price_conditions.get(timeframe, price_conditions.get("default", {}))
                
                timeframe_alert = TimeframeAlert(
                    alert_id=alert_id,
                    netuid=netuid,
                    timeframe=timeframe,
                    alert_type="price_change",
                    conditions=tf_conditions,
                    strategy_execution_id=strategy_execution_id,
                    cooldown_minutes=self._get_timeframe_cooldown(timeframe)
                )
                
                timeframe_alerts.append(timeframe_alert)
                self._timeframe_alerts[alert_id] = timeframe_alert
                
                # Save to database
                self._save_timeframe_alert(timeframe_alert)
            
            # Create multi-timeframe condition
            multi_condition = MultiTimeframeCondition(
                condition_id=condition_id,
                strategy_execution_id=strategy_execution_id,
                required_timeframes=timeframes,
                coordination_window_minutes=coordination_window_minutes,
                timeframe_alerts=timeframe_alerts
            )
            
            self._multi_conditions[condition_id] = multi_condition
            self._save_multi_condition(multi_condition)
            
            logger.info(f"Created multi-timeframe alert {condition_id} for strategy {strategy_execution_id}")
            
            return {
                "success": True,
                "condition_id": condition_id,
                "strategy_execution_id": strategy_execution_id,
                "timeframes": timeframes,
                "alert_count": len(timeframe_alerts),
                "coordination_window_minutes": coordination_window_minutes
            }
            
        except Exception as e:
            logger.error(f"Error creating multi-timeframe alert: {e}")
            return {"success": False, "error": str(e)}
    
    def _get_timeframe_cooldown(self, timeframe: str) -> int:
        """Get appropriate cooldown for timeframe."""
        cooldowns = {
            "1m": 2,
            "5m": 5,
            "15m": 10,
            "30m": 15,
            "1h": 30
        }
        return cooldowns.get(timeframe, 5)
    
    def start_monitoring(self):
        """Start the multi-timeframe alert monitoring service."""
        if self._running:
            return {"success": False, "error": "Service already running"}
        
        self._running = True
        self._thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._thread.start()
        
        logger.info("Multi-timeframe alert monitoring started")
        return {"success": True, "message": "Multi-timeframe alert monitoring started"}
    
    def stop_monitoring(self):
        """Stop the multi-timeframe alert monitoring service."""
        if not self._running:
            return {"success": False, "error": "Service not running"}
        
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        
        logger.info("Multi-timeframe alert monitoring stopped")
        return {"success": True, "message": "Multi-timeframe alert monitoring stopped"}
    
    def _monitoring_loop(self):
        """Main monitoring loop for multi-timeframe alerts."""
        while self._running:
            try:
                self._check_timeframe_conditions()
                self._check_coordinated_conditions()
                self._cleanup_expired_conditions()
                
            except Exception as e:
                logger.error(f"Error in multi-timeframe monitoring loop: {e}")
            
            time.sleep(self.check_interval)
    
    def _check_timeframe_conditions(self):
        """Check individual timeframe alert conditions."""
        try:
            from tools.tools_subnet_data import get_live_subnet_data
            
            # Get current market data
            live_data_result = get_live_subnet_data.invoke({})
            if not live_data_result.get("success"):
                return
            
            subnets_data = live_data_result.get("subnets", [])
            subnet_prices = {s["netuid"]: s.get("emission_per_tao", 0) for s in subnets_data}
            
            for alert_id, alert in self._timeframe_alerts.items():
                if alert.strategy_execution_id is None:
                    continue
                
                # Check cooldown
                if self._is_in_cooldown(alert):
                    continue
                
                # Check price conditions
                if self._check_price_condition(alert, subnet_prices):
                    self._trigger_timeframe_alert(alert_id, subnet_prices)
                    
        except Exception as e:
            logger.error(f"Error checking timeframe conditions: {e}")
    
    def _check_price_condition(self, alert: TimeframeAlert, current_prices: Dict[int, float]) -> bool:
        """Check if price conditions are met for a timeframe alert."""
        try:
            current_price = current_prices.get(alert.netuid)
            if current_price is None:
                return False
            
            conditions = alert.conditions
            
            # Price change threshold
            if "price_change_percent" in conditions:
                threshold = conditions["price_change_percent"]
                # For now, use a simple random trigger for testing
                # In production, this would compare against historical data
                import random
                simulated_change = (random.random() - 0.5) * 10  # -5% to +5%
                
                if abs(simulated_change) >= abs(threshold):
                    logger.info(f"Price condition met for {alert.netuid} on {alert.timeframe}: {simulated_change:.2f}%")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking price condition: {e}")
            return False
    
    def _trigger_timeframe_alert(self, alert_id: str, trigger_data: Dict[str, Any]):
        """Trigger a timeframe alert and check for coordination."""
        try:
            alert = self._timeframe_alerts[alert_id]
            alert.last_triggered = datetime.now().isoformat()
            alert.trigger_count += 1
            
            # Save trigger to database
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO timeframe_triggers 
                    (alert_id, trigger_time, trigger_data, processed)
                    VALUES (?, ?, ?, ?)
                """, (
                    alert_id,
                    alert.last_triggered,
                    json.dumps(trigger_data),
                    False
                ))
                conn.commit()
            
            logger.info(f"Timeframe alert triggered: {alert_id} ({alert.timeframe})")
            
            # Update alert in database
            self._save_timeframe_alert(alert)
            
        except Exception as e:
            logger.error(f"Error triggering timeframe alert: {e}")
    
    def _check_coordinated_conditions(self):
        """Check if multi-timeframe conditions are met for strategy execution."""
        try:
            for condition_id, condition in self._multi_conditions.items():
                if condition.status != "monitoring":
                    continue
                
                # Check if all required timeframes have triggered within the coordination window
                if self._check_coordination_window(condition):
                    self._execute_coordinated_strategy(condition_id)
                    
        except Exception as e:
            logger.error(f"Error checking coordinated conditions: {e}")
    
    def _check_coordination_window(self, condition: MultiTimeframeCondition) -> bool:
        """Check if all required timeframes have triggered within the coordination window."""
        try:
            now = datetime.now()
            window_start = now - timedelta(minutes=condition.coordination_window_minutes)
            
            required_timeframes = set(condition.required_timeframes)
            triggered_timeframes = set()
            
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                
                for alert in condition.timeframe_alerts:
                    cursor.execute("""
                        SELECT COUNT(*) FROM timeframe_triggers
                        WHERE alert_id = ? AND trigger_time >= ? AND processed = FALSE
                    """, (alert.alert_id, window_start.isoformat()))
                    
                    count = cursor.fetchone()[0]
                    if count > 0:
                        triggered_timeframes.add(alert.timeframe)
            
            # Check if all required timeframes have triggered
            if required_timeframes.issubset(triggered_timeframes):
                logger.info(f"Coordinated condition met for {condition.condition_id}: {triggered_timeframes}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking coordination window: {e}")
            return False
    
    def _execute_coordinated_strategy(self, condition_id: str):
        """Execute strategy when coordinated multi-timeframe conditions are met."""
        try:
            condition = self._multi_conditions[condition_id]
            condition.status = "triggered"
            
            # Mark triggers as processed
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                for alert in condition.timeframe_alerts:
                    cursor.execute("""
                        UPDATE timeframe_triggers 
                        SET processed = TRUE, coordinated = TRUE
                        WHERE alert_id = ? AND processed = FALSE
                    """, (alert.alert_id,))
                
                # Update condition status
                cursor.execute("""
                    UPDATE multi_timeframe_conditions
                    SET status = 'triggered', triggered_at = ?
                    WHERE condition_id = ?
                """, (datetime.now().isoformat(), condition_id))
                
                conn.commit()
            
            # Execute the strategy
            from tools.tools_strategy_automation import execute_strategy_now
            
            execution_result = execute_strategy_now.invoke({
                "execution_id": condition.strategy_execution_id
            })
            
            if execution_result.get("success"):
                condition.status = "executed"
                logger.info(f"Successfully executed coordinated strategy {condition.strategy_execution_id}")
            else:
                condition.status = "failed"
                logger.error(f"Failed to execute coordinated strategy: {execution_result.get('error')}")
            
            # Update final status
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE multi_timeframe_conditions
                    SET status = ?, executed_at = ?
                    WHERE condition_id = ?
                """, (condition.status, datetime.now().isoformat(), condition_id))
                conn.commit()
            
            # Notify callbacks
            for callback in self._execution_callbacks:
                try:
                    callback({
                        "condition_id": condition_id,
                        "strategy_execution_id": condition.strategy_execution_id,
                        "timeframes": condition.required_timeframes,
                        "result": execution_result,
                        "timestamp": datetime.now().isoformat()
                    })
                except Exception as e:
                    logger.error(f"Error in execution callback: {e}")
            
        except Exception as e:
            logger.error(f"Error executing coordinated strategy: {e}")
    
    def _cleanup_expired_conditions(self):
        """Clean up expired multi-timeframe conditions."""
        try:
            now = datetime.now()
            
            for condition_id, condition in list(self._multi_conditions.items()):
                if condition.status in ["executed", "failed"]:
                    continue
                
                # Check if condition has expired (24 hours old)
                condition_age = now - datetime.fromisoformat(condition.created_at)
                if condition_age > timedelta(hours=24):
                    condition.status = "expired"
                    self._save_multi_condition(condition)
                    logger.info(f"Multi-timeframe condition expired: {condition_id}")
                    
        except Exception as e:
            logger.error(f"Error cleaning up expired conditions: {e}")
    
    def _is_in_cooldown(self, alert: TimeframeAlert) -> bool:
        """Check if alert is in cooldown period."""
        if not alert.last_triggered:
            return False
        
        last_trigger = datetime.fromisoformat(alert.last_triggered)
        cooldown_end = last_trigger + timedelta(minutes=alert.cooldown_minutes)
        
        return datetime.now() < cooldown_end
    
    def _save_timeframe_alert(self, alert: TimeframeAlert):
        """Save timeframe alert to database."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO timeframe_alerts
                    (alert_id, netuid, timeframe, alert_type, conditions, 
                     strategy_execution_id, cooldown_minutes, created_at, 
                     last_triggered, trigger_count, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """, (
                    alert.alert_id,
                    alert.netuid,
                    alert.timeframe,
                    alert.alert_type,
                    json.dumps(alert.conditions),
                    alert.strategy_execution_id,
                    alert.cooldown_minutes,
                    alert.created_at,
                    alert.last_triggered,
                    alert.trigger_count
                ))
                conn.commit()
        except Exception as e:
            logger.error(f"Error saving timeframe alert: {e}")
    
    def _save_multi_condition(self, condition: MultiTimeframeCondition):
        """Save multi-timeframe condition to database."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO multi_timeframe_conditions
                    (condition_id, strategy_execution_id, required_timeframes,
                     coordination_window_minutes, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    condition.condition_id,
                    condition.strategy_execution_id,
                    json.dumps(condition.required_timeframes),
                    condition.coordination_window_minutes,
                    condition.status,
                    condition.created_at
                ))
                conn.commit()
        except Exception as e:
            logger.error(f"Error saving multi-condition: {e}")
    
    def _load_configurations(self):
        """Load existing configurations from database."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                
                # Load timeframe alerts
                cursor.execute("SELECT * FROM timeframe_alerts WHERE status = 'active'")
                for row in cursor.fetchall():
                    alert = TimeframeAlert(
                        alert_id=row[0],
                        netuid=row[1],
                        timeframe=row[2],
                        alert_type=row[3],
                        conditions=json.loads(row[4]),
                        strategy_execution_id=row[5],
                        cooldown_minutes=row[6],
                        created_at=row[7],
                        last_triggered=row[8],
                        trigger_count=row[9]
                    )
                    self._timeframe_alerts[alert.alert_id] = alert
                
                # Load multi-conditions
                cursor.execute("SELECT * FROM multi_timeframe_conditions WHERE status IN ('monitoring', 'triggered')")
                for row in cursor.fetchall():
                    condition = MultiTimeframeCondition(
                        condition_id=row[0],
                        strategy_execution_id=row[1],
                        required_timeframes=json.loads(row[2]),
                        coordination_window_minutes=row[3],
                        timeframe_alerts=[],  # Will be populated as needed
                        status=row[4],
                        created_at=row[5]
                    )
                    self._multi_conditions[condition.condition_id] = condition
                
                logger.info(f"Loaded {len(self._timeframe_alerts)} timeframe alerts and {len(self._multi_conditions)} multi-conditions")
                
        except Exception as e:
            logger.error(f"Error loading configurations: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status of multi-timeframe alert manager."""
        return {
            "running": self._running,
            "timeframe_alerts_count": len(self._timeframe_alerts),
            "multi_conditions_count": len(self._multi_conditions),
            "active_conditions": len([c for c in self._multi_conditions.values() if c.status == "monitoring"]),
            "check_interval": self.check_interval
        }

    # BaseService-compatible helpers
    def status(self) -> Dict[str, Any]:
        try:
            return self.get_status()
        except Exception:
            return {"running": False}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {
                "timeframe_alerts_count": int(st.get("timeframe_alerts_count", 0)),
                "multi_conditions_count": int(st.get("multi_conditions_count", 0)),
                "active_conditions": int(st.get("active_conditions", 0)),
            }
        except Exception:
            return {}
    
    def add_execution_callback(self, callback: Callable):
        """Add callback for strategy execution events."""
        self._execution_callbacks.append(callback)
    
    def get_recent_triggers(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent timeframe alert triggers."""
        try:
            with sqlite3.connect(self.alert_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT t.alert_id, t.trigger_time, t.trigger_data, t.coordinated, t.processed,
                           a.netuid, a.timeframe, a.strategy_execution_id
                    FROM timeframe_triggers t
                    JOIN timeframe_alerts a ON t.alert_id = a.alert_id
                    ORDER BY t.trigger_time DESC
                    LIMIT ?
                """, (limit,))
                
                triggers = []
                for row in cursor.fetchall():
                    triggers.append({
                        "alert_id": row[0],
                        "trigger_time": row[1],
                        "trigger_data": json.loads(row[2]) if row[2] else {},
                        "coordinated": bool(row[3]),
                        "processed": bool(row[4]),
                        "netuid": row[5],
                        "timeframe": row[6],
                        "strategy_execution_id": row[7]
                    })
                
                return triggers
                
        except Exception as e:
            logger.error(f"Error getting recent triggers: {e}")
            return []


# Global instance
_multi_timeframe_manager = None

def get_multi_timeframe_manager() -> MultiTimeframeAlertManager:
    """Get or create global multi-timeframe alert manager instance."""
    global _multi_timeframe_manager
    if _multi_timeframe_manager is None:
        _multi_timeframe_manager = MultiTimeframeAlertManager()
    return _multi_timeframe_manager

def start_multi_timeframe_monitoring():
    """Start multi-timeframe alert monitoring service."""
    manager = get_multi_timeframe_manager()
    return manager.start_monitoring()

def stop_multi_timeframe_monitoring():
    """Stop multi-timeframe alert monitoring service."""
    manager = get_multi_timeframe_manager()
    return manager.stop_monitoring()
