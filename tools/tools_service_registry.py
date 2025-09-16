#!/usr/bin/env python3
"""
Service Registry Tools for Orchestrator Agent

This module provides LangChain-compatible tools for accessing and managing
the service registry from within the orchestrator agent.
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import tool
from services.service_registry import get_service_registry, ServiceCategory

@tool
def get_service_registry_info() -> Dict[str, Any]:
    """
    Get complete service registry information including all services and their metadata.
    
    Returns:
        Dictionary containing all services with their details
    """
    try:
        registry = get_service_registry()
        services = registry.get_all_services()
        
        # Convert ServiceInfo objects to dictionaries for JSON serialization
        services_dict = {}
        for name, service_info in services.items():
            services_dict[name] = {
                'name': service_info.name,
                'category': service_info.category.value,
                'module_path': service_info.module_path,
                'class_name': service_info.class_name,
                'description': service_info.description,
                'dependencies': service_info.dependencies,
                'config_keys': service_info.config_keys,
                'api_endpoints': service_info.api_endpoints,
                'status': service_info.status.value,
                'error_message': service_info.error_message
            }
        
        return {
            'success': True,
            'services': services_dict,
            'total_services': len(services_dict)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_service_status_summary() -> Dict[str, Any]:
    """
    Get service status summary including counts by status and category.
    
    Returns:
        Dictionary containing service status summary
    """
    try:
        registry = get_service_registry()
        summary = registry.get_service_status_summary()
        return {'success': True, 'summary': summary}
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_services_by_category(category: str) -> Dict[str, Any]:
    """
    Get services filtered by category.
    
    Args:
        category: Service category (alerts, discord, notify, core, data, monitoring, execution, testing)
        
    Returns:
        Dictionary containing services in the specified category
    """
    try:
        # Convert category string to enum
        try:
            category_enum = ServiceCategory(category.lower())
        except ValueError:
            return {
                'success': False, 
                'error': f'Invalid category: {category}',
                'valid_categories': [c.value for c in ServiceCategory]
            }
        
        registry = get_service_registry()
        services = registry.get_services_by_category(category_enum)
        
        # Convert to dict format
        services_list = []
        for service_info in services:
            services_list.append({
                'name': service_info.name,
                'description': service_info.description,
                'status': service_info.status.value,
                'dependencies': service_info.dependencies,
                'api_endpoints': service_info.api_endpoints,
                'config_keys': service_info.config_keys
            })
        
        return {
            'success': True,
            'category': category,
            'services': services_list,
            'count': len(services_list)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_service_info(service_name: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific service.
    
    Args:
        service_name: Name of the service to get information about
        
    Returns:
        Dictionary containing detailed service information
    """
    try:
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            return {
                'success': False,
                'error': f'Service not found: {service_name}'
            }
        
        return {
            'success': True,
            'service': {
                'name': service_info.name,
                'category': service_info.category.value,
                'module_path': service_info.module_path,
                'class_name': service_info.class_name,
                'description': service_info.description,
                'dependencies': service_info.dependencies,
                'config_keys': service_info.config_keys,
                'api_endpoints': service_info.api_endpoints,
                'status': service_info.status.value,
                'error_message': service_info.error_message
            }
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_service_dependencies(service_name: str) -> Dict[str, Any]:
    """
    Get dependencies for a specific service.
    
    Args:
        service_name: Name of the service to get dependencies for
        
    Returns:
        Dictionary containing service dependencies
    """
    try:
        registry = get_service_registry()
        dependencies = registry.get_service_dependencies(service_name)
        
        if dependencies is None:
            return {
                'success': False,
                'error': f'Service not found: {service_name}'
            }
        
        return {
            'success': True,
            'service': service_name,
            'dependencies': dependencies
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_service_startup_order() -> Dict[str, Any]:
    """
    Get services in dependency-resolved startup order.
    
    Returns:
        Dictionary containing services in startup order
    """
    try:
        registry = get_service_registry()
        startup_order = registry.get_startup_order()
        return {
            'success': True,
            'startup_order': startup_order,
            'total_services': len(startup_order)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def list_all_services() -> Dict[str, Any]:
    """
    List all registered services with their details.
    
    Returns:
        Dictionary containing all services and their information
    """
    try:
        registry = ServiceRegistry()
        all_services = {}
        
        # Get services from all categories
        for category in ServiceCategory:
            services = registry.get_services_by_category(category)
            for service_name, service_info in services.items():
                all_services[service_name] = {
                    'category': category.value,
                    'class_name': service_info.get('class_name', ''),
                    'dependencies': service_info.get('dependencies', []),
                    'startup_order': service_info.get('startup_order', 0),
                    'config': service_info.get('config', {}),
                    'status': 'registered'
                }
        
        return {
            'success': True,
            'services': all_services,
            'total_count': len(all_services),
            'categories': list(set(service['category'] for service in all_services.values()))
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def list_service_categories() -> Dict[str, Any]:
    """
    List all available service categories.
    
    Returns:
        Dictionary containing all service categories
    """
    try:
        categories = [category.value for category in ServiceCategory]
        return {
            'success': True,
            'categories': categories,
            'total_categories': len(categories)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@tool
def get_service_api_endpoints() -> Dict[str, Any]:
    """
    Get all API endpoints provided by services.
    
    Returns:
        Dictionary containing all service API endpoints
    """
    try:
        registry = get_service_registry()
        services = registry.get_all_services()
        
        # Collect all API endpoints
        all_endpoints = {}
        for service_name, service_info in services.items():
            if service_info.api_endpoints:
                all_endpoints[service_name] = {
                    'category': service_info.category.value,
                    'endpoints': service_info.api_endpoints,
                    'description': service_info.description
                }
        
        return {
            'success': True,
            'service_endpoints': all_endpoints,
            'total_services_with_endpoints': len(all_endpoints)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

# Additional utility functions for orchestrator use

def get_service_registry_tools():
    """
    Get all service registry tools for binding to LLM.
    
    Returns:
        List of service registry tools
    """
    return [
        get_service_registry_info,
        get_service_status_summary,
        get_services_by_category,
        get_service_info,
        get_service_dependencies,
        get_service_startup_order,
        list_service_categories,
        get_service_api_endpoints
    ]
