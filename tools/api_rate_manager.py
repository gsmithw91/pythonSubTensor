"""
API Rate Manager - Intelligent rate limiting and retry logic for TAO stats API.

Handles:
- Rate limit detection and backoff
- Failed request tracking and retry scheduling
- Persistent storage of missed requests
- Exponential backoff with jitter
- API usage metrics and monitoring
"""

import json
import time
import sqlite3
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from functools import wraps
from pathlib import Path
import random
from config.logging_config import get_logger
from tools.config_utils import load_cfg, get_str
logger = get_logger(__name__, extra={"service": "api_rate"})


def retry(max_retries: int = 3, base_delay: float = 0.5, max_delay: float = 5.0):
    """Simple retry decorator with exponential backoff and jitter.

    Retries on any Exception up to max_retries.
    """
    import random
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 0
            delay = base_delay
            while True:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    attempt += 1
                    if attempt > max_retries:
                        raise
                    sleep_time = min(max_delay, delay * (2 ** (attempt - 1)))
                    # add jitter +/- 20%
                    jitter = sleep_time * (0.2 * (random.random() - 0.5) * 2)
                    sleep_time = max(0.0, sleep_time + jitter)
                    logger.warning(f"Retry {attempt}/{max_retries} for {func.__name__} after error: {e}. Sleeping {sleep_time:.2f}s")
                    time.sleep(sleep_time)
        return wrapper
    return decorator


class APIRateManager:
    def __init__(self, db_path: str = None):
        # Prefer explicit arg, then YAML config, then env var, then default under repo data/
        if db_path is None:
            cfg = load_cfg()
            db_path = get_str(cfg, "database.api_rate_db_path", env_name="API_RATE_DB_PATH", default="data/api_rate_manager.db")
        self.db_path = db_path
        self.init_database()
        
        # Rate limiting configuration - more conservative limits
        self.rate_limits = {
            "requests_per_minute": 30,  # Reduced from 60 to be more conservative
            "requests_per_hour": 500,   # Reduced from 1000 to prevent hourly limits
            "concurrent_requests": 10   # Reduced from 20 to prevent overload
        }
        
        # Backoff configuration - more aggressive backoff
        self.backoff_config = {
            "initial_delay": 2.0,  # Start with 2 seconds instead of 1
            "max_delay": 600.0,    # 10 minutes max instead of 5
            "multiplier": 2.5,     # More aggressive exponential growth
            "jitter": True
        }
        
        # Track problematic subnets that consistently fail
        self.problematic_subnets = set()
        self.subnet_failure_counts = {}
        
        # Track current usage
        self.current_requests = {
            "minute": {"count": 0, "reset_time": time.time() + 60},
            "hour": {"count": 0, "reset_time": time.time() + 3600}
        }
        
        self.active_requests = 0
        
    def init_database(self):
        """Initialize SQLite database for tracking API usage and failed requests"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # API usage tracking
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS api_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                endpoint TEXT,
                subnet_id INTEGER,
                success BOOLEAN,
                response_time REAL,
                error_message TEXT,
                retry_count INTEGER DEFAULT 0
            )
        """)
        
        # Failed requests for retry
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS failed_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                scheduled_retry DATETIME,
                endpoint TEXT,
                subnet_id INTEGER,
                parameters TEXT,  -- JSON string
                retry_count INTEGER DEFAULT 0,
                max_retries INTEGER DEFAULT 5,
                last_error TEXT,
                priority INTEGER DEFAULT 1  -- 1=high, 2=medium, 3=low
            )
        """)
        
        # Rate limit events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rate_limit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                limit_type TEXT,  -- 'minute', 'hour', 'concurrent'
                current_count INTEGER,
                limit_value INTEGER,
                backoff_duration REAL
            )
        """)
        
        conn.commit()
        conn.close()
    
    def check_rate_limits(self) -> Dict[str, Any]:
        """Check if we're within rate limits"""
        current_time = time.time()
        
        # Reset counters if time windows have passed
        if current_time >= self.current_requests["minute"]["reset_time"]:
            self.current_requests["minute"] = {
                "count": 0, 
                "reset_time": current_time + 60
            }
        
        if current_time >= self.current_requests["hour"]["reset_time"]:
            self.current_requests["hour"] = {
                "count": 0, 
                "reset_time": current_time + 3600
            }
        
        # Check limits
        limits_status = {
            "can_proceed": True,
            "wait_time": 0,
            "reason": None
        }
        
        # Check concurrent requests
        if self.active_requests >= self.rate_limits["concurrent_requests"]:
            limits_status.update({
                "can_proceed": False,
                "wait_time": 1.0,
                "reason": "concurrent_limit"
            })
            return limits_status
        
        # Check minute limit
        if self.current_requests["minute"]["count"] >= self.rate_limits["requests_per_minute"]:
            wait_time = self.current_requests["minute"]["reset_time"] - current_time
            limits_status.update({
                "can_proceed": False,
                "wait_time": wait_time,
                "reason": "minute_limit"
            })
            return limits_status
        
        # Check hour limit
        if self.current_requests["hour"]["count"] >= self.rate_limits["requests_per_hour"]:
            wait_time = self.current_requests["hour"]["reset_time"] - current_time
            limits_status.update({
                "can_proceed": False,
                "wait_time": wait_time,
                "reason": "hour_limit"
            })
            return limits_status
        
        return limits_status
    
    def record_request(self, endpoint: str, subnet_id: int, success: bool, 
                      response_time: float, error_message: str = None, retry_count: int = 0):
        """Record API request for tracking and analytics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO api_usage (endpoint, subnet_id, success, response_time, error_message, retry_count)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (endpoint, subnet_id, success, response_time, error_message, retry_count))
        
        conn.commit()
        conn.close()
        
        # Track problematic subnets
        if not success and subnet_id is not None:
            if subnet_id not in self.subnet_failure_counts:
                self.subnet_failure_counts[subnet_id] = 0
            self.subnet_failure_counts[subnet_id] += 1
            
            # Mark as problematic if it fails repeatedly
            if self.subnet_failure_counts[subnet_id] >= 3:
                self.problematic_subnets.add(subnet_id)
                logger.warning(f"Subnet {subnet_id} marked as problematic after {self.subnet_failure_counts[subnet_id]} failures")
        elif success and subnet_id is not None:
            # Reset failure count on success
            if subnet_id in self.subnet_failure_counts:
                self.subnet_failure_counts[subnet_id] = 0
            if subnet_id in self.problematic_subnets:
                self.problematic_subnets.remove(subnet_id)
                logger.info(f"Subnet {subnet_id} recovered from problematic status")
        
        # Update current usage counters
        if success:
            self.current_requests["minute"]["count"] += 1
            self.current_requests["hour"]["count"] += 1
    
    def add_failed_request(self, endpoint: str, subnet_id: int, parameters: Dict[str, Any], 
                          error_message: str, priority: int = 1):
        """Add failed request to retry queue"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Calculate initial retry time (exponential backoff)
        retry_delay = self.calculate_backoff_delay(0)
        scheduled_retry = datetime.now() + timedelta(seconds=retry_delay)
        
        cursor.execute("""
            INSERT INTO failed_requests 
            (endpoint, subnet_id, parameters, last_error, scheduled_retry, priority)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (endpoint, subnet_id, json.dumps(parameters), error_message, scheduled_retry, priority))
        
        conn.commit()
        conn.close()
        
        logger.warning(f"Added failed request to retry queue: {endpoint} subnet {subnet_id}, retry in {retry_delay:.1f}s")
    
    def calculate_backoff_delay(self, retry_count: int) -> float:
        """Calculate exponential backoff delay with jitter"""
        delay = self.backoff_config["initial_delay"] * (
            self.backoff_config["multiplier"] ** retry_count
        )
        
        # Cap at max delay
        delay = min(delay, self.backoff_config["max_delay"])
        
        # Add jitter to prevent thundering herd
        if self.backoff_config["jitter"]:
            jitter = delay * 0.1 * random.random()
            delay += jitter
        
        return delay
    
    def get_subnet_delay(self, subnet_id: int) -> float:
        """Get appropriate delay for a subnet based on its failure history"""
        if subnet_id in self.problematic_subnets:
            # Use longer delays for problematic subnets
            failure_count = self.subnet_failure_counts.get(subnet_id, 0)
            base_delay = min(5.0 + (failure_count * 2.0), 30.0)  # Up to 30 seconds for very problematic subnets
            
            # Add some jitter
            jitter = base_delay * 0.2 * random.random()
            return base_delay + jitter
        else:
            # Normal delay for healthy subnets
            return 0.1 + (0.1 * random.random())  # 100-200ms
    
    def is_subnet_problematic(self, subnet_id: int) -> bool:
        """Check if a subnet is marked as problematic"""
        return subnet_id in self.problematic_subnets
    
    def get_retry_requests(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get failed requests ready for retry"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, endpoint, subnet_id, parameters, retry_count, max_retries, last_error
            FROM failed_requests 
            WHERE scheduled_retry <= CURRENT_TIMESTAMP 
            AND retry_count < max_retries
            ORDER BY priority ASC, scheduled_retry ASC
            LIMIT ?
        """, (limit,))
        
        requests = []
        for row in cursor.fetchall():
            requests.append({
                "id": row[0],
                "endpoint": row[1],
                "subnet_id": row[2],
                "parameters": json.loads(row[3]),
                "retry_count": row[4],
                "max_retries": row[5],
                "last_error": row[6]
            })
        
        conn.close()
        return requests
    
    def update_retry_request(self, request_id: int, success: bool, error_message: str = None):
        """Update retry request status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if success:
            # Remove from retry queue
            cursor.execute("DELETE FROM failed_requests WHERE id = ?", (request_id,))
            logger.info(f"Successfully retried request {request_id}")
        else:
            # Update retry count and schedule next retry
            cursor.execute("""
                SELECT retry_count FROM failed_requests WHERE id = ?
            """, (request_id,))
            
            result = cursor.fetchone()
            if result:
                retry_count = result[0] + 1
                retry_delay = self.calculate_backoff_delay(retry_count)
                next_retry = datetime.now() + timedelta(seconds=retry_delay)
                
                cursor.execute("""
                    UPDATE failed_requests 
                    SET retry_count = ?, scheduled_retry = ?, last_error = ?
                    WHERE id = ?
                """, (retry_count, next_retry, error_message, request_id))
                
                logger.warning(f"Retry {retry_count} failed for request {request_id}, next retry in {retry_delay:.1f}s")
        
        conn.commit()
        conn.close()
    
    async def execute_with_rate_limiting(self, func: Callable, *args, **kwargs) -> Dict[str, Any]:
        """Execute function with rate limiting and retry logic"""
        # Check rate limits
        limits_status = self.check_rate_limits()
        
        if not limits_status["can_proceed"]:
            logger.info(f"Rate limit hit ({limits_status['reason']}), waiting {limits_status['wait_time']:.1f}s")
            await asyncio.sleep(limits_status["wait_time"])
        
        # Track active request
        self.active_requests += 1
        start_time = time.time()
        
        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            response_time = time.time() - start_time
            
            # Record successful request
            endpoint = kwargs.get('endpoint', 'unknown')
            subnet_id = kwargs.get('subnet_id', 0)
            self.record_request(endpoint, subnet_id, True, response_time)
            
            return {
                "success": True,
                "result": result,
                "response_time": response_time
            }
            
        except Exception as e:
            response_time = time.time() - start_time
            error_message = str(e)
            
            # Check if it's a rate limit error
            if "rate limit" in error_message.lower() or "429" in error_message:
                # Record rate limit event
                self.record_rate_limit_event("api_error", error_message)
                
                # Add to retry queue with high priority
                endpoint = kwargs.get('endpoint', 'unknown')
                subnet_id = kwargs.get('subnet_id', 0)
                parameters = {k: v for k, v in kwargs.items() if k not in ['endpoint', 'subnet_id']}
                self.add_failed_request(endpoint, subnet_id, parameters, error_message, priority=1)
            
            # Record failed request
            endpoint = kwargs.get('endpoint', 'unknown')
            subnet_id = kwargs.get('subnet_id', 0)
            self.record_request(endpoint, subnet_id, False, response_time, error_message)
            
            return {
                "success": False,
                "error": error_message,
                "response_time": response_time
            }
            
        finally:
            self.active_requests -= 1
    
    def record_rate_limit_event(self, limit_type: str, error_message: str):
        """Record rate limit event for analysis"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO rate_limit_events (limit_type, current_count, limit_value, backoff_duration)
            VALUES (?, ?, ?, ?)
        """, (limit_type, self.active_requests, 0, 60.0))  # Default 1-minute backoff
        
        conn.commit()
        conn.close()
        
        logger.error(f"Rate limit event: {limit_type} - {error_message}")
    
    def get_api_stats(self, hours: int = 24) -> Dict[str, Any]:
        """Get API usage statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        since = datetime.now() - timedelta(hours=hours)
        
        # Overall stats
        cursor.execute("""
            SELECT 
                COUNT(*) as total_requests,
                SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successful_requests,
                AVG(response_time) as avg_response_time,
                COUNT(DISTINCT subnet_id) as unique_subnets
            FROM api_usage 
            WHERE timestamp >= ?
        """, (since,))
        
        stats = cursor.fetchone()
        
        # Failed requests count
        cursor.execute("""
            SELECT COUNT(*) FROM failed_requests 
            WHERE created_at >= ?
        """, (since,))
        
        failed_count = cursor.fetchone()[0]
        
        # Rate limit events
        cursor.execute("""
            SELECT COUNT(*) FROM rate_limit_events 
            WHERE timestamp >= ?
        """, (since,))
        
        rate_limit_events = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "period_hours": hours,
            "total_requests": stats[0] or 0,
            "successful_requests": stats[1] or 0,
            "failed_requests": stats[0] - stats[1] if stats[0] and stats[1] else 0,
            "success_rate": (stats[1] / stats[0] * 100) if stats[0] else 0,
            "avg_response_time": stats[2] or 0,
            "unique_subnets": stats[3] or 0,
            "pending_retries": failed_count,
            "rate_limit_events": rate_limit_events,
            "current_active_requests": self.active_requests
        }
    
    async def process_retry_queue(self, batch_size: int = 10):
        """Process failed requests in retry queue"""
        retry_requests = self.get_retry_requests(batch_size)
        
        if not retry_requests:
            return {"processed": 0, "successful": 0, "failed": 0}
        
        processed = 0
        successful = 0
        failed = 0
        
        for request in retry_requests:
            try:
                # Import the appropriate function based on endpoint
                if request["endpoint"] == "subnet_ohlc":
                    from tools import subnetTools as st
                    result = st.fetch_subnet_ohlc_windowed_to_csv(**request["parameters"])
                    
                    if result > 0:
                        self.update_retry_request(request["id"], True)
                        successful += 1
                    else:
                        self.update_retry_request(request["id"], False, "No data returned")
                        failed += 1
                
                elif request["endpoint"] == "subnet_live":
                    from tools import subnetTools as st
                    result = st.fetch_subnets_live()
                    
                    if result:
                        self.update_retry_request(request["id"], True)
                        successful += 1
                    else:
                        self.update_retry_request(request["id"], False, "No data returned")
                        failed += 1
                
                processed += 1
                
                # Small delay between retries
                await asyncio.sleep(0.5)
                
            except Exception as e:
                self.update_retry_request(request["id"], False, str(e))
                failed += 1
                processed += 1
        
        logger.info(f"Processed {processed} retry requests: {successful} successful, {failed} failed")
        
        return {
            "processed": processed,
            "successful": successful,
            "failed": failed
        }


# Global rate manager instance
rate_manager = APIRateManager()


def rate_limit(calls_per_minute: int = 60):
    """
    Decorator for rate limiting function calls.
    
    Args:
        calls_per_minute: Maximum number of calls per minute
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Check rate limits using global rate manager
            limits_status = rate_manager.check_rate_limits()
            
            if not limits_status["can_proceed"]:
                logger.info(f"Rate limit hit ({limits_status['reason']}), waiting {limits_status['wait_time']:.1f}s")
                time.sleep(limits_status["wait_time"])
            
            # Track active request
            rate_manager.active_requests += 1
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                response_time = time.time() - start_time
                
                # Record successful request
                rate_manager.record_request(
                    endpoint=func.__name__, 
                    subnet_id=kwargs.get('netuid', kwargs.get('subnet_id', 0)), 
                    success=True, 
                    response_time=response_time
                )
                
                return result
                
            except Exception as e:
                response_time = time.time() - start_time
                error_message = str(e)
                
                # Record failed request
                rate_manager.record_request(
                    endpoint=func.__name__, 
                    subnet_id=kwargs.get('netuid', kwargs.get('subnet_id', 0)), 
                    success=False, 
                    response_time=response_time, 
                    error_message=error_message
                )
                
                raise
                
            finally:
                rate_manager.active_requests -= 1
        
        return wrapper
    return decorator
