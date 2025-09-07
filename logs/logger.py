"""
Comprehensive logging system for Bittensor Python SubTensor application.
Provides specialized loggers for different components and operations.
"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union
import json
import traceback
from functools import wraps
import time

# Ensure logs directory exists
LOGS_DIR = Path(__file__).parent
LOGS_DIR.mkdir(exist_ok=True)

# Color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def setup_logger(
    name: str,
    log_file: Optional[str] = None,
    level: int = logging.INFO,
    format_string: Optional[str] = None,
    console_output: bool = True,
    file_output: bool = True
) -> logging.Logger:
    """
    Set up a logger with both file and console handlers.
    
    Args:
        name: Logger name
        log_file: Path to log file (if None, uses name.log in logs directory)
        level: Logging level
        format_string: Custom format string
        console_output: Whether to output to console
        file_output: Whether to output to file
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Avoid adding duplicate handlers
    if logger.handlers:
        return logger
    
    logger.setLevel(level)
    
    # Default format
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    formatter = logging.Formatter(format_string)
    
    # File handler
    if file_output:
        if log_file is None:
            log_file = LOGS_DIR / f"{name}.log"
        else:
            log_file = Path(log_file)
            log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    # Console handler with color support
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        
        # Color formatter for console
        class ColorFormatter(logging.Formatter):
            def format(self, record):
                if record.levelno == logging.DEBUG:
                    record.levelname = f"{Colors.OKCYAN}{record.levelname}{Colors.ENDC}"
                elif record.levelno == logging.INFO:
                    record.levelname = f"{Colors.OKGREEN}{record.levelname}{Colors.ENDC}"
                elif record.levelno == logging.WARNING:
                    record.levelname = f"{Colors.WARNING}{record.levelname}{Colors.ENDC}"
                elif record.levelno == logging.ERROR:
                    record.levelname = f"{Colors.FAIL}{record.levelname}{Colors.ENDC}"
                elif record.levelno == logging.CRITICAL:
                    record.levelname = f"{Colors.FAIL}{Colors.BOLD}{record.levelname}{Colors.ENDC}"
                return super().format(record)
        
        color_formatter = ColorFormatter(format_string)
        console_handler.setFormatter(color_formatter)
        logger.addHandler(console_handler)
    
    return logger

# Create specialized loggers for different components
logger = setup_logger("bittensor", "logs/bittensor.log")
orchestrator_logger = setup_logger("orchestrator", "logs/orchestrator.log")
stake_logger = setup_logger("stake", "logs/stake.log")
strategy_logger = setup_logger("strategy", "logs/strategy.log")
decision_logger = setup_logger("decision", "logs/decision.log")
analysis_logger = setup_logger("analysis", "logs/analysis.log")
data_loader_logger = setup_logger("data_loader", "logs/data_loader.log")
data_export_logger = setup_logger("data_export", "logs/data_export.log")
api_logger = setup_logger("api", "logs/api.log")
alert_logger = setup_logger("alert", "logs/alert.log")
database_logger = setup_logger("database", "logs/database.log")
mining_logger = setup_logger("mining", "logs/mining.log")

# Logging function for tool calls (supports both decorator and direct call patterns)
def log_tool_call(
    tool_name: str, 
    kwargs_or_logger: Optional[Union[Dict, logging.Logger]] = None, 
    result: Optional[Any] = None, 
    success: Optional[bool] = None, 
    error: Optional[str] = None,
    logger_instance: Optional[logging.Logger] = None,
    **additional_kwargs
):
    """
    Log tool calls - supports both decorator and direct call patterns.
    
    Usage patterns:
    1. As decorator: @log_tool_call("tool_name", logger)
    2. Direct call: log_tool_call("tool_name", kwargs, result, success=True)
    3. Simple call: log_tool_call("tool_name")
    
    Args:
        tool_name: Name of the tool being called
        kwargs_or_logger: Either kwargs dict or logger instance (for backward compatibility)
        result: Result of the tool call (for direct calls)
        success: Whether the call was successful
        error: Error message if failed
        logger_instance: Logger to use
        **additional_kwargs: Additional logging parameters
    """
    # Determine if this is being used as a decorator or direct call
    if callable(kwargs_or_logger) or (kwargs_or_logger is None and result is None and success is None):
        # Decorator pattern: @log_tool_call("tool_name", logger)
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                log = (kwargs_or_logger if isinstance(kwargs_or_logger, logging.Logger) 
                      else logger_instance or logger)
                start_time = time.time()
                
                # Log the call
                log.info(f"Tool called: {tool_name}")
                log.debug(f"Arguments: args={args}, kwargs={kwargs}")
                
                try:
                    result = func(*args, **kwargs)
                    elapsed_time = time.time() - start_time
                    
                    # Build success message
                    message = f"Tool {tool_name} completed successfully in {elapsed_time:.2f}s"
                    if additional_kwargs.get('response_size'):
                        message += f" | Response size: {additional_kwargs['response_size']} bytes"
                    
                    log.info(message)
                    log.debug(f"Result: {result}")
                    return result
                except Exception as e:
                    elapsed_time = time.time() - start_time
                    message = f"Tool {tool_name} failed after {elapsed_time:.2f}s: {str(e)}"
                    
                    log.error(message)
                    log.debug(f"Traceback: {traceback.format_exc()}")
                    raise
            
            return wrapper
        return decorator
    else:
        # Direct call pattern: log_tool_call("tool_name", kwargs, result, success=True)
        log = logger_instance or logger
        
        # Build message based on success
        if success is True or (success is None and error is None):
            message = f"Tool {tool_name} completed successfully"
            if isinstance(kwargs_or_logger, dict) and kwargs_or_logger:
                message += f" | Args: {kwargs_or_logger}"
            if result is not None:
                message += f" | Result: {str(result)[:100]}..."  # Truncate long results
            log.info(message)
        else:
            message = f"Tool {tool_name} failed"
            if error:
                message += f" | Error: {error}"
            if isinstance(kwargs_or_logger, dict) and kwargs_or_logger:
                message += f" | Args: {kwargs_or_logger}"
            log.error(message)

# Specialized logging functions for different operations

def log_stake_operation(
    operation: Optional[str] = None,
    wallet_name: Optional[str] = None,
    amount: Optional[float] = None,
    netuid: Optional[int] = None,
    success: bool = True,
    details: Optional[Dict[str, Any]] = None,
    operation_type: Optional[str] = None,
    **kwargs
):
    """Log stake-related operations."""
    # Use operation_type if provided, otherwise use operation, with fallback
    op_name = operation_type or operation or "unknown_operation"
    wallet = wallet_name or kwargs.get('wallet', 'unknown_wallet')
    message = f"Stake operation: {op_name} | Wallet: {wallet}"
    
    if amount:
        message += f" | Amount: {amount} TAO"
    if netuid is not None:
        message += f" | Subnet: {netuid}"
    if details:
        message += f" | Details: {json.dumps(details)}"
    
    # Handle any additional kwargs
    for key, value in kwargs.items():
        if value is not None and key not in ['operation_type']:
            message += f" | {key}: {value}"
    
    if success:
        stake_logger.info(f"✓ {message}")
    else:
        stake_logger.error(f"✗ {message}")

def log_command_execution(
    command: Union[str, list],
    return_code: Optional[int] = None,
    output: Optional[str] = None,
    error: Optional[str] = None
):
    """Log command execution details."""
    if isinstance(command, list):
        command = " ".join(command)
    
    logger.info(f"Executing command: {command}")
    
    if return_code is not None:
        if return_code == 0:
            logger.info(f"Command successful: {command}")
            if output:
                logger.debug(f"Output: {output[:500]}...")  # Truncate long output
        else:
            logger.error(f"Command failed with code {return_code}: {command}")
            if error:
                logger.error(f"Error: {error}")

def log_api_call(
    endpoint: str,
    method: str = "GET",
    params: Optional[Dict] = None,
    response_time: Optional[float] = None,
    duration: Optional[float] = None,
    status_code: Optional[int] = None,
    response_size: Optional[int] = None,
    error: Optional[str] = None,
    **kwargs
):
    """Log API calls and responses."""
    message = f"API {method} {endpoint}"
    if params:
        message += f" | Params: {json.dumps(params)}"
    
    # Handle both response_time and duration parameters
    timing = response_time or duration
    if timing:
        message += f" | Response time: {timing:.2f}s"
    
    if status_code:
        message += f" | Status: {status_code}"
    if response_size:
        message += f" | Response size: {response_size} bytes"
    
    # Handle any additional kwargs
    for key, value in kwargs.items():
        if value is not None:
            message += f" | {key}: {value}"
    
    if error:
        api_logger.error(f"{message} | Error: {error}")
    elif status_code and 200 <= status_code < 300:
        api_logger.info(message)
    else:
        api_logger.warning(message)

def log_data_export(
    data_type: str,
    file_path: str,
    rows: Optional[int] = None,
    size_bytes: Optional[int] = None,
    success: bool = True
):
    """Log data export operations."""
    message = f"Data export: {data_type} -> {file_path}"
    if rows:
        message += f" | Rows: {rows}"
    if size_bytes:
        size_mb = size_bytes / (1024 * 1024)
        message += f" | Size: {size_mb:.2f} MB"
    
    if success:
        data_export_logger.info(f"✓ {message}")
    else:
        data_export_logger.error(f"✗ {message}")

def log_data_combination(
    input_files: list,
    output_file: str,
    total_rows: Optional[int] = None,
    success: bool = True
):
    """Log data combination operations."""
    message = f"Combining {len(input_files)} files -> {output_file}"
    if total_rows:
        message += f" | Total rows: {total_rows}"
    
    if success:
        data_loader_logger.info(f"✓ {message}")
        data_loader_logger.debug(f"Input files: {input_files}")
    else:
        data_loader_logger.error(f"✗ {message}")

def log_file_discovery(
    directory: str,
    files_found: int,
    pattern: Optional[str] = None
):
    """Log file discovery operations."""
    message = f"File discovery in {directory}: {files_found} files found"
    if pattern:
        message += f" | Pattern: {pattern}"
    data_loader_logger.info(message)

def log_analysis_operation(
    operation: str,
    dataset: str,
    metrics: Optional[Dict[str, Any]] = None,
    success: bool = True
):
    """Log analysis operations."""
    message = f"Analysis: {operation} on {dataset}"
    if metrics:
        message += f" | Metrics: {json.dumps(metrics)}"
    
    if success:
        analysis_logger.info(f"✓ {message}")
    else:
        analysis_logger.error(f"✗ {message}")

def log_statistical_test(
    test_name: str,
    p_value: Optional[float] = None,
    test_statistic: Optional[float] = None,
    result: Optional[str] = None
):
    """Log statistical test results."""
    message = f"Statistical test: {test_name}"
    if p_value is not None:
        message += f" | p-value: {p_value:.4f}"
    if test_statistic is not None:
        message += f" | statistic: {test_statistic:.4f}"
    if result:
        message += f" | result: {result}"
    analysis_logger.info(message)

def log_visualization_creation(
    chart_type: str,
    output_path: str,
    data_points: Optional[int] = None,
    success: bool = True
):
    """Log visualization creation."""
    message = f"Visualization: {chart_type} -> {output_path}"
    if data_points:
        message += f" | Data points: {data_points}"
    
    if success:
        analysis_logger.info(f"✓ {message}")
    else:
        analysis_logger.error(f"✗ {message}")

def log_data_preprocessing(
    operation: str,
    rows_before: int,
    rows_after: int,
    columns_affected: Optional[list] = None
):
    """Log data preprocessing operations."""
    message = f"Preprocessing: {operation} | Rows: {rows_before} -> {rows_after}"
    if columns_affected:
        message += f" | Columns: {columns_affected}"
    data_loader_logger.info(message)

def log_orchestrator_workflow(
    workflow_name: str,
    step: str,
    agent: str,
    status: str = "started",
    details: Optional[Dict] = None
):
    """Log orchestrator workflow execution."""
    message = f"Workflow: {workflow_name} | Step: {step} | Agent: {agent} | Status: {status}"
    if details:
        message += f" | Details: {json.dumps(details)}"
    
    if status == "completed":
        orchestrator_logger.info(f"✓ {message}")
    elif status == "failed":
        orchestrator_logger.error(f"✗ {message}")
    else:
        orchestrator_logger.info(message)

def log_strategy_generation(
    strategy_name: str,
    strategy_type: str,
    risk_level: str,
    expected_return: Optional[float] = None,
    success: bool = True
):
    """Log strategy generation."""
    message = f"Strategy: {strategy_name} | Type: {strategy_type} | Risk: {risk_level}"
    if expected_return:
        message += f" | Expected return: {expected_return:.2%}"
    
    if success:
        strategy_logger.info(f"✓ {message}")
    else:
        strategy_logger.error(f"✗ {message}")

def log_decision_execution(
    decision_type: str,
    action: str,
    confidence: Optional[float] = None,
    impact: Optional[str] = None,
    success: bool = True
):
    """Log decision execution."""
    message = f"Decision: {decision_type} | Action: {action}"
    if confidence:
        message += f" | Confidence: {confidence:.2%}"
    if impact:
        message += f" | Impact: {impact}"
    
    if success:
        decision_logger.info(f"✓ {message}")
    else:
        decision_logger.error(f"✗ {message}")

def log_alert_triggered(
    alert_type: str,
    condition: str,
    value: Any,
    threshold: Any,
    action_taken: Optional[str] = None
):
    """Log alert triggers."""
    message = f"Alert: {alert_type} | Condition: {condition} | Value: {value} | Threshold: {threshold}"
    if action_taken:
        message += f" | Action: {action_taken}"
    alert_logger.warning(message)

def log_database_operation(
    operation: str,
    table: Optional[str] = None,
    rows_affected: Optional[int] = None,
    query: Optional[str] = None,
    success: bool = True
):
    """Log database operations."""
    message = f"Database: {operation}"
    if table:
        message += f" | Table: {table}"
    if rows_affected is not None:
        message += f" | Rows affected: {rows_affected}"
    if query:
        message += f" | Query: {query[:100]}..."  # Truncate long queries
    
    if success:
        database_logger.info(f"✓ {message}")
    else:
        database_logger.error(f"✗ {message}")

def log_mining_metrics(
    hashrate: Optional[float] = None,
    difficulty: Optional[float] = None,
    blocks_found: Optional[int] = None,
    earnings: Optional[float] = None,
    efficiency: Optional[float] = None
):
    """Log mining metrics."""
    metrics = []
    if hashrate:
        metrics.append(f"Hashrate: {hashrate:.2f} H/s")
    if difficulty:
        metrics.append(f"Difficulty: {difficulty:.2e}")
    if blocks_found is not None:
        metrics.append(f"Blocks: {blocks_found}")
    if earnings:
        metrics.append(f"Earnings: {earnings:.4f} TAO")
    if efficiency:
        metrics.append(f"Efficiency: {efficiency:.2%}")
    
    if metrics:
        mining_logger.info(" | ".join(metrics))

def log_agent_interaction(
    agent_or_user: str,
    message_or_response: str,
    tool_calls: Optional[Union[str, list]] = None,
    session_id: Optional[str] = None,
    workflow_id: Optional[str] = None
):
    """
    Log agent interactions for multi-agent coordination and debugging.
    
    Args:
        agent_or_user: Agent name or user identifier
        message_or_response: User message or agent response
        tool_calls: Tool calls made (can be string or list)
        session_id: Session identifier for tracking
        workflow_id: Workflow identifier for coordination
    """
    message = f"Agent interaction: {agent_or_user}"
    
    # Truncate long messages for readability
    if isinstance(message_or_response, str) and len(message_or_response) > 200:
        truncated_msg = message_or_response[:200] + "..."
    else:
        truncated_msg = str(message_or_response)
    
    message += f" | Message: {truncated_msg}"
    
    if tool_calls:
        if isinstance(tool_calls, list):
            tool_names = [tc.get("name", "unknown") if isinstance(tc, dict) else str(tc) for tc in tool_calls]
            message += f" | Tools: {tool_names}"
        else:
            message += f" | Tools: {tool_calls}"
    
    if session_id:
        message += f" | Session: {session_id}"
    
    if workflow_id:
        message += f" | Workflow: {workflow_id}"
    
    orchestrator_logger.info(message)

# Performance monitoring decorator
def monitor_performance(operation_name: str):
    """
    Decorator to monitor performance of operations.
    
    Args:
        operation_name: Name of the operation being monitored
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            start_memory = 0
            
            try:
                import psutil
                process = psutil.Process(os.getpid())
                start_memory = process.memory_info().rss / 1024 / 1024  # MB
            except ImportError:
                pass
            
            try:
                result = func(*args, **kwargs)
                elapsed_time = time.time() - start_time
                
                end_memory = 0
                if start_memory > 0:
                    try:
                        import psutil
                        process = psutil.Process(os.getpid())
                        end_memory = process.memory_info().rss / 1024 / 1024  # MB
                        memory_used = end_memory - start_memory
                        logger.info(
                            f"Performance: {operation_name} | "
                            f"Time: {elapsed_time:.2f}s | "
                            f"Memory: {memory_used:.2f} MB"
                        )
                    except:
                        logger.info(f"Performance: {operation_name} | Time: {elapsed_time:.2f}s")
                else:
                    logger.info(f"Performance: {operation_name} | Time: {elapsed_time:.2f}s")
                
                return result
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(
                    f"Performance: {operation_name} failed after {elapsed_time:.2f}s: {str(e)}"
                )
                raise
        
        return wrapper
    return decorator

# Utility function to get logger for a specific module
def get_logger(name: str) -> logging.Logger:
    """
    Get or create a logger for a specific module.
    
    Args:
        name: Module name
    
    Returns:
        Logger instance
    """
    return setup_logger(name, f"logs/{name}.log")

# Log rotation utility
def rotate_logs(max_size_mb: int = 100, max_files: int = 5):
    """
    Rotate log files when they exceed max size.
    
    Args:
        max_size_mb: Maximum size in MB before rotation
        max_files: Maximum number of backup files to keep
    """
    for log_file in LOGS_DIR.glob("*.log"):
        if log_file.stat().st_size > max_size_mb * 1024 * 1024:
            # Rotate the file
            for i in range(max_files - 1, 0, -1):
                old_file = log_file.with_suffix(f".log.{i}")
                new_file = log_file.with_suffix(f".log.{i+1}")
                if old_file.exists():
                    if new_file.exists():
                        new_file.unlink()
                    old_file.rename(new_file)
            
            # Move current log to .1
            backup_file = log_file.with_suffix(".log.1")
            if backup_file.exists():
                backup_file.unlink()
            log_file.rename(backup_file)
            
            # Create new empty log file
            log_file.touch()
            logger.info(f"Rotated log file: {log_file}")

# Initialize log rotation on import
if __name__ != "__main__":
    try:
        rotate_logs()
    except Exception as e:
        logger.warning(f"Could not rotate logs: {e}")

# Export all public functions and loggers
__all__ = [
    'setup_logger',
    'logger',
    'orchestrator_logger',
    'stake_logger',
    'strategy_logger',
    'decision_logger',
    'analysis_logger',
    'data_loader_logger',
    'data_export_logger',
    'api_logger',
    'alert_logger',
    'database_logger',
    'mining_logger',
    'log_tool_call',
    'log_stake_operation',
    'log_command_execution',
    'log_api_call',
    'log_data_export',
    'log_data_combination',
    'log_file_discovery',
    'log_analysis_operation',
    'log_statistical_test',
    'log_visualization_creation',
    'log_data_preprocessing',
    'log_orchestrator_workflow',
    'log_strategy_generation',
    'log_decision_execution',
    'log_alert_triggered',
    'log_database_operation',
    'log_mining_metrics',
    'log_agent_interaction',
    'monitor_performance',
    'get_logger',
    'rotate_logs',
]
