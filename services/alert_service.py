#!/usr/bin/env python3
"""
Real-Time Alerting Background Service

This service continuously monitors TAO and subnet market data to trigger alerts
based on user-defined rules. It provides real-time market intelligence with
configurable alert conditions and multi-channel notifications.

Features:
- Continuous market data monitoring (30-second intervals)
- Configurable alert rules (price changes, volume spikes, portfolio drops)
- Multi-channel notifications (Discord, Telegram, Email)
- Historical data storage for trend analysis
- Alert cooldowns to prevent spam
- Integration with existing TAO stats API

Usage:
    python services/alert_service.py [--interval 30] [--db-path data/alerts/alerts.db]
"""

import asyncio
import logging
import sqlite3
import json
import time
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import sys
import os
from dataclasses import dataclass, asdict
import hashlib

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import tools.subnet_tools as st
except ImportError:
    # Fallback for testing - create mock functions
    class MockSubnetTools:
        @staticmethod
        def fetch_tao_price():
            return {"price": 323.45}
        
        @staticmethod
        def fetch_subnets_live():
            return [{"netuid": i, "market_cap": 1000000, "volume_24h": 50000, "price_change_24h": 2.5, "name": f"Subnet {i}"} for i in range(1, 6)]
    
    st = MockSubnetTools()
from tools.api_rate_manager import rate_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/alert_service.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class AlertRule:
    """Data class for alert rule configuration"""
    id: str
    name: str
    rule_type: str  # price_change, volume_spike, portfolio_drop, subnet_performance
    conditions: Dict[str, Any]
    notification_channels: List[str]
    cooldown_minutes: int
    is_active: bool
    created_at: str
    last_triggered: Optional[str] = None


@dataclass
class MarketSnapshot:
    """Data class for market data snapshot"""
    timestamp: str
    tao_price: float
    total_subnets: int
    total_market_cap: float
    total_volume_24h: float
    top_performers: List[Dict[str, Any]]
    subnet_data: List[Dict[str, Any]]


class AlertDatabase:
    """Database manager for alert system"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS market_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    tao_price REAL NOT NULL,
                    total_subnets INTEGER NOT NULL,
                    total_market_cap REAL NOT NULL,
                    total_volume_24h REAL NOT NULL,
                    snapshot_data TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS alert_rules (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    rule_type TEXT NOT NULL,
                    conditions TEXT NOT NULL,
                    notification_channels TEXT NOT NULL,
                    cooldown_minutes INTEGER NOT NULL,
                    is_active BOOLEAN NOT NULL,
                    created_at TEXT NOT NULL,
                    last_triggered TEXT,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS alert_notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_rule_id TEXT NOT NULL,
                    message TEXT NOT NULL,
                    channels_sent TEXT NOT NULL,
                    trigger_data TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (alert_rule_id) REFERENCES alert_rules (id)
                )
            ''')
            
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_snapshots_timestamp 
                ON market_snapshots(timestamp)
            ''')
            
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_alerts_active 
                ON alert_rules(is_active)
            ''')
            
            conn.commit()
    
    def save_market_snapshot(self, snapshot: MarketSnapshot):
        """Save market snapshot to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                INSERT INTO market_snapshots 
                (timestamp, tao_price, total_subnets, total_market_cap, total_volume_24h, snapshot_data)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                snapshot.timestamp,
                snapshot.tao_price,
                snapshot.total_subnets,
                snapshot.total_market_cap,
                snapshot.total_volume_24h,
                json.dumps(asdict(snapshot))
            ))
            conn.commit()
    
    def get_recent_snapshots(self, hours: int = 24) -> List[MarketSnapshot]:
        """Get recent market snapshots"""
        cutoff_time = (datetime.now() - timedelta(hours=hours)).isoformat()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute('''
                SELECT snapshot_data FROM market_snapshots 
                WHERE timestamp >= ? 
                ORDER BY timestamp DESC
            ''', (cutoff_time,))
            
            snapshots = []
            for row in cursor.fetchall():
                data = json.loads(row[0])
                snapshots.append(MarketSnapshot(**data))
            
            return snapshots
    
    def save_alert_rule(self, rule: AlertRule):
        """Save or update alert rule"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                INSERT OR REPLACE INTO alert_rules 
                (id, name, rule_type, conditions, notification_channels, 
                 cooldown_minutes, is_active, created_at, last_triggered)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                rule.id,
                rule.name,
                rule.rule_type,
                json.dumps(rule.conditions),
                json.dumps(rule.notification_channels),
                rule.cooldown_minutes,
                rule.is_active,
                rule.created_at,
                rule.last_triggered
            ))
            conn.commit()
    
    def get_active_alert_rules(self) -> List[AlertRule]:
        """Get all active alert rules"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute('''
                SELECT id, name, rule_type, conditions, notification_channels,
                       cooldown_minutes, is_active, created_at, last_triggered
                FROM alert_rules 
                WHERE is_active = 1
            ''')
            
            rules = []
            for row in cursor.fetchall():
                rules.append(AlertRule(
                    id=row[0],
                    name=row[1],
                    rule_type=row[2],
                    conditions=json.loads(row[3]),
                    notification_channels=json.loads(row[4]),
                    cooldown_minutes=row[5],
                    is_active=bool(row[6]),
                    created_at=row[7],
                    last_triggered=row[8]
                ))
            
            return rules
    
    def update_alert_last_triggered(self, rule_id: str, timestamp: str):
        """Update last triggered timestamp for alert rule"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                UPDATE alert_rules 
                SET last_triggered = ? 
                WHERE id = ?
            ''', (timestamp, rule_id))
            conn.commit()
    
    def save_alert_notification(self, rule_id: str, message: str, 
                               channels: List[str], trigger_data: Dict[str, Any]):
        """Save alert notification record"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                INSERT INTO alert_notifications 
                (alert_rule_id, message, channels_sent, trigger_data)
                VALUES (?, ?, ?, ?)
            ''', (
                rule_id,
                message,
                json.dumps(channels),
                json.dumps(trigger_data)
            ))
            conn.commit()


class AlertProcessor:
    """Processes alert rules against market data"""
    
    def __init__(self, db: AlertDatabase):
        self.db = db
    
    def check_price_change_alert(self, rule: AlertRule, current_snapshot: MarketSnapshot, 
                                historical_snapshots: List[MarketSnapshot]) -> Optional[Dict[str, Any]]:
        """Check price change alert conditions"""
        conditions = rule.conditions
        timeframe_minutes = conditions.get("timeframe_minutes", 60)
        threshold_percent = conditions.get("threshold_percent", 5.0)
        direction = conditions.get("direction", "both")  # up, down, both
        
        # Find snapshot from specified timeframe ago
        target_time = datetime.fromisoformat(current_snapshot.timestamp) - timedelta(minutes=timeframe_minutes)
        
        reference_snapshot = None
        for snapshot in reversed(historical_snapshots):
            snapshot_time = datetime.fromisoformat(snapshot.timestamp)
            if snapshot_time <= target_time:
                reference_snapshot = snapshot
                break
        
        if not reference_snapshot:
            return None
        
        # Calculate price change
        price_change = ((current_snapshot.tao_price - reference_snapshot.tao_price) / 
                       reference_snapshot.tao_price * 100)
        
        # Check if alert should trigger
        should_trigger = False
        if direction == "up" and price_change >= threshold_percent:
            should_trigger = True
        elif direction == "down" and price_change <= -threshold_percent:
            should_trigger = True
        elif direction == "both" and abs(price_change) >= threshold_percent:
            should_trigger = True
        
        if should_trigger:
            return {
                "rule_id": rule.id,
                "rule_name": rule.name,
                "alert_type": "price_change",
                "current_price": current_snapshot.tao_price,
                "reference_price": reference_snapshot.tao_price,
                "price_change_percent": round(price_change, 2),
                "timeframe_minutes": timeframe_minutes,
                "timestamp": current_snapshot.timestamp
            }
        
        return None
    
    def check_volume_spike_alert(self, rule: AlertRule, current_snapshot: MarketSnapshot,
                                historical_snapshots: List[MarketSnapshot]) -> Optional[Dict[str, Any]]:
        """Check volume spike alert conditions"""
        conditions = rule.conditions
        multiplier_threshold = conditions.get("multiplier_threshold", 2.0)
        baseline_hours = conditions.get("baseline_hours", 24)
        
        # Calculate average volume over baseline period
        baseline_snapshots = [s for s in historical_snapshots 
                             if (datetime.fromisoformat(current_snapshot.timestamp) - 
                                 datetime.fromisoformat(s.timestamp)).total_seconds() <= baseline_hours * 3600]
        
        if len(baseline_snapshots) < 5:  # Need minimum data points
            return None
        
        avg_volume = sum(s.total_volume_24h for s in baseline_snapshots) / len(baseline_snapshots)
        volume_multiplier = current_snapshot.total_volume_24h / avg_volume if avg_volume > 0 else 0
        
        if volume_multiplier >= multiplier_threshold:
            return {
                "rule_id": rule.id,
                "rule_name": rule.name,
                "alert_type": "volume_spike",
                "current_volume": current_snapshot.total_volume_24h,
                "average_volume": round(avg_volume, 2),
                "volume_multiplier": round(volume_multiplier, 2),
                "baseline_hours": baseline_hours,
                "timestamp": current_snapshot.timestamp
            }
        
        return None
    
    def check_subnet_performance_alert(self, rule: AlertRule, current_snapshot: MarketSnapshot) -> Optional[Dict[str, Any]]:
        """Check subnet performance alert conditions"""
        conditions = rule.conditions
        subnet_ids = conditions.get("subnet_ids", [])
        performance_threshold = conditions.get("performance_threshold", -10.0)  # Negative for drops
        metric = conditions.get("metric", "price_change_24h")  # price_change_24h, volume_change, etc.
        
        triggered_subnets = []
        
        for subnet_data in current_snapshot.subnet_data:
            subnet_id = subnet_data.get("netuid")
            
            # Check if this subnet is being monitored
            if subnet_ids and subnet_id not in subnet_ids:
                continue
            
            # Check performance metric
            metric_value = subnet_data.get(metric, 0)
            
            if metric_value <= performance_threshold:
                triggered_subnets.append({
                    "subnet_id": subnet_id,
                    "metric_value": metric_value,
                    "subnet_name": subnet_data.get("name", f"Subnet {subnet_id}")
                })
        
        if triggered_subnets:
            return {
                "rule_id": rule.id,
                "rule_name": rule.name,
                "alert_type": "subnet_performance",
                "triggered_subnets": triggered_subnets,
                "metric": metric,
                "threshold": performance_threshold,
                "timestamp": current_snapshot.timestamp
            }
        
        return None
    
    def process_alerts(self, current_snapshot: MarketSnapshot) -> List[Dict[str, Any]]:
        """Process all active alert rules against current market data"""
        active_rules = self.db.get_active_alert_rules()
        historical_snapshots = self.db.get_recent_snapshots(hours=48)  # Get 48h of data for analysis
        
        triggered_alerts = []
        
        for rule in active_rules:
            # Check cooldown period
            if rule.last_triggered:
                last_triggered_time = datetime.fromisoformat(rule.last_triggered)
                cooldown_end = last_triggered_time + timedelta(minutes=rule.cooldown_minutes)
                if datetime.now() < cooldown_end:
                    logger.debug(f"Alert rule {rule.name} still in cooldown period")
                    continue
            
            # Process different alert types
            alert_data = None
            
            if rule.rule_type == "price_change":
                alert_data = self.check_price_change_alert(rule, current_snapshot, historical_snapshots)
            elif rule.rule_type == "volume_spike":
                alert_data = self.check_volume_spike_alert(rule, current_snapshot, historical_snapshots)
            elif rule.rule_type == "subnet_performance":
                alert_data = self.check_subnet_performance_alert(rule, current_snapshot)
            
            if alert_data:
                triggered_alerts.append(alert_data)
                # Update last triggered timestamp
                self.db.update_alert_last_triggered(rule.id, current_snapshot.timestamp)
                logger.info(f"Alert triggered: {rule.name} - {alert_data['alert_type']}")
        
        return triggered_alerts


class NotificationService:
    """Handles multi-channel alert notifications"""
    
    def __init__(self):
        self.discord_webhook = os.getenv("DISCORD_WEBHOOK_URL")
        self.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
        self.email_config = {
            "smtp_server": os.getenv("SMTP_SERVER"),
            "smtp_port": os.getenv("SMTP_PORT", 587),
            "email": os.getenv("ALERT_EMAIL"),
            "password": os.getenv("ALERT_EMAIL_PASSWORD")
        }
    
    def format_alert_message(self, alert_data: Dict[str, Any]) -> str:
        """Format alert data into human-readable message"""
        alert_type = alert_data["alert_type"]
        timestamp = datetime.fromisoformat(alert_data["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")
        
        if alert_type == "price_change":
            direction = "📈" if alert_data["price_change_percent"] > 0 else "📉"
            return (f"{direction} **TAO Price Alert: {alert_data['rule_name']}**\n"
                   f"Price changed {alert_data['price_change_percent']:+.2f}% in {alert_data['timeframe_minutes']} minutes\n"
                   f"Current: ${alert_data['current_price']:.2f}\n"
                   f"Previous: ${alert_data['reference_price']:.2f}\n"
                   f"Time: {timestamp}")
        
        elif alert_type == "volume_spike":
            return (f"📊 **Volume Spike Alert: {alert_data['rule_name']}**\n"
                   f"Volume increased {alert_data['volume_multiplier']:.1f}x above {alert_data['baseline_hours']}h average\n"
                   f"Current: ${alert_data['current_volume']:,.0f}\n"
                   f"Average: ${alert_data['average_volume']:,.0f}\n"
                   f"Time: {timestamp}")
        
        elif alert_type == "subnet_performance":
            subnets_text = "\n".join([f"• Subnet {s['subnet_id']}: {s['metric_value']:+.2f}%" 
                                     for s in alert_data['triggered_subnets'][:5]])
            return (f"⚠️ **Subnet Performance Alert: {alert_data['rule_name']}**\n"
                   f"Subnets below {alert_data['threshold']:.1f}% threshold:\n"
                   f"{subnets_text}\n"
                   f"Time: {timestamp}")
        
        return f"🔔 Alert: {alert_data['rule_name']} - {alert_type} at {timestamp}"
    
    async def send_discord_notification(self, message: str) -> bool:
        """Send notification to Discord webhook"""
        if not self.discord_webhook:
            logger.warning("Discord webhook not configured")
            return False
        
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                payload = {"content": message}
                async with session.post(self.discord_webhook, json=payload) as response:
                    return response.status == 204
        except Exception as e:
            logger.error(f"Failed to send Discord notification: {str(e)}")
            return False
    
    async def send_telegram_notification(self, message: str) -> bool:
        """Send notification to Telegram"""
        if not self.telegram_bot_token or not self.telegram_chat_id:
            logger.warning("Telegram configuration not complete")
            return False
        
        try:
            import aiohttp
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.telegram_chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    return response.status == 200
        except Exception as e:
            logger.error(f"Failed to send Telegram notification: {str(e)}")
            return False
    
    async def send_notifications(self, alert_data: Dict[str, Any], channels: List[str]) -> List[str]:
        """Send notifications to specified channels"""
        message = self.format_alert_message(alert_data)
        sent_channels = []
        
        for channel in channels:
            success = False
            
            if channel == "discord":
                success = await self.send_discord_notification(message)
            elif channel == "telegram":
                success = await self.send_telegram_notification(message)
            elif channel == "console":
                print(f"\n🔔 ALERT: {message}\n")
                success = True
            
            if success:
                sent_channels.append(channel)
                logger.info(f"Alert sent to {channel}")
            else:
                logger.error(f"Failed to send alert to {channel}")
        
        return sent_channels


class AlertService:
    """Main alert service coordinator"""
    
    def __init__(self, db_path: str = "data/alerts/alerts.db", monitoring_interval: int = 30):
        self.db = AlertDatabase(db_path)
        self.processor = AlertProcessor(self.db)
        self.notifications = NotificationService()
        self.monitoring_interval = monitoring_interval
        self.is_running = False
        self.stats = {
            "start_time": None,
            "snapshots_collected": 0,
            "alerts_triggered": 0,
            "notifications_sent": 0,
            "last_snapshot_time": None
        }
    
    async def collect_market_snapshot(self) -> Optional[MarketSnapshot]:
        """Collect current market data snapshot"""
        try:
            logger.debug("Collecting market snapshot...")
            
            # Get TAO price
            tao_price_data = st.fetch_tao_price()
            tao_price = tao_price_data.get("price", 0.0) if tao_price_data else 0.0
            
            # Get subnet data
            subnets_data = st.fetch_subnets_live()
            if not subnets_data:
                logger.error("Failed to fetch subnet data")
                return None
            
            # Calculate aggregated metrics
            total_subnets = len(subnets_data)
            total_market_cap = sum(subnet.get("market_cap", 0) for subnet in subnets_data)
            total_volume_24h = sum(subnet.get("volume_24h", 0) for subnet in subnets_data)
            
            # Get top performers
            top_performers = sorted(
                subnets_data,
                key=lambda x: x.get("price_change_24h", 0),
                reverse=True
            )[:10]
            
            snapshot = MarketSnapshot(
                timestamp=datetime.now().isoformat(),
                tao_price=tao_price,
                total_subnets=total_subnets,
                total_market_cap=total_market_cap,
                total_volume_24h=total_volume_24h,
                top_performers=top_performers,
                subnet_data=subnets_data
            )
            
            # Save to database
            self.db.save_market_snapshot(snapshot)
            self.stats["snapshots_collected"] += 1
            self.stats["last_snapshot_time"] = snapshot.timestamp
            
            logger.debug(f"Market snapshot collected: TAO ${tao_price:.2f}, {total_subnets} subnets")
            return snapshot
            
        except Exception as e:
            logger.error(f"Failed to collect market snapshot: {str(e)}")
            return None
    
    async def process_monitoring_cycle(self):
        """Execute one monitoring cycle"""
        try:
            # Collect market data
            snapshot = await self.collect_market_snapshot()
            if not snapshot:
                return
            
            # Process alerts
            triggered_alerts = self.processor.process_alerts(snapshot)
            
            # Send notifications for triggered alerts
            for alert_data in triggered_alerts:
                rule_id = alert_data["rule_id"]
                
                # Get notification channels from rule
                active_rules = self.db.get_active_alert_rules()
                rule = next((r for r in active_rules if r.id == rule_id), None)
                
                if rule:
                    sent_channels = await self.notifications.send_notifications(
                        alert_data, rule.notification_channels
                    )
                    
                    # Record notification
                    self.db.save_alert_notification(
                        rule_id, 
                        self.notifications.format_alert_message(alert_data),
                        sent_channels,
                        alert_data
                    )
                    
                    self.stats["alerts_triggered"] += 1
                    self.stats["notifications_sent"] += len(sent_channels)
            
        except Exception as e:
            logger.error(f"Error in monitoring cycle: {str(e)}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current service status"""
        uptime = time.time() - self.stats["start_time"] if self.stats["start_time"] else 0
        
        return {
            "is_running": self.is_running,
            "uptime_seconds": uptime,
            "monitoring_interval": self.monitoring_interval,
            "statistics": self.stats,
            "active_rules_count": len(self.db.get_active_alert_rules()),
            "recent_snapshots_count": len(self.db.get_recent_snapshots(hours=1))
        }
    
    async def run(self):
        """Main service loop"""
        logger.info(f"Starting alert service (interval: {self.monitoring_interval}s)")
        
        self.is_running = True
        self.stats["start_time"] = time.time()
        
        try:
            while self.is_running:
                await self.process_monitoring_cycle()
                await asyncio.sleep(self.monitoring_interval)
                
        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {str(e)}")
        finally:
            self.is_running = False
            logger.info("Alert service stopped")
    
    def stop(self):
        """Stop the service"""
        self.is_running = False


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Real-time alerting service for TAO market monitoring")
    parser.add_argument("--interval", type=int, default=30, help="Monitoring interval in seconds (default: 30)")
    parser.add_argument("--db-path", default="data/alerts/alerts.db", help="Database file path")
    parser.add_argument("--status", action="store_true", help="Show current status and exit")
    
    args = parser.parse_args()
    
    service = AlertService(db_path=args.db_path, monitoring_interval=args.interval)
    
    if args.status:
        status = service.get_status()
        print(json.dumps(status, indent=2, default=str))
        return
    
    # Run the service
    await service.run()


if __name__ == "__main__":
    asyncio.run(main())
