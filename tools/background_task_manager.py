"""
Background Task Manager for Long-Running Operations

This module provides asynchronous task execution to prevent blocking operations
from interfering with other system tasks.
"""

import asyncio
import threading
import time
import uuid
from typing import Dict, Any, Callable, Optional
from datetime import datetime
import json
from config.logging_config import get_logger

logger = get_logger(__name__, extra={"service": "background"})

class BackgroundTaskManager:
    """Manages long-running background tasks to prevent system blocking."""
    
    def __init__(self):
        self.active_tasks: Dict[str, Dict[str, Any]] = {}
        self.completed_tasks: Dict[str, Dict[str, Any]] = {}
        self.task_results_path = "data/background_tasks"
        self._ensure_results_directory()
    
    def _ensure_results_directory(self):
        """Ensure the results directory exists."""
        import os
        os.makedirs(self.task_results_path, exist_ok=True)
    
    def start_background_task(
        self, 
        task_function: Callable,
        task_args: tuple = (),
        task_kwargs: Dict[str, Any] = None,
        task_name: str = "background_task",
        task_description: str = "Long-running background task"
    ) -> str:
        """
        Start a background task without blocking the main thread.
        
        Args:
            task_function: The function to execute in background
            task_args: Positional arguments for the function
            task_kwargs: Keyword arguments for the function
            task_name: Name identifier for the task
            task_description: Human-readable description
            
        Returns:
            task_id: Unique identifier for tracking the task
        """
        if task_kwargs is None:
            task_kwargs = {}
            
        task_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now()
        
        task_info = {
            "task_id": task_id,
            "task_name": task_name,
            "task_description": task_description,
            "status": "starting",
            "start_time": timestamp.isoformat(),
            "progress": 0,
            "result": None,
            "error": None,
            "estimated_completion": None,
            "cancel_requested": False
        }
        
        self.active_tasks[task_id] = task_info
        
        # Start task in separate thread
        thread = threading.Thread(
            target=self._execute_task,
            args=(task_id, task_function, task_args, task_kwargs),
            daemon=True
        )
        thread.start()
        
        logger.info(f"Started background task '{task_name}' with ID: {task_id}")
        return task_id
    
    def _execute_task(
        self, 
        task_id: str, 
        task_function: Callable,
        task_args: tuple,
        task_kwargs: Dict[str, Any]
    ):
        """Execute the task in background thread."""
        try:
            # Update status to running
            self.active_tasks[task_id]["status"] = "running"
            self.active_tasks[task_id]["progress"] = 10
            
            # Execute the actual task
            start_time = time.time()
            # Inject task_id into kwargs so tasks can check cancellation
            task_kwargs_with_id = dict(task_kwargs or {})
            task_kwargs_with_id.setdefault("task_id", task_id)
            result = task_function(*task_args, **task_kwargs_with_id)
            execution_time = time.time() - start_time
            
            # Task completed successfully (note: cooperative cancellation not enforced here)
            task_info = self.active_tasks.pop(task_id)
            task_info.update({
                "status": "completed",
                "progress": 100,
                "result": result,
                "end_time": datetime.now().isoformat(),
                "execution_time": execution_time
            })
            
            self.completed_tasks[task_id] = task_info
            
            # Save result to file
            self._save_task_result(task_id, task_info)
            
            logger.info(f"Background task {task_id} completed in {execution_time:.2f}s")
            
        except Exception as e:
            # Task failed
            error_msg = str(e)
            logger.error(f"Background task {task_id} failed: {error_msg}")
            
            if task_id in self.active_tasks:
                task_info = self.active_tasks.pop(task_id)
                task_info.update({
                    "status": "failed",
                    "progress": 0,
                    "error": error_msg,
                    "end_time": datetime.now().isoformat()
                })
                
                self.completed_tasks[task_id] = task_info
                self._save_task_result(task_id, task_info)
    
    def _save_task_result(self, task_id: str, task_info: Dict[str, Any]):
        """Save task result to file."""
        try:
            result_file = f"{self.task_results_path}/task_{task_id}.json"
            with open(result_file, 'w') as f:
                json.dump(task_info, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save task result for {task_id}: {e}")
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a task."""
        if task_id in self.active_tasks:
            return self.active_tasks[task_id].copy()
        elif task_id in self.completed_tasks:
            return self.completed_tasks[task_id].copy()
        else:
            return None

    def request_cancel(self, task_id: str) -> bool:
        """Request cancellation of a running task. Cooperative; task must check the flag.
        Returns True if the task existed and the flag was set.
        """
        ti = self.active_tasks.get(task_id)
        if not ti:
            return False
        ti["cancel_requested"] = True
        return True

    def is_cancel_requested(self, task_id: str) -> bool:
        ti = self.active_tasks.get(task_id)
        if not ti:
            return False
        return bool(ti.get("cancel_requested"))
    
    def list_active_tasks(self) -> Dict[str, Dict[str, Any]]:
        """Get all currently active tasks."""
        return self.active_tasks.copy()
    
    def list_recent_tasks(self, limit: int = 10) -> Dict[str, Dict[str, Any]]:
        """Get recently completed tasks."""
        sorted_tasks = sorted(
            self.completed_tasks.items(),
            key=lambda x: x[1].get("end_time", ""),
            reverse=True
        )
        return dict(sorted_tasks[:limit])
    
    def cleanup_old_tasks(self, max_age_hours: int = 24):
        """Clean up old completed tasks."""
        current_time = datetime.now()
        cutoff_time = current_time.timestamp() - (max_age_hours * 3600)
        
        tasks_to_remove = []
        for task_id, task_info in self.completed_tasks.items():
            try:
                end_time = datetime.fromisoformat(task_info.get("end_time", ""))
                if end_time.timestamp() < cutoff_time:
                    tasks_to_remove.append(task_id)
            except (ValueError, TypeError):
                # If we can't parse the time, keep the task
                continue
        
        for task_id in tasks_to_remove:
            del self.completed_tasks[task_id]
            # Also try to remove the result file
            try:
                import os
                result_file = f"{self.task_results_path}/task_{task_id}.json"
                if os.path.exists(result_file):
                    os.remove(result_file)
            except Exception as e:
                logger.error(f"Failed to cleanup task file for {task_id}: {e}")
        
        logger.info(f"Cleaned up {len(tasks_to_remove)} old tasks")

# Global task manager instance
task_manager = BackgroundTaskManager()

def run_background_task(
    task_function: Callable,
    task_args: tuple = (),
    task_kwargs: Dict[str, Any] = None,
    task_name: str = "background_task",
    task_description: str = "Long-running background task"
) -> str:
    """
    Convenience function to start a background task.
    
    Returns:
        task_id: Unique identifier for tracking the task
    """
    return task_manager.start_background_task(
        task_function, task_args, task_kwargs, task_name, task_description
    )

def get_task_status(task_id: str) -> Optional[Dict[str, Any]]:
    """Get status of a background task."""
    return task_manager.get_task_status(task_id)

def list_active_tasks() -> Dict[str, Dict[str, Any]]:
    """List all active background tasks."""
    return task_manager.list_active_tasks()

def list_recent_tasks(limit: int = 10) -> Dict[str, Dict[str, Any]]:
    """List recently completed background tasks."""
    return task_manager.list_recent_tasks(limit)

def cancel_task(task_id: str) -> bool:
    """Request cancellation of a running task (best-effort)."""
    return task_manager.request_cancel(task_id)

def is_cancel_requested(task_id: str) -> bool:
    """Check if a cancellation was requested for a task."""
    return task_manager.is_cancel_requested(task_id)
