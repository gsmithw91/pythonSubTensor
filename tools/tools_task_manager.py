"""
Task Management Tools for Background Operations

Provides LangChain tools for monitoring and managing background tasks.
"""

from langchain_core.tools import tool
from typing import Dict, Any, List, Optional
import logging

from config.logging_config import get_logger
logger = get_logger(__name__, extra={"service": "task_mgr"})

@tool
def get_task_status(task_id: str) -> Dict[str, Any]:
    """
    Get the current status and progress of a background task.
    
    Args:
        task_id: The unique identifier of the task to check
        
    Returns:
        Dict containing task status, progress, and results
    """
    try:
        from tools.background_task_manager import get_task_status as _get_status
        
        status = _get_status(task_id)
        if status is None:
            return {
                "success": False,
                "error": "Task not found",
                "message": f"No task found with ID: {task_id}"
            }
        
        # Format the response for better readability
        result = {
            "success": True,
            "task_id": task_id,
            "task_name": status.get("task_name", "Unknown"),
            "description": status.get("task_description", ""),
            "status": status.get("status", "unknown"),
            "progress": status.get("progress", 0),
            "start_time": status.get("start_time", ""),
            "execution_time": status.get("execution_time", 0) if status.get("status") == "completed" else None,
            "message": f"Task '{status.get('task_name', task_id)}' is {status.get('status', 'unknown')}"
        }
        
        # Add result or error details if available
        if status.get("result"):
            result["result"] = status["result"]
        if status.get("error"):
            result["error"] = status["error"]
            
        return result
        
    except Exception as e:
        logger.error(f"Error getting task status for {task_id}: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get task status: {str(e)}"
        }

@tool
def list_active_tasks() -> Dict[str, Any]:
    """
    List all currently running background tasks.
    
    Returns:
        Dict containing active tasks and their status
    """
    try:
        from tools.background_task_manager import list_active_tasks as _list_active
        
        active_tasks = _list_active()
        
        if not active_tasks:
            return {
                "success": True,
                "active_tasks": [],
                "count": 0,
                "message": "No active background tasks"
            }
        
        # Format tasks for display
        formatted_tasks = []
        for task_id, task_info in active_tasks.items():
            formatted_tasks.append({
                "task_id": task_id,
                "task_name": task_info.get("task_name", "Unknown"),
                "description": task_info.get("task_description", ""),
                "status": task_info.get("status", "unknown"),
                "progress": task_info.get("progress", 0),
                "start_time": task_info.get("start_time", "")
            })
        
        return {
            "success": True,
            "active_tasks": formatted_tasks,
            "count": len(formatted_tasks),
            "message": f"Found {len(formatted_tasks)} active background task(s)"
        }
        
    except Exception as e:
        logger.error(f"Error listing active tasks: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to list active tasks: {str(e)}"
        }

@tool
def list_recent_tasks(limit: int = 10) -> Dict[str, Any]:
    """
    List recently completed background tasks.
    
    Args:
        limit: Maximum number of recent tasks to return (default: 10)
        
    Returns:
        Dict containing recent tasks and their results
    """
    try:
        from tools.background_task_manager import list_recent_tasks as _list_recent
        
        recent_tasks = _list_recent(limit=limit)
        
        if not recent_tasks:
            return {
                "success": True,
                "recent_tasks": [],
                "count": 0,
                "message": "No recent background tasks"
            }
        
        # Format tasks for display
        formatted_tasks = []
        for task_id, task_info in recent_tasks.items():
            formatted_task = {
                "task_id": task_id,
                "task_name": task_info.get("task_name", "Unknown"),
                "description": task_info.get("task_description", ""),
                "status": task_info.get("status", "unknown"),
                "start_time": task_info.get("start_time", ""),
                "end_time": task_info.get("end_time", ""),
                "execution_time": task_info.get("execution_time", 0)
            }
            
            # Add success/failure info
            if task_info.get("error"):
                formatted_task["error"] = task_info["error"]
            elif task_info.get("result"):
                # Include summary of result if it's a dict
                result = task_info["result"]
                if isinstance(result, dict):
                    formatted_task["result_summary"] = {
                        "success": result.get("success", False),
                        "message": result.get("message", "")
                    }
                else:
                    formatted_task["result"] = str(result)[:200]  # Truncate long results
            
            formatted_tasks.append(formatted_task)
        
        return {
            "success": True,
            "recent_tasks": formatted_tasks,
            "count": len(formatted_tasks),
            "message": f"Found {len(formatted_tasks)} recent background task(s)"
        }
        
    except Exception as e:
        logger.error(f"Error listing recent tasks: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to list recent tasks: {str(e)}"
        }

@tool
def cleanup_old_tasks(max_age_hours: int = 24) -> Dict[str, Any]:
    """
    Clean up old completed background tasks.
    
    Args:
        max_age_hours: Maximum age in hours for tasks to keep (default: 24)
        
    Returns:
        Dict containing cleanup summary
    """
    try:
        from tools.background_task_manager import task_manager
        
        initial_count = len(task_manager.completed_tasks)
        task_manager.cleanup_old_tasks(max_age_hours=max_age_hours)
        final_count = len(task_manager.completed_tasks)
        
        cleaned_count = initial_count - final_count
        
        return {
            "success": True,
            "cleaned_tasks": cleaned_count,
            "remaining_tasks": final_count,
            "max_age_hours": max_age_hours,
            "message": f"Cleaned up {cleaned_count} old tasks (older than {max_age_hours}h), {final_count} tasks remaining"
        }
        
    except Exception as e:
        logger.error(f"Error cleaning up old tasks: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to cleanup old tasks: {str(e)}"
        }
