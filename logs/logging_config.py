"""
Logging configuration and decorators for backward compatibility.
This module provides the log_tool_wrapper that some tools expect.
"""

from functools import wraps
from .logger import log_tool_call, logger

def log_tool_wrapper(tool_name: str):
    """
    Decorator wrapper for tool logging - provides backward compatibility.
    
    Args:
        tool_name: Name of the tool being wrapped
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator

# Export for backward compatibility
__all__ = ['log_tool_wrapper']
