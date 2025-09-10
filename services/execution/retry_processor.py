#!/usr/bin/env python3
"""
Background Retry Processor Service

This service runs continuously to process failed API requests that were queued
by the APIRateManager. It handles retry scheduling, exponential backoff, and
automatic cleanup of expired retry requests.

Features:
- Continuous background processing of retry queue
- Intelligent retry scheduling with exponential backoff
- Automatic cleanup of expired requests
- Configurable retry intervals and max retry counts
- Integration with existing TAO stats API tools
- Comprehensive logging and monitoring

Usage:
    python services/retry_processor.py [--interval 30] [--max-retries 5]
"""

import asyncio
from config.logging_config import get_logger
import time
import json
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.api_rate_manager import rate_manager
try:
    import tools.subnet_tools as st
except Exception:  # optional during unit tests
    st = None  # type: ignore

# Configure logging
logger = get_logger(__name__, extra={"service": "retry"})


class RetryProcessor:
    """Background service for processing failed API request retries"""
    # Standardized metadata
    name: str = "retry_processor"
    version: str = "0.1.0"
    
    def __init__(self, 
                 processing_interval: int = 30,
                 max_retry_attempts: int = 5,
                 cleanup_interval: int = 300):
        """
        Initialize retry processor
        
        Args:
            processing_interval: Seconds between retry processing cycles
            max_retry_attempts: Maximum retry attempts before giving up
            cleanup_interval: Seconds between cleanup cycles for expired requests
        """
        self.processing_interval = processing_interval
        self.max_retry_attempts = max_retry_attempts
        self.cleanup_interval = cleanup_interval
        self.is_running = False
        self.stats = {
            "total_processed": 0,
            "successful_retries": 0,
            "failed_retries": 0,
            "expired_requests": 0,
            "start_time": None
        }
    
    async def process_retry_requests(self) -> Dict[str, Any]:
        """
        Process pending retry requests from the queue
        
        Returns:
            Dict with processing results and statistics
        """
        try:
            # Get pending retry requests
            retry_requests = rate_manager.get_retry_requests()
            
            if not retry_requests:
                logger.debug("No retry requests to process")
                return {"processed": 0, "successful": 0, "failed": 0}
            
            logger.info(f"Processing {len(retry_requests)} retry requests")
            
            processed_count = 0
            successful_count = 0
            failed_count = 0
            
            for request in retry_requests:
                try:
                    # Check if request has exceeded max retry attempts
                    if request["retry_count"] >= self.max_retry_attempts:
                        logger.warning(f"Request {request['id']} exceeded max retries ({self.max_retry_attempts}), removing from queue")
                        rate_manager.remove_retry_request(request["id"])
                        self.stats["expired_requests"] += 1
                        continue
                    
                    # Check if enough time has passed for retry
                    next_retry_time = datetime.fromisoformat(request["next_retry_time"])
                    if datetime.now() < next_retry_time:
                        logger.debug(f"Request {request['id']} not ready for retry yet (next: {next_retry_time})")
                        continue
                    
                    # Process the retry request
                    success = await self._execute_retry_request(request)
                    
                    if success:
                        successful_count += 1
                        self.stats["successful_retries"] += 1
                        # Remove successful request from queue
                        rate_manager.remove_retry_request(request["id"])
                        logger.info(f"Successfully retried request {request['id']} for {request['endpoint']} (subnet {request['subnet_id']})")
                    else:
                        failed_count += 1
                        self.stats["failed_retries"] += 1
                        # Update retry count and schedule next retry
                        rate_manager.update_retry_request(request["id"])
                        logger.warning(f"Retry failed for request {request['id']}, scheduled for next attempt")
                    
                    processed_count += 1
                    self.stats["total_processed"] += 1
                    
                    # Small delay between retries to avoid overwhelming the API
                    await asyncio.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"Error processing retry request {request.get('id', 'unknown')}: {str(e)}")
                    failed_count += 1
                    continue
            
            logger.info(f"Retry processing complete: {processed_count} processed, {successful_count} successful, {failed_count} failed")
            
            return {
                "processed": processed_count,
                "successful": successful_count,
                "failed": failed_count,
                "total_queued": len(retry_requests)
            }
            
        except Exception as e:
            logger.error(f"Error in retry processing cycle: {str(e)}")
            return {"processed": 0, "successful": 0, "failed": 0, "error": str(e)}
    
    async def _execute_retry_request(self, request: Dict[str, Any]) -> bool:
        """
        Execute a specific retry request
        
        Args:
            request: Retry request data from the queue
            
        Returns:
            True if successful, False otherwise
        """
        try:
            endpoint = request["endpoint"]
            parameters = request["parameters"]
            subnet_id = request["subnet_id"]
            
            logger.info(f"Retrying {endpoint} for subnet {subnet_id} (attempt {request['retry_count'] + 1})")
            
            # Check rate limits before attempting
            limits_status = rate_manager.check_rate_limits()
            if not limits_status["can_proceed"]:
                logger.info(f"Rate limits hit, waiting {limits_status['wait_time']:.1f}s before retry")
                await asyncio.sleep(limits_status["wait_time"])
            
            start_time = time.time()
            
            # Execute the appropriate API call based on endpoint
            if endpoint == "subnet_ohlc":
                if st is None:
                    return False
                rows_written = st.fetch_subnet_ohlc_windowed_to_csv(
                    netuid=parameters["netuid"],
                    start_unix=parameters["start_unix"],
                    end_unix=parameters["end_unix"],
                    res=parameters["res"],
                    window_seconds=parameters["window_seconds"],
                    out_name=parameters["out_name"]
                )
                success = rows_written > 0
                
            elif endpoint == "subnet_live":
                if st is None:
                    return False
                data = st.fetch_subnet_live_data(subnet_id)
                success = data is not None and len(data) > 0
                
            elif endpoint == "subnet_pool_history":
                if st is None:
                    return False
                rows_written = st.fetch_subnet_pool_history_paged_to_csv(
                    subnet_id=parameters["subnet_id"],
                    path=parameters["path"],
                    per_page=parameters.get("per_page", 200),
                    max_pages=parameters.get("max_pages", 50),
                    start_before_block=parameters.get("start_before_block"),
                    per_call_delay=parameters.get("per_call_delay", 0.0)
                )
                success = rows_written > 0
                
            else:
                logger.error(f"Unknown endpoint for retry: {endpoint}")
                return False
            
            call_time = time.time() - start_time
            
            # Record the retry attempt
            rate_manager.record_request(
                endpoint=endpoint,
                subnet_id=subnet_id,
                success=success,
                response_time=call_time,
                retry_count=request["retry_count"] + 1
            )
            
            return success
            
        except Exception as e:
            logger.error(f"Error executing retry request: {str(e)}")
            call_time = time.time() - start_time if 'start_time' in locals() else 0
            
            # Record failed retry attempt
            rate_manager.record_request(
                endpoint=request["endpoint"],
                subnet_id=request["subnet_id"],
                success=False,
                response_time=call_time,
                error_message=str(e),
                retry_count=request["retry_count"] + 1
            )
            
            return False
    
    async def cleanup_expired_requests(self) -> int:
        """
        Clean up expired retry requests that are too old
        
        Returns:
            Number of expired requests removed
        """
        try:
            retry_requests = rate_manager.get_retry_requests()
            expired_count = 0
            current_time = datetime.now()
            
            for request in retry_requests:
                # Remove requests older than 24 hours or with too many retries
                created_time = datetime.fromisoformat(request["created_at"])
                age_hours = (current_time - created_time).total_seconds() / 3600
                
                if age_hours > 24 or request["retry_count"] >= self.max_retry_attempts:
                    rate_manager.remove_retry_request(request["id"])
                    expired_count += 1
                    logger.info(f"Removed expired retry request {request['id']} (age: {age_hours:.1f}h, retries: {request['retry_count']})")
            
            if expired_count > 0:
                logger.info(f"Cleaned up {expired_count} expired retry requests")
            
            self.stats["expired_requests"] += expired_count
            return expired_count
            
        except Exception as e:
            logger.error(f"Error during cleanup: {str(e)}")
            return 0
    
    def get_status(self) -> Dict[str, Any]:
        """Get current processor status and statistics"""
        retry_requests = rate_manager.get_retry_requests()
        api_stats = rate_manager.get_api_stats(hours=1)
        
        uptime = time.time() - self.stats["start_time"] if self.stats["start_time"] else 0
        
        return {
            "is_running": self.is_running,
            "uptime_seconds": uptime,
            "processing_interval": self.processing_interval,
            "max_retry_attempts": self.max_retry_attempts,
            "pending_retries": len(retry_requests),
            "statistics": self.stats,
            "api_stats": api_stats,
            "next_processing_cycle": datetime.now() + timedelta(seconds=self.processing_interval)
        }

    # BaseService-style helpers
    def status(self) -> Dict[str, Any]:
        try:
            return self.get_status()
        except Exception:
            return {"is_running": False}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("is_running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            s = self.stats or {}
            return {
                "total_processed": int(s.get("total_processed", 0) or 0),
                "successful_retries": int(s.get("successful_retries", 0) or 0),
                "failed_retries": int(s.get("failed_retries", 0) or 0),
                "expired_requests": int(s.get("expired_requests", 0) or 0),
                "pending_retries": int((rate_manager.get_retry_requests() and len(rate_manager.get_retry_requests())) or 0),
            }
        except Exception:
            return {}
    
    async def run(self):
        """Main processing loop"""
        logger.info(f"Starting retry processor (interval: {self.processing_interval}s, max retries: {self.max_retry_attempts})")
        
        self.is_running = True
        self.stats["start_time"] = time.time()
        last_cleanup = time.time()
        
        try:
            while self.is_running:
                # Process retry requests
                await self.process_retry_requests()
                
                # Periodic cleanup of expired requests
                if time.time() - last_cleanup > self.cleanup_interval:
                    await self.cleanup_expired_requests()
                    last_cleanup = time.time()
                
                # Wait for next processing cycle
                await asyncio.sleep(self.processing_interval)
                
        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {str(e)}")
        finally:
            self.is_running = False
            logger.info("Retry processor stopped")
    
    def stop(self):
        """Stop the processor"""
        self.is_running = False


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Background retry processor for failed API requests")
    parser.add_argument("--interval", type=int, default=30, help="Processing interval in seconds (default: 30)")
    parser.add_argument("--max-retries", type=int, default=5, help="Maximum retry attempts (default: 5)")
    parser.add_argument("--cleanup-interval", type=int, default=300, help="Cleanup interval in seconds (default: 300)")
    parser.add_argument("--status", action="store_true", help="Show current status and exit")
    
    args = parser.parse_args()
    
    processor = RetryProcessor(
        processing_interval=args.interval,
        max_retry_attempts=args.max_retries,
        cleanup_interval=args.cleanup_interval
    )
    
    if args.status:
        status = processor.get_status()
        print(json.dumps(status, indent=2, default=str))
        return
    
    # Run the processor
    await processor.run()


if __name__ == "__main__":
    asyncio.run(main())
