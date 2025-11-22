"""
Compatibility shim for legacy import path expected by tests:

from services.rebalance_execution_service import RebalanceExecutionService

Re-exports the implementation from services.execution.rebalance_execution_service.
"""

from services.execution.rebalance_execution_service import RebalanceExecutionService  # noqa: F401

