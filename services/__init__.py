"""
Bittensor Services Package

Lightweight package initializer to avoid heavy side-effects during import.

Guidance:
- Import concrete implementations directly, e.g.:
  - from services.core.generic_db_service import GenericDBService
  - from services.execution.rebalance_execution_service import RebalanceExecutionService
- Subpackages are discovered normally; we deliberately avoid importing them
  here to keep test/runtime imports fast and dependency-light.
"""

# Declare available subpackages for linters and IDEs without importing them
__all__ = [
    'alerts',
    'discord',
    'notify',
    'core',
    'data',
    'monitoring',
    'execution',
]
