"""
Alert Tools - Comprehensive alert processing, routing, and notification management toolkit providing multi-channel alerting, threshold monitoring, and automated response capabilities. Supports Discord integration, alert aggregation, and intelligent routing based on alert severity and type.

Core Functions:
- process_alert_payload
- route_alert_to_agents
- format_discord_embed
- generate_quick_summary
- manage_alert_thresholds
- aggregate_similar_alerts
- escalate_critical_alerts
- log_alert_activity
- validate_alert_data
- send_notification
- create_alert_report
- configure_alert_channels
- track_alert_resolution
- analyze_alert_patterns

LangChain Tools:
- process_alert_payload()
- route_alert_to_agents()
- format_discord_embed()
- generate_quick_summary()
- manage_alert_thresholds()
- aggregate_similar_alerts()
- escalate_critical_alerts()
- log_alert_activity()
- validate_alert_data()
- send_notification()
- create_alert_report()
- configure_alert_channels()
- track_alert_resolution()
- analyze_alert_patterns()

Type: Specialized
Status: Production
Priority: High
Used by: alert_agent, orchestrator_agent, analysis_agent, decision_agent


Documentation: tools_alerts.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with alert payload structure and routing rules
# - Return value specifications with notification status and routing results
# - Usage examples for different alert types and severity levels
# - Error handling for notification failures and routing issues
# - Performance considerations for high-volume alert processing
# - Security considerations for alert data and notification channels
# - Integration patterns with external monitoring systems


from config.logging_config import get_logger
import json
import sqlite3
import subprocess
import os
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from langchain_core.tools import tool as _lc_tool

from config.logging_config import log_tool_wrapper

logger = get_logger(__name__, extra={"service": "alerts"})


class AlertManager:
    """Manager for alert database operations"""
    
    def __init__(self, db_path: str = "data/alerts/alerts.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    def get_connection(self):
        """Get database connection"""
        return sqlite3.connect(self.db_path)


# Initialize alert manager
alert_manager = AlertManager()


@_lc_tool
@log_tool_wrapper("create_alert_rule")
def create_alert_rule(
    name: str,
    rule_type: str,
    conditions: Dict[str, Any],
    notification_channels: List[str],
    cooldown_minutes: int = 60
) -> Dict[str, Any]:
    """
    Create a new alert rule for market monitoring.
    
    Args:
        name: Human-readable name for the alert rule
        rule_type: Type of alert - "price_change", "volume_spike", "subnet_performance"
        conditions: Alert conditions specific to rule type
        notification_channels: List of channels - ["discord", "telegram", "console"]
        cooldown_minutes: Minutes to wait between repeated alerts (default: 60)
    
    Returns:
        Dict with success status and created rule information
    """
    try:
        # Validate rule type
        valid_types = ["price_change", "volume_spike", "subnet_performance"]
        if rule_type not in valid_types:
            return {
                "success": False,
                "error": f"Invalid rule_type. Must be one of: {valid_types}",
                "message": f"Rule type '{rule_type}' is not supported"
            }
        
        # Validate notification channels
        valid_channels = ["discord", "telegram", "console"]
        invalid_channels = [ch for ch in notification_channels if ch not in valid_channels]
        if invalid_channels:
            return {
                "success": False,
                "error": f"Invalid notification channels: {invalid_channels}",
                "message": f"Valid channels are: {valid_channels}"
            }
        
        # Generate unique ID
        rule_id = str(uuid.uuid4())
        created_at = datetime.now().isoformat()
        
        # Save to database
        with alert_manager.get_connection() as conn:
            conn.execute('''
                INSERT INTO alert_rules 
                (id, name, rule_type, conditions, notification_channels, 
                 cooldown_minutes, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                rule_id,
                name,
                rule_type,
                json.dumps(conditions),
                json.dumps(notification_channels),
                cooldown_minutes,
                True,  # Active by default
                created_at
            ))
            conn.commit()
        
        logger.info(f"Created alert rule: {name} ({rule_type})")
        
        return {
            "success": True,
            "rule_id": rule_id,
            "rule_data": {
                "id": rule_id,
                "name": name,
                "rule_type": rule_type,
                "conditions": conditions,
                "notification_channels": notification_channels,
                "cooldown_minutes": cooldown_minutes,
                "is_active": True,
                "created_at": created_at
            },
            "message": f"Successfully created alert rule '{name}' with ID {rule_id}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to create alert rule: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("list_alert_rules")
def list_alert_rules(active_only: bool = True) -> Dict[str, Any]:
    """
    List all alert rules with their configurations.
    
    Args:
        active_only: Only show active rules (default: True)
    
    Returns:
        Dict containing list of alert rules and their details
    """
    try:
        with alert_manager.get_connection() as conn:
            if active_only:
                cursor = conn.execute('''
                    SELECT id, name, rule_type, conditions, notification_channels,
                           cooldown_minutes, is_active, created_at, last_triggered
                    FROM alert_rules 
                    WHERE is_active = 1
                    ORDER BY created_at DESC
                ''')
            else:
                cursor = conn.execute('''
                    SELECT id, name, rule_type, conditions, notification_channels,
                           cooldown_minutes, is_active, created_at, last_triggered
                    FROM alert_rules 
                    ORDER BY created_at DESC
                ''')
            
            rules = []
            for row in cursor.fetchall():
                rules.append({
                    "id": row[0],
                    "name": row[1],
                    "rule_type": row[2],
                    "conditions": json.loads(row[3]),
                    "notification_channels": json.loads(row[4]),
                    "cooldown_minutes": row[5],
                    "is_active": bool(row[6]),
                    "created_at": row[7],
                    "last_triggered": row[8]
                })
        
        return {
            "success": True,
            "rules": rules,
            "total_count": len(rules),
            "active_count": sum(1 for r in rules if r["is_active"]),
            "message": f"Found {len(rules)} alert rules" + (" (active only)" if active_only else "")
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to list alert rules: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("update_alert_rule")
def update_alert_rule(
    rule_id: str,
    name: Optional[str] = None,
    conditions: Optional[Dict[str, Any]] = None,
    notification_channels: Optional[List[str]] = None,
    cooldown_minutes: Optional[int] = None,
    is_active: Optional[bool] = None
) -> Dict[str, Any]:
    """
    Update an existing alert rule.
    
    Args:
        rule_id: ID of the rule to update
        name: New name (optional)
        conditions: New conditions (optional)
        notification_channels: New notification channels (optional)
        cooldown_minutes: New cooldown period (optional)
        is_active: Enable/disable the rule (optional)
    
    Returns:
        Dict with success status and updated rule information
    """
    try:
        # Check if rule exists
        with alert_manager.get_connection() as conn:
            cursor = conn.execute('SELECT * FROM alert_rules WHERE id = ?', (rule_id,))
            existing_rule = cursor.fetchone()
            
            if not existing_rule:
                return {
                    "success": False,
                    "error": "Rule not found",
                    "message": f"Alert rule with ID {rule_id} does not exist"
                }
            
            # Build update query dynamically
            updates = []
            params = []
            
            if name is not None:
                updates.append("name = ?")
                params.append(name)
            
            if conditions is not None:
                updates.append("conditions = ?")
                params.append(json.dumps(conditions))
            
            if notification_channels is not None:
                # Validate channels
                valid_channels = ["discord", "telegram", "console"]
                invalid_channels = [ch for ch in notification_channels if ch not in valid_channels]
                if invalid_channels:
                    return {
                        "success": False,
                        "error": f"Invalid notification channels: {invalid_channels}",
                        "message": f"Valid channels are: {valid_channels}"
                    }
                updates.append("notification_channels = ?")
                params.append(json.dumps(notification_channels))
            
            if cooldown_minutes is not None:
                updates.append("cooldown_minutes = ?")
                params.append(cooldown_minutes)
            
            if is_active is not None:
                updates.append("is_active = ?")
                params.append(is_active)
            
            if not updates:
                return {
                    "success": False,
                    "error": "No updates provided",
                    "message": "At least one field must be provided for update"
                }
            
            # Add updated timestamp
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(rule_id)
            
            # Execute update
            query = f"UPDATE alert_rules SET {', '.join(updates)} WHERE id = ?"
            conn.execute(query, params)
            conn.commit()
            
            # Get updated rule
            cursor = conn.execute('''
                SELECT id, name, rule_type, conditions, notification_channels,
                       cooldown_minutes, is_active, created_at, last_triggered
                FROM alert_rules WHERE id = ?
            ''', (rule_id,))
            
            updated_rule = cursor.fetchone()
            rule_data = {
                "id": updated_rule[0],
                "name": updated_rule[1],
                "rule_type": updated_rule[2],
                "conditions": json.loads(updated_rule[3]),
                "notification_channels": json.loads(updated_rule[4]),
                "cooldown_minutes": updated_rule[5],
                "is_active": bool(updated_rule[6]),
                "created_at": updated_rule[7],
                "last_triggered": updated_rule[8]
            }
        
        logger.info(f"Updated alert rule: {rule_data['name']} ({rule_id})")
        
        return {
            "success": True,
            "rule_data": rule_data,
            "message": f"Successfully updated alert rule '{rule_data['name']}'"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to update alert rule: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("delete_alert_rule")
def delete_alert_rule(rule_id: str) -> Dict[str, Any]:
    """
    Delete an alert rule.
    
    Args:
        rule_id: ID of the rule to delete
    
    Returns:
        Dict with success status and deletion confirmation
    """
    try:
        with alert_manager.get_connection() as conn:
            # Check if rule exists and get name
            cursor = conn.execute('SELECT name FROM alert_rules WHERE id = ?', (rule_id,))
            rule = cursor.fetchone()
            
            if not rule:
                return {
                    "success": False,
                    "error": "Rule not found",
                    "message": f"Alert rule with ID {rule_id} does not exist"
                }
            
            rule_name = rule[0]
            
            # Delete the rule
            conn.execute('DELETE FROM alert_rules WHERE id = ?', (rule_id,))
            
            # Also delete related notifications
            conn.execute('DELETE FROM alert_notifications WHERE alert_rule_id = ?', (rule_id,))
            
            conn.commit()
        
        logger.info(f"Deleted alert rule: {rule_name} ({rule_id})")
        
        return {
            "success": True,
            "deleted_rule_name": rule_name,
            "message": f"Successfully deleted alert rule '{rule_name}'"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to delete alert rule: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_alert_service_status")
def get_alert_service_status() -> Dict[str, Any]:
    """
    Get status of the alert service including recent activity.
    
    Returns:
        Dict containing service status, statistics, and recent alerts
    """
    try:
        # Check if service is running
        pid_file = ".alert_service.pid"
        is_running = False
        pid = None
        
        if os.path.exists(pid_file):
            try:
                with open(pid_file, 'r') as f:
                    pid = int(f.read().strip())
                os.kill(pid, 0)  # Check if process exists
                is_running = True
            except (OSError, ValueError):
                is_running = False
                if os.path.exists(pid_file):
                    os.remove(pid_file)
        
        # Get database statistics
        with alert_manager.get_connection() as conn:
            # Count active rules
            cursor = conn.execute('SELECT COUNT(*) FROM alert_rules WHERE is_active = 1')
            active_rules_count = cursor.fetchone()[0]
            
            # Count recent snapshots (last hour)
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            cursor = conn.execute('SELECT COUNT(*) FROM market_snapshots WHERE timestamp >= ?', (one_hour_ago,))
            recent_snapshots = cursor.fetchone()[0]
            
            # Count recent notifications (last 24 hours)
            one_day_ago = (datetime.now() - timedelta(hours=24)).isoformat()
            cursor = conn.execute('SELECT COUNT(*) FROM alert_notifications WHERE created_at >= ?', (one_day_ago,))
            recent_notifications = cursor.fetchone()[0]
            
            # Get latest snapshot
            cursor = conn.execute('SELECT timestamp, tao_price FROM market_snapshots ORDER BY timestamp DESC LIMIT 1')
            latest_snapshot = cursor.fetchone()
        
        return {
            "success": True,
            "service_status": {
                "is_running": is_running,
                "pid": pid,
                "database_path": alert_manager.db_path
            },
            "statistics": {
                "active_alert_rules": active_rules_count,
                "recent_snapshots_1h": recent_snapshots,
                "recent_notifications_24h": recent_notifications,
                "latest_snapshot": {
                    "timestamp": latest_snapshot[0] if latest_snapshot else None,
                    "tao_price": latest_snapshot[1] if latest_snapshot else None
                } if latest_snapshot else None
            },
            "message": f"Alert service {'running' if is_running else 'stopped'} - {active_rules_count} active rules, {recent_snapshots} snapshots in last hour"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get alert service status: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("start_alert_service")
def start_alert_service() -> Dict[str, Any]:
    """
    Start the alert service background process.
    
    Returns:
        Dict with success status and service startup information
    """
    try:
        # Check if already running
        status = get_alert_service_status()
        if status.get("service_status", {}).get("is_running", False):
            return {
                "success": False,
                "message": "Alert service is already running",
                "current_status": status
            }
        
        # Start the service
        result = subprocess.run(
            ["./start_alert_service.sh", "start"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            time.sleep(2)  # Wait for startup
            new_status = get_alert_service_status()
            
            return {
                "success": True,
                "startup_output": result.stdout,
                "current_status": new_status,
                "message": "Alert service started successfully"
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "startup_output": result.stdout,
                "message": f"Failed to start alert service: {result.stderr}"
            }
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Startup timeout",
            "message": "Alert service startup timed out after 30 seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to start alert service: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("stop_alert_service")
def stop_alert_service() -> Dict[str, Any]:
    """
    Stop the alert service background process.
    
    Returns:
        Dict with success status and service shutdown information
    """
    try:
        # Check if running
        status = get_alert_service_status()
        if not status.get("service_status", {}).get("is_running", False):
            return {
                "success": False,
                "message": "Alert service is not running",
                "current_status": status
            }
        
        # Stop the service
        result = subprocess.run(
            ["./start_alert_service.sh", "stop"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            return {
                "success": True,
                "shutdown_output": result.stdout,
                "message": "Alert service stopped successfully"
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "shutdown_output": result.stdout,
                "message": f"Failed to stop alert service: {result.stderr}"
            }
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Shutdown timeout",
            "message": "Alert service shutdown timed out after 30 seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to stop alert service: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_recent_alerts")
def get_recent_alerts(hours: int = 24, limit: int = 20) -> Dict[str, Any]:
    """
    Get recent alert notifications and their details.
    
    Args:
        hours: Number of hours to look back (default: 24)
        limit: Maximum number of alerts to return (default: 20)
    
    Returns:
        Dict containing recent alert notifications
    """
    try:
        cutoff_time = (datetime.now() - timedelta(hours=hours)).isoformat()
        
        with alert_manager.get_connection() as conn:
            cursor = conn.execute('''
                SELECT an.id, an.alert_rule_id, an.message, an.channels_sent, 
                       an.trigger_data, an.created_at, ar.name, ar.rule_type
                FROM alert_notifications an
                JOIN alert_rules ar ON an.alert_rule_id = ar.id
                WHERE an.created_at >= ?
                ORDER BY an.created_at DESC
                LIMIT ?
            ''', (cutoff_time, limit))
            
            alerts = []
            for row in cursor.fetchall():
                alerts.append({
                    "id": row[0],
                    "alert_rule_id": row[1],
                    "message": row[2],
                    "channels_sent": json.loads(row[3]),
                    "trigger_data": json.loads(row[4]),
                    "created_at": row[5],
                    "rule_name": row[6],
                    "rule_type": row[7]
                })
        
        return {
            "success": True,
            "alerts": alerts,
            "total_count": len(alerts),
            "time_period_hours": hours,
            "message": f"Found {len(alerts)} alert notifications in the last {hours} hours"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get recent alerts: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_price_change_alert")
def create_price_change_alert(
    name: str,
    threshold_percent: float,
    timeframe_minutes: int = 60,
    direction: str = "both",
    notification_channels: List[str] = ["console"],
    cooldown_minutes: int = 60
) -> Dict[str, Any]:
    """
    Create a price change alert rule (convenience function).
    
    Args:
        name: Name for the alert rule
        threshold_percent: Price change threshold (e.g., 5.0 for 5%)
        timeframe_minutes: Time window to check for changes (default: 60)
        direction: "up", "down", or "both" (default: "both")
        notification_channels: List of notification channels (default: ["console"])
        cooldown_minutes: Cooldown period between alerts (default: 60)
    
    Returns:
        Dict with success status and created rule information
    """
    conditions = {
        "threshold_percent": threshold_percent,
        "timeframe_minutes": timeframe_minutes,
        "direction": direction
    }
    
    return create_alert_rule(
        name=name,
        rule_type="price_change",
        conditions=conditions,
        notification_channels=notification_channels,
        cooldown_minutes=cooldown_minutes
    )


@_lc_tool
@log_tool_wrapper("create_volume_spike_alert")
def create_volume_spike_alert(
    name: str,
    multiplier_threshold: float = 2.0,
    baseline_hours: int = 24,
    notification_channels: List[str] = ["console"],
    cooldown_minutes: int = 120
) -> Dict[str, Any]:
    """
    Create a volume spike alert rule (convenience function).
    
    Args:
        name: Name for the alert rule
        multiplier_threshold: Volume multiplier threshold (e.g., 2.0 for 2x increase)
        baseline_hours: Hours to calculate baseline volume (default: 24)
        notification_channels: List of notification channels (default: ["console"])
        cooldown_minutes: Cooldown period between alerts (default: 120)
    
    Returns:
        Dict with success status and created rule information
    """
    conditions = {
        "multiplier_threshold": multiplier_threshold,
        "baseline_hours": baseline_hours
    }
    
    return create_alert_rule(
        name=name,
        rule_type="volume_spike",
        conditions=conditions,
        notification_channels=notification_channels,
        cooldown_minutes=cooldown_minutes
    )


# Export all tools for agent binding
__all__ = [
    "create_alert_rule",
    "list_alert_rules",
    "update_alert_rule",
    "delete_alert_rule",
    "get_alert_service_status",
    "start_alert_service",
    "stop_alert_service",
    "get_recent_alerts",
    "create_price_change_alert",
    "create_volume_spike_alert"
]
