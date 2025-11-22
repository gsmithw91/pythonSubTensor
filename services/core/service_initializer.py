#!/usr/bin/env python3
"""
Service Initialization Framework
Provides robust service initialization with graceful degradation for optional services
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Type, Union
from dataclasses import dataclass

from config.logging_config import get_logger
from services.base.service_interface import BaseService

logger = get_logger("service_initializer")


class ServiceInitializationError(Exception):
    """Raised when a required service fails to initialize"""
    pass


@dataclass
class ServiceConfig:
    """Configuration for service initialization"""
    service_class: Type[BaseService]
    config: Dict[str, Any]
    required: bool = True
    timeout: float = 30.0
    retry_count: int = 3
    retry_delay: float = 1.0


class ServiceInitializer:
    """
    Robust service initialization with graceful degradation
    """
    
    def __init__(self):
        self.failed_services: List[str] = []
        self.initialized_services: Dict[str, BaseService] = {}
        self.optional_services = {
            'discord_bot', 'email_notifier', 'slack_notifier', 
            'telegram_notifier', 'webhook_notifier'
        }
    
    async def initialize_service(
        self, 
        service_name: str,
        service_class: Type[BaseService], 
        config: Dict[str, Any], 
        required: bool = True,
        timeout: float = 30.0,
        retry_count: int = 3
    ) -> Optional[BaseService]:
        """
        Initialize a single service with retry logic and graceful degradation
        
        Args:
            service_name: Name of the service for logging
            service_class: Service class to instantiate
            config: Configuration dictionary
            required: Whether service is required for system operation
            timeout: Timeout for service initialization
            retry_count: Number of retry attempts
            
        Returns:
            Initialized service instance or None if optional service fails
            
        Raises:
            ServiceInitializationError: If required service fails to initialize
        """
        for attempt in range(retry_count):
            try:
                logger.info(f"Initializing {service_name} (attempt {attempt + 1}/{retry_count})")
                
                # Validate and clean configuration
                validated_config = self.validate_config(config)
                
                # Create service instance
                service = service_class(**validated_config)
                
                # Start the service with timeout
                start_task = asyncio.create_task(service.start())
                try:
                    success = await asyncio.wait_for(start_task, timeout=timeout)
                    if success:
                        # Verify service health
                        health = service.health_check()
                        if health.get('status') == 'error':
                            raise Exception(f"Service health check failed: {health.get('details', {})}")
                        
                        self.initialized_services[service_name] = service
                        logger.info(f"Successfully initialized {service_name}")
                        return service
                    else:
                        raise Exception("Service start() returned False")
                        
                except asyncio.TimeoutError:
                    raise Exception(f"Service initialization timed out after {timeout}s")
                    
            except Exception as e:
                error_msg = f"Failed to initialize {service_name}: {e}"
                logger.warning(error_msg)
                
                if attempt < retry_count - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue
                
                # Final attempt failed
                if required and service_name not in self.optional_services:
                    raise ServiceInitializationError(f"Required service {service_name} failed: {e}")
                else:
                    self.failed_services.append(service_name)
                    logger.warning(f"Optional service {service_name} failed, continuing: {e}")
                    return None
        
        return None
    
    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and clean configuration, preventing empty string parsing errors
        
        Args:
            config: Raw configuration dictionary
            
        Returns:
            Validated configuration dictionary
        """
        validated = {}
        
        for key, value in config.items():
            if isinstance(value, str) and value.strip() == '':
                # Handle empty strings based on key type
                if key.endswith('_seconds') or key.endswith('_timeout'):
                    validated[key] = 300  # Default timeout
                elif key.endswith('_port'):
                    validated[key] = None  # Let service handle default
                elif key.endswith('_limits') or key.endswith('_config'):
                    validated[key] = {}  # Empty dict for JSON configs
                else:
                    validated[key] = None  # None for other empty strings
            elif isinstance(value, str) and key.endswith('_limits'):
                # Try to parse JSON strings
                try:
                    import json
                    validated[key] = json.loads(value)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON for {key}: {value}, using empty dict")
                    validated[key] = {}
            else:
                validated[key] = value
        
        return validated
    
    async def initialize_all_services(
        self, 
        service_configs: Dict[str, ServiceConfig]
    ) -> Dict[str, BaseService]:
        """
        Initialize all services with proper dependency ordering
        
        Args:
            service_configs: Dictionary mapping service names to ServiceConfig objects
            
        Returns:
            Dictionary of successfully initialized services
        """
        logger.info(f"Initializing {len(service_configs)} services")
        
        # Define initialization order (dependencies first)
        initialization_order = [
            'config_service', 'logging_service', 'database_service',
            'orchestrator_service', 'alerts_router', 'discord_bot',
            'email_notifier', 'slack_notifier', 'price_alert_service',
            'portfolio_risk_alert_service', 'rebalance_execution_service'
        ]
        
        # Add any services not in the predefined order
        remaining_services = set(service_configs.keys()) - set(initialization_order)
        initialization_order.extend(sorted(remaining_services))
        
        initialized_count = 0
        failed_count = 0
        
        for service_name in initialization_order:
            if service_name not in service_configs:
                continue
                
            config = service_configs[service_name]
            
            try:
                service = await self.initialize_service(
                    service_name=service_name,
                    service_class=config.service_class,
                    config=config.config,
                    required=config.required,
                    timeout=config.timeout,
                    retry_count=config.retry_count
                )
                
                if service:
                    initialized_count += 1
                else:
                    failed_count += 1
                    
            except ServiceInitializationError as e:
                logger.error(f"Critical service initialization failed: {e}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error initializing {service_name}: {e}")
                failed_count += 1
        
        logger.info(f"Service initialization complete: {initialized_count} successful, {failed_count} failed")
        
        if self.failed_services:
            logger.warning(f"Failed optional services: {', '.join(self.failed_services)}")
        
        return self.initialized_services
    
    async def stop_all_services(self) -> bool:
        """
        Gracefully stop all initialized services
        
        Returns:
            True if all services stopped successfully
        """
        logger.info(f"Stopping {len(self.initialized_services)} services")
        
        success_count = 0
        
        # Stop services in reverse order
        for service_name in reversed(list(self.initialized_services.keys())):
            service = self.initialized_services[service_name]
            try:
                await service.stop()
                success_count += 1
                logger.info(f"Stopped {service_name}")
            except Exception as e:
                logger.error(f"Failed to stop {service_name}: {e}")
        
        all_stopped = success_count == len(self.initialized_services)
        logger.info(f"Service shutdown complete: {success_count}/{len(self.initialized_services)} stopped")
        
        return all_stopped
    
    def get_service_health_summary(self) -> Dict[str, Any]:
        """
        Get health summary for all initialized services
        
        Returns:
            Dictionary with service health information
        """
        health_summary = {
            'total_services': len(self.initialized_services),
            'failed_services': len(self.failed_services),
            'services': {}
        }
        
        for service_name, service in self.initialized_services.items():
            try:
                health = service.health_check()
                health_summary['services'][service_name] = health
            except Exception as e:
                health_summary['services'][service_name] = {
                    'status': 'error',
                    'details': {'health_check_error': str(e)}
                }
        
        return health_summary
