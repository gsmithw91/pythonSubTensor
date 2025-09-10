"""
Core Infrastructure Services

This package contains fundamental infrastructure services that provide
base functionality for other services in the system.

Services:
- GenericDBService: Database abstraction layer for SQLite operations
- RetryProcessor: Retry logic infrastructure for failed operations
"""

from .generic_db_service import GenericDBService

__all__ = ['GenericDBService']
