"""
Liquidity Service - Data processing and caching for TaoStats liquidity data.

This service provides:
- Data caching and refresh management
- Background data collection
- Liquidity metrics calculation
- Cross-subnet analysis
- Alert generation for liquidity events
"""

import asyncio
import time
import json
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from threading import Thread, Lock
import sqlite3
import os

from logs.logger import logger, data_export_logger
from services.base.service_interface import BaseService
from tools.tools_liquidity import fetch_liquidity_distribution, fetch_liquidity_positions
from tools.tools_account_history import fetch_tradingview_history

@dataclass
class LiquidityMetrics:
    """Liquidity metrics data structure."""
    netuid: int
    timestamp: datetime
    total_liquidity: float
    active_positions: int
    price_range_min: float
    price_range_max: float
    concentration_ratio: float
    volume_24h: float

class LiquidityService(BaseService):
    """Service for managing liquidity data and analysis."""
    
    def __init__(self, db_path: str = "data/liquidity_cache.db"):
        super().__init__()
        self.name = "LiquidityService"
        self.version = "1.0.0"
        self.db_path = db_path
        self.cache_lock = Lock()
        self.cache_data: Dict[str, Any] = {}
        self.last_update: Dict[str, datetime] = {}
        self.background_thread: Optional[Thread] = None
        self.running = False
        
        # Configuration
        self.cache_ttl_minutes = 15  # Cache TTL in minutes
        self.background_update_interval = 300  # 5 minutes
        self.priority_subnets = [1, 11, 18, 19, 25, 27]  # High-priority subnets
        
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database for caching."""
        try:
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS liquidity_distribution (
                        netuid INTEGER,
                        timestamp INTEGER,
                        data TEXT,
                        PRIMARY KEY (netuid, timestamp)
                    )
                """)
                
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS liquidity_positions (
                        netuid INTEGER,
                        timestamp INTEGER,
                        data TEXT,
                        PRIMARY KEY (netuid, timestamp)
                    )
                """)
                
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS liquidity_metrics (
                        netuid INTEGER,
                        timestamp INTEGER,
                        total_liquidity REAL,
                        active_positions INTEGER,
                        price_range_min REAL,
                        price_range_max REAL,
                        concentration_ratio REAL,
                        volume_24h REAL,
                        PRIMARY KEY (netuid, timestamp)
                    )
                """)
                
                conn.commit()
                
        except Exception as e:
            logger.error(f"Failed to initialize liquidity database: {e}")
    
    async def start(self) -> bool:
        """Start the liquidity service."""
        if self.running:
            return False
        
        self.running = True
        self._running = True
        self.background_thread = Thread(target=self._background_worker, daemon=True)
        self.background_thread.start()
        logger.info("Liquidity service started")
        return True
    
    async def stop(self) -> bool:
        """Stop the liquidity service."""
        if not self.running:
            return False
            
        self.running = False
        self._running = False
        if self.background_thread:
            self.background_thread.join(timeout=5)
        logger.info("Liquidity service stopped")
        return True
    
    def status(self) -> Dict[str, Any]:
        """Get service status."""
        with self.cache_lock:
            cached_subnets = len(self.cache_data)
            last_updates = {k: v.isoformat() for k, v in self.last_update.items()}
        
        return {
            "running": self.running,
            "cached_subnets": cached_subnets,
            "last_updates": last_updates,
            "cache_ttl_minutes": self.cache_ttl_minutes,
            "priority_subnets": self.priority_subnets
        }
    
    def health_check(self) -> Dict[str, Any]:
        """Perform health check."""
        try:
            # Check database connectivity
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("SELECT 1").fetchone()
            
            # Check cache freshness
            stale_count = 0
            with self.cache_lock:
                now = datetime.now()
                for subnet, last_update in self.last_update.items():
                    if (now - last_update).total_seconds() > (self.cache_ttl_minutes * 60):
                        stale_count += 1
            
            health_status = "healthy" if stale_count < len(self.priority_subnets) // 2 else "degraded"
            
            return {
                "status": health_status,
                "database_ok": True,
                "stale_cache_count": stale_count,
                "total_cached": len(self.cache_data)
            }
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "database_ok": False
            }
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get service metrics."""
        with self.cache_lock:
            total_requests = sum(
                data.get("request_count", 0) 
                for data in self.cache_data.values()
            )
            
            cache_hit_rate = 0
            if total_requests > 0:
                cache_hits = sum(
                    data.get("cache_hits", 0) 
                    for data in self.cache_data.values()
                )
                cache_hit_rate = (cache_hits / total_requests) * 100
        
        return {
            "total_requests": total_requests,
            "cache_hit_rate": f"{cache_hit_rate:.1f}%",
            "cached_subnets": len(self.cache_data),
            "background_updates": getattr(self, '_background_update_count', 0)
        }
    
    def get_liquidity_distribution(self, netuid: int, force_refresh: bool = False) -> Dict[str, Any]:
        """Get liquidity distribution with caching."""
        cache_key = f"dist_{netuid}"
        
        # Check cache first
        if not force_refresh:
            cached_data = self._get_from_cache(cache_key)
            if cached_data:
                return cached_data
        
        # Fetch fresh data
        try:
            result = fetch_liquidity_distribution(netuid=netuid, num_points=200)
            
            if result.get("success"):
                # Cache the result
                self._store_in_cache(cache_key, result)
                self._store_in_database("liquidity_distribution", netuid, result)
                
                # Update metrics
                self._update_liquidity_metrics(netuid, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to fetch liquidity distribution for subnet {netuid}: {e}")
            return {"success": False, "error": str(e)}
    
    def get_liquidity_positions(self, netuid: int, status: str = "open", force_refresh: bool = False) -> Dict[str, Any]:
        """Get liquidity positions with caching."""
        cache_key = f"pos_{netuid}_{status}"
        
        # Check cache first
        if not force_refresh:
            cached_data = self._get_from_cache(cache_key)
            if cached_data:
                return cached_data
        
        # Fetch fresh data
        try:
            result = fetch_liquidity_positions(netuid=netuid, status=status, limit=100)
            
            if result.get("success"):
                # Cache the result
                self._store_in_cache(cache_key, result)
                self._store_in_database("liquidity_positions", netuid, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to fetch liquidity positions for subnet {netuid}: {e}")
            return {"success": False, "error": str(e)}
    
    def get_cross_subnet_analysis(self, subnet_ids: List[int]) -> Dict[str, Any]:
        """Perform cross-subnet liquidity analysis."""
        try:
            results = {}
            total_liquidity = 0
            total_positions = 0
            
            for netuid in subnet_ids:
                # Get distribution data
                dist_data = self.get_liquidity_distribution(netuid)
                pos_data = self.get_liquidity_positions(netuid)
                
                if dist_data.get("success") and pos_data.get("success"):
                    subnet_liquidity = float(dist_data.get("total_liquidity", 0))
                    subnet_positions = len(pos_data.get("positions", []))
                    
                    results[str(netuid)] = {
                        "liquidity": subnet_liquidity,
                        "positions": subnet_positions,
                        "distribution_points": len(dist_data.get("liquidity_distribution", [])),
                        "price_range": dist_data.get("price_range", {})
                    }
                    
                    total_liquidity += subnet_liquidity
                    total_positions += subnet_positions
            
            # Calculate relative metrics
            for netuid_str, data in results.items():
                if total_liquidity > 0:
                    data["liquidity_share"] = (data["liquidity"] / total_liquidity) * 100
                if total_positions > 0:
                    data["position_share"] = (data["positions"] / total_positions) * 100
            
            return {
                "success": True,
                "subnet_count": len(subnet_ids),
                "total_liquidity": total_liquidity,
                "total_positions": total_positions,
                "subnet_analysis": results,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Cross-subnet analysis failed: {e}")
            return {"success": False, "error": str(e)}
    
    def get_liquidity_alerts(self, netuid: int, thresholds: Dict[str, float] = None) -> List[Dict[str, Any]]:
        """Generate liquidity alerts based on thresholds."""
        if not thresholds:
            thresholds = {
                "min_liquidity": 1000000,  # Minimum total liquidity
                "max_concentration": 0.8,  # Maximum concentration ratio
                "min_positions": 5,        # Minimum active positions
                "price_volatility": 0.1    # Maximum price volatility (10%)
            }
        
        alerts = []
        
        try:
            # Get current metrics
            metrics = self._get_latest_metrics(netuid)
            if not metrics:
                return alerts
            
            # Check liquidity threshold
            if metrics.total_liquidity < thresholds["min_liquidity"]:
                alerts.append({
                    "type": "low_liquidity",
                    "severity": "warning",
                    "message": f"Low liquidity detected: {metrics.total_liquidity:,.0f}",
                    "threshold": thresholds["min_liquidity"],
                    "current": metrics.total_liquidity
                })
            
            # Check concentration
            if metrics.concentration_ratio > thresholds["max_concentration"]:
                alerts.append({
                    "type": "high_concentration",
                    "severity": "warning",
                    "message": f"High liquidity concentration: {metrics.concentration_ratio:.2%}",
                    "threshold": thresholds["max_concentration"],
                    "current": metrics.concentration_ratio
                })
            
            # Check position count
            if metrics.active_positions < thresholds["min_positions"]:
                alerts.append({
                    "type": "low_positions",
                    "severity": "info",
                    "message": f"Low position count: {metrics.active_positions}",
                    "threshold": thresholds["min_positions"],
                    "current": metrics.active_positions
                })
            
            return alerts
            
        except Exception as e:
            logger.error(f"Failed to generate liquidity alerts for subnet {netuid}: {e}")
            return []
    
    def _background_worker(self):
        """Background worker for data updates."""
        self._background_update_count = 0
        
        while self.running:
            try:
                # Update priority subnets
                for netuid in self.priority_subnets:
                    if not self.running:
                        break
                    
                    # Check if update is needed
                    cache_key = f"dist_{netuid}"
                    if self._needs_update(cache_key):
                        self.get_liquidity_distribution(netuid, force_refresh=True)
                        time.sleep(2)  # Rate limiting
                    
                    cache_key = f"pos_{netuid}_open"
                    if self._needs_update(cache_key):
                        self.get_liquidity_positions(netuid, "open", force_refresh=True)
                        time.sleep(2)  # Rate limiting
                
                self._background_update_count += 1
                data_export_logger.info(f"Background liquidity update completed: {self._background_update_count}")
                
                # Sleep until next update
                time.sleep(self.background_update_interval)
                
            except Exception as e:
                logger.error(f"Background liquidity worker error: {e}")
                time.sleep(60)  # Wait before retrying
    
    def _get_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get data from memory cache."""
        with self.cache_lock:
            if cache_key not in self.cache_data:
                return None
            
            cached_item = self.cache_data[cache_key]
            
            # Check TTL
            if self._is_cache_expired(cache_key):
                del self.cache_data[cache_key]
                if cache_key in self.last_update:
                    del self.last_update[cache_key]
                return None
            
            # Update hit count
            cached_item["cache_hits"] = cached_item.get("cache_hits", 0) + 1
            return cached_item["data"]
    
    def _store_in_cache(self, cache_key: str, data: Dict[str, Any]):
        """Store data in memory cache."""
        with self.cache_lock:
            self.cache_data[cache_key] = {
                "data": data,
                "timestamp": datetime.now(),
                "cache_hits": 0,
                "request_count": self.cache_data.get(cache_key, {}).get("request_count", 0) + 1
            }
            self.last_update[cache_key] = datetime.now()
    
    def _store_in_database(self, table_name: str, netuid: int, data: Dict[str, Any]):
        """Store data in SQLite database."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                timestamp = int(time.time())
                data_json = json.dumps(data)
                
                conn.execute(
                    f"INSERT OR REPLACE INTO {table_name} (netuid, timestamp, data) VALUES (?, ?, ?)",
                    (netuid, timestamp, data_json)
                )
                conn.commit()
                
        except Exception as e:
            logger.error(f"Failed to store data in database: {e}")
    
    def _update_liquidity_metrics(self, netuid: int, distribution_data: Dict[str, Any]):
        """Update liquidity metrics in database."""
        try:
            if not distribution_data.get("success"):
                return
            
            # Extract metrics
            dist_points = distribution_data.get("liquidity_distribution", [])
            total_liquidity = float(distribution_data.get("total_liquidity", 0))
            price_range = distribution_data.get("price_range", {})
            
            # Calculate concentration ratio
            if dist_points:
                liquidity_values = [float(point.get("activeLiquidity", 0)) for point in dist_points]
                concentration_ratio = self._calculate_concentration(liquidity_values)
            else:
                concentration_ratio = 0.0
            
            # Get position count (from cache if available)
            pos_data = self._get_from_cache(f"pos_{netuid}_open")
            active_positions = len(pos_data.get("positions", [])) if pos_data else 0
            
            # Store metrics
            with sqlite3.connect(self.db_path) as conn:
                timestamp = int(time.time())
                conn.execute("""
                    INSERT OR REPLACE INTO liquidity_metrics 
                    (netuid, timestamp, total_liquidity, active_positions, 
                     price_range_min, price_range_max, concentration_ratio, volume_24h)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    netuid, timestamp, total_liquidity, active_positions,
                    price_range.get("min_price", 0), price_range.get("max_price", 0),
                    concentration_ratio, 0  # volume_24h placeholder
                ))
                conn.commit()
                
        except Exception as e:
            logger.error(f"Failed to update liquidity metrics: {e}")
    
    def _get_latest_metrics(self, netuid: int) -> Optional[LiquidityMetrics]:
        """Get latest metrics for a subnet."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("""
                    SELECT * FROM liquidity_metrics 
                    WHERE netuid = ? 
                    ORDER BY timestamp DESC 
                    LIMIT 1
                """, (netuid,))
                
                row = cursor.fetchone()
                if not row:
                    return None
                
                return LiquidityMetrics(
                    netuid=row[0],
                    timestamp=datetime.fromtimestamp(row[1]),
                    total_liquidity=row[2],
                    active_positions=row[3],
                    price_range_min=row[4],
                    price_range_max=row[5],
                    concentration_ratio=row[6],
                    volume_24h=row[7]
                )
                
        except Exception as e:
            logger.error(f"Failed to get latest metrics: {e}")
            return None
    
    def _calculate_concentration(self, values: List[float]) -> float:
        """Calculate concentration ratio (Gini-like coefficient)."""
        if not values or len(values) < 2:
            return 0.0
        
        sorted_values = sorted(values)
        n = len(sorted_values)
        total = sum(sorted_values)
        
        if total == 0:
            return 0.0
        
        # Calculate concentration index
        cumsum = 0
        concentration = 0
        for i, value in enumerate(sorted_values):
            cumsum += value
            concentration += (2 * (i + 1) - n - 1) * value
        
        return concentration / (n * total)
    
    def _is_cache_expired(self, cache_key: str) -> bool:
        """Check if cache entry is expired."""
        if cache_key not in self.last_update:
            return True
        
        age_minutes = (datetime.now() - self.last_update[cache_key]).total_seconds() / 60
        return age_minutes > self.cache_ttl_minutes
    
    def _needs_update(self, cache_key: str) -> bool:
        """Check if cache entry needs background update."""
        return self._is_cache_expired(cache_key)

# Global service instance
liquidity_service = LiquidityService()
