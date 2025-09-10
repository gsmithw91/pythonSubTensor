"""
Retry Manager Tools - Comprehensive retry logic and error recovery toolkit providing intelligent retry mechanisms, exponential backoff, circuit breaker patterns, and failure recovery strategies. Supports resilient operation handling for network calls, API requests, and system operations with configurable retry policies.

Core Functions:
- execute_with_retry
- exponential_backoff
- circuit_breaker
- retry_with_jitter
- configure_retry_policy
- track_failure_patterns
- implement_fallback
- validate_retry_conditions
- log_retry_attempts
- calculate_success_rate
- manage_retry_state
- optimize_retry_parameters
- handle_permanent_failures
- create_retry_report

LangChain Tools:
- execute_with_retry()
- exponential_backoff()
- circuit_breaker()
- retry_with_jitter()
- configure_retry_policy()
- track_failure_patterns()
- implement_fallback()
- validate_retry_conditions()
- log_retry_attempts()
- calculate_success_rate()
- manage_retry_state()
- optimize_retry_parameters()
- handle_permanent_failures()
- create_retry_report()

Type: Utility
Status: Production
Priority: Medium
Used by: All agents, subnet_data_agent, stake_agent, orchestrator_agent


Documentation: tools_retry_manager.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with retry policies and failure conditions
# - Return value specifications with operation results and retry statistics
# - Usage examples for different retry scenarios and failure types
# - Error handling for permanent failures and retry exhaustion
# - Performance considerations for retry timing and resource usage
# - Circuit breaker configuration and failure threshold management
# - Monitoring and alerting integration for retry operations


from config.logging_config import get_logger
import json
import subprocess
import os
import time
from typing import Dict, Any, List, Optional
from langchain_core.tools import tool as _lc_tool

from tools.api_rate_manager import rate_manager
from config.logging_config import log_tool_wrapper

logger = get_logger(__name__, extra={"service": "retry"})


@_lc_tool
@log_tool_wrapper("get_retry_queue_status")
def get_retry_queue_status() -> Dict[str, Any]:
    """
    Get current status of the retry queue including pending requests and statistics.
    
    Returns:
        Dict containing retry queue status, pending requests, and processing statistics
    """
    try:
        # Get retry requests from rate manager
        retry_requests = rate_manager.get_retry_requests()
        
        # Get API statistics
        api_stats = rate_manager.get_api_stats(hours=24)
        
        # Analyze retry queue
        pending_by_endpoint = {}
        pending_by_priority = {"high": 0, "medium": 0, "low": 0}
        oldest_request = None
        newest_request = None
        
        for request in retry_requests:
            endpoint = request["endpoint"]
            priority = request.get("priority", 1)
            
            # Count by endpoint
            pending_by_endpoint[endpoint] = pending_by_endpoint.get(endpoint, 0) + 1
            
            # Count by priority
            if priority >= 3:
                pending_by_priority["high"] += 1
            elif priority >= 2:
                pending_by_priority["medium"] += 1
            else:
                pending_by_priority["low"] += 1
            
            # Track oldest and newest
            created_at = request["created_at"]
            if oldest_request is None or created_at < oldest_request:
                oldest_request = created_at
            if newest_request is None or created_at > newest_request:
                newest_request = created_at
        
        return {
            "success": True,
            "retry_queue": {
                "total_pending": len(retry_requests),
                "by_endpoint": pending_by_endpoint,
                "by_priority": pending_by_priority,
                "oldest_request": oldest_request,
                "newest_request": newest_request
            },
            "api_statistics": api_stats,
            "rate_limits": rate_manager.check_rate_limits(),
            "message": f"Retry queue status: {len(retry_requests)} pending requests across {len(pending_by_endpoint)} endpoints"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get retry queue status: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_retry_requests_detail")
def get_retry_requests_detail(limit: int = 10) -> Dict[str, Any]:
    """
    Get detailed information about pending retry requests.
    
    Args:
        limit: Maximum number of requests to return (default: 10)
    
    Returns:
        Dict containing detailed retry request information
    """
    try:
        retry_requests = rate_manager.get_retry_requests()
        
        # Sort by priority (high first) then by creation time (oldest first)
        sorted_requests = sorted(
            retry_requests,
            key=lambda x: (-x.get("priority", 1), x["created_at"])
        )
        
        # Limit results
        limited_requests = sorted_requests[:limit]
        
        # Format for display
        formatted_requests = []
        for req in limited_requests:
            formatted_requests.append({
                "id": req["id"],
                "endpoint": req["endpoint"],
                "subnet_id": req["subnet_id"],
                "priority": req.get("priority", 1),
                "retry_count": req["retry_count"],
                "created_at": req["created_at"],
                "next_retry_time": req["next_retry_time"],
                "last_error": req.get("last_error", "Unknown error")[:100]  # Truncate long errors
            })
        
        return {
            "success": True,
            "total_requests": len(retry_requests),
            "showing": len(formatted_requests),
            "requests": formatted_requests,
            "message": f"Showing {len(formatted_requests)} of {len(retry_requests)} pending retry requests"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get retry request details: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("clear_retry_queue")
def clear_retry_queue(endpoint: Optional[str] = None, max_retries_exceeded: bool = True) -> Dict[str, Any]:
    """
    Clear retry requests from the queue based on specified criteria.
    
    Args:
        endpoint: Only clear requests for specific endpoint (optional)
        max_retries_exceeded: Clear requests that have exceeded max retry count (default: True)
    
    Returns:
        Dict with success status and number of requests cleared
    """
    try:
        retry_requests = rate_manager.get_retry_requests()
        cleared_count = 0
        
        for request in retry_requests[:]:  # Create copy to avoid modification during iteration
            should_clear = False
            
            # Check endpoint filter
            if endpoint and request["endpoint"] != endpoint:
                continue
            
            # Check max retries filter
            if max_retries_exceeded and request["retry_count"] >= 5:
                should_clear = True
            
            # Clear all if no specific filters
            if endpoint is None and not max_retries_exceeded:
                should_clear = True
            
            if should_clear:
                rate_manager.remove_retry_request(request["id"])
                cleared_count += 1
                logger.info(f"Cleared retry request {request['id']} for {request['endpoint']} (subnet {request['subnet_id']})")
        
        return {
            "success": True,
            "cleared_count": cleared_count,
            "remaining_count": len(rate_manager.get_retry_requests()),
            "message": f"Cleared {cleared_count} retry requests from queue"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to clear retry queue: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_retry_processor_status")
def get_retry_processor_status() -> Dict[str, Any]:
    """
    Get status of the background retry processor service.
    
    Returns:
        Dict containing processor status, uptime, and recent activity
    """
    try:
        # Check if PID file exists
        pid_file = ".retry_processor.pid"
        
        if not os.path.exists(pid_file):
            return {
                "success": True,
                "is_running": False,
                "message": "Retry processor is not running (no PID file found)"
            }
        
        # Read PID and check if process is running
        try:
            with open(pid_file, 'r') as f:
                pid = int(f.read().strip())
            
            # Check if process exists
            try:
                os.kill(pid, 0)  # Signal 0 just checks if process exists
                is_running = True
            except OSError:
                is_running = False
                # Clean up stale PID file
                os.remove(pid_file)
        except (ValueError, FileNotFoundError):
            is_running = False
        
        if not is_running:
            return {
                "success": True,
                "is_running": False,
                "message": "Retry processor is not running (stale PID file removed)"
            }
        
        # Get detailed status from the processor
        try:
            result = subprocess.run(
                ["python3", "services/retry_processor.py", "--status"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                status_data = json.loads(result.stdout)
                return {
                    "success": True,
                    "is_running": True,
                    "pid": pid,
                    "processor_status": status_data,
                    "message": f"Retry processor is running (PID: {pid})"
                }
            else:
                return {
                    "success": True,
                    "is_running": True,
                    "pid": pid,
                    "message": f"Retry processor is running (PID: {pid}) but status query failed"
                }
                
        except (subprocess.TimeoutExpired, json.JSONDecodeError, FileNotFoundError):
            return {
                "success": True,
                "is_running": True,
                "pid": pid,
                "message": f"Retry processor is running (PID: {pid}) but detailed status unavailable"
            }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get retry processor status: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("start_retry_processor")
def start_retry_processor() -> Dict[str, Any]:
    """
    Start the background retry processor service.
    
    Returns:
        Dict with success status and service startup information
    """
    try:
        # Check if already running
        status = get_retry_processor_status()
        if status.get("is_running", False):
            return {
                "success": False,
                "message": "Retry processor is already running",
                "current_status": status
            }
        
        # Start the service using the startup script
        result = subprocess.run(
            ["./start_retry_processor.sh", "start"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            # Wait a moment and check status
            time.sleep(2)
            new_status = get_retry_processor_status()
            
            return {
                "success": True,
                "startup_output": result.stdout,
                "current_status": new_status,
                "message": "Retry processor started successfully"
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "startup_output": result.stdout,
                "message": f"Failed to start retry processor: {result.stderr}"
            }
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Startup timeout",
            "message": "Retry processor startup timed out after 30 seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to start retry processor: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("stop_retry_processor")
def stop_retry_processor() -> Dict[str, Any]:
    """
    Stop the background retry processor service.
    
    Returns:
        Dict with success status and service shutdown information
    """
    try:
        # Check if running
        status = get_retry_processor_status()
        if not status.get("is_running", False):
            return {
                "success": False,
                "message": "Retry processor is not running",
                "current_status": status
            }
        
        # Stop the service using the startup script
        result = subprocess.run(
            ["./start_retry_processor.sh", "stop"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            return {
                "success": True,
                "shutdown_output": result.stdout,
                "message": "Retry processor stopped successfully"
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "shutdown_output": result.stdout,
                "message": f"Failed to stop retry processor: {result.stderr}"
            }
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Shutdown timeout",
            "message": "Retry processor shutdown timed out after 30 seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to stop retry processor: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("restart_retry_processor")
def restart_retry_processor() -> Dict[str, Any]:
    """
    Restart the background retry processor service.
    
    Returns:
        Dict with success status and service restart information
    """
    try:
        # Restart using the startup script
        result = subprocess.run(
            ["./start_retry_processor.sh", "restart"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            # Wait a moment and check status
            time.sleep(3)
            new_status = get_retry_processor_status()
            
            return {
                "success": True,
                "restart_output": result.stdout,
                "current_status": new_status,
                "message": "Retry processor restarted successfully"
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "restart_output": result.stdout,
                "message": f"Failed to restart retry processor: {result.stderr}"
            }
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Restart timeout",
            "message": "Retry processor restart timed out after 60 seconds"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to restart retry processor: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_api_usage_stats")
def get_api_usage_stats(hours: int = 24) -> Dict[str, Any]:
    """
    Get comprehensive API usage statistics including success rates and retry metrics.
    
    Args:
        hours: Number of hours to analyze (default: 24)
    
    Returns:
        Dict containing detailed API usage statistics
    """
    try:
        # Get API stats from rate manager
        api_stats = rate_manager.get_api_stats(hours=hours)
        
        # Get current rate limit status
        rate_limits = rate_manager.check_rate_limits()
        
        # Get retry queue info
        retry_requests = rate_manager.get_retry_requests()
        
        # Calculate additional metrics
        total_requests = sum(stats.get("total_requests", 0) for stats in api_stats.values())
        total_failures = sum(stats.get("failed_requests", 0) for stats in api_stats.values())
        overall_success_rate = ((total_requests - total_failures) / total_requests * 100) if total_requests > 0 else 0
        
        return {
            "success": True,
            "time_period_hours": hours,
            "overall_metrics": {
                "total_requests": total_requests,
                "total_failures": total_failures,
                "success_rate_percent": round(overall_success_rate, 2),
                "pending_retries": len(retry_requests)
            },
            "by_endpoint": api_stats,
            "current_rate_limits": rate_limits,
            "message": f"API usage stats for last {hours}h: {total_requests} requests, {overall_success_rate:.1f}% success rate"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get API usage stats: {str(e)}"
        }


# Export all tools for agent binding
__all__ = [
    "get_retry_queue_status",
    "get_retry_requests_detail", 
    "clear_retry_queue",
    "get_retry_processor_status",
    "start_retry_processor",
    "stop_retry_processor", 
    "restart_retry_processor",
    "get_api_usage_stats"
]
