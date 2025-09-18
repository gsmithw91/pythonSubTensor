"""
Comprehensive tests for service management backend functionality.
Tests the new service management routes and advanced features.
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from flask import Flask

from server.app_factory import create_app
from services.orchestrator_service import OrchestratorService


@pytest.fixture
def app():
    """Create test Flask app."""
    app = create_app()
    app.config['TESTING'] = True
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def mock_orchestrator():
    """Mock orchestrator service."""
    with patch('server.routes.services_advanced.orchestrator_service') as mock:
        mock_instance = Mock(spec=OrchestratorService)
        mock.return_value = mock_instance
        yield mock_instance


class TestServiceRegistryRoutes:
    """Test service registry endpoints."""

    def test_get_service_registry(self, client, mock_orchestrator):
        """Test getting service registry."""
        mock_registry = {
            'test_service': {
                'name': 'test_service',
                'category': 'core',
                'description': 'Test service',
                'dependencies': [],
                'supports': {'start': True, 'stop': True}
            }
        }
        mock_orchestrator.get_service_registry.return_value = mock_registry

        response = client.get('/api/services/registry')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'test_service' in data['registry']

    def test_get_service_categories(self, client, mock_orchestrator):
        """Test getting service categories."""
        mock_categories = {
            'core': {'count': 3, 'services': ['service1', 'service2', 'service3']},
            'data': {'count': 2, 'services': ['data_service1', 'data_service2']}
        }
        mock_orchestrator.get_service_categories.return_value = mock_categories

        response = client.get('/api/services/categories')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'core' in data['categories']
        assert data['categories']['core']['count'] == 3


class TestServiceHealthRoutes:
    """Test service health endpoints."""

    def test_get_health_summary(self, client, mock_orchestrator):
        """Test getting health summary."""
        mock_summary = {
            'total_services': 5,
            'running_services': 3,
            'stopped_services': 2,
            'unhealthy_services': ['service1'],
            'by_category': {
                'core': {'total': 3, 'running': 2, 'healthy': 2},
                'data': {'total': 2, 'running': 1, 'healthy': 1}
            }
        }
        mock_orchestrator.get_health_summary.return_value = mock_summary

        response = client.get('/api/services/health/summary')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['summary']['total_services'] == 5
        assert data['summary']['running_services'] == 3

    def test_get_service_diagnostics(self, client, mock_orchestrator):
        """Test getting service diagnostics."""
        mock_diagnostics = {
            'service_name': 'test_service',
            'status': 'ok',
            'health_checks': [
                {'name': 'connectivity', 'status': 'pass', 'message': 'OK'},
                {'name': 'dependencies', 'status': 'pass', 'message': 'All dependencies available'}
            ],
            'recommendations': ['Consider increasing memory allocation'],
            'performance_metrics': {'cpu_usage': 45.2, 'memory_usage': 67.8}
        }
        mock_orchestrator.get_service_diagnostics.return_value = mock_diagnostics

        response = client.get('/api/services/test_service/diagnostics')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['diagnostics']['service_name'] == 'test_service'
        assert len(data['diagnostics']['health_checks']) == 2


class TestBulkOperationsRoutes:
    """Test bulk operations endpoints."""

    def test_bulk_service_action(self, client, mock_orchestrator):
        """Test bulk service actions."""
        mock_result = {
            'action': 'start',
            'services': ['service1', 'service2', 'service3'],
            'successful': 2,
            'failed': 1,
            'total': 3,
            'results': {
                'service1': {'success': True, 'message': 'Started successfully'},
                'service2': {'success': True, 'message': 'Started successfully'},
                'service3': {'success': False, 'error': 'Failed to start'}
            }
        }
        mock_orchestrator.bulk_service_action.return_value = mock_result

        payload = {
            'action': 'start',
            'services': ['service1', 'service2', 'service3']
        }

        response = client.post('/api/services/bulk/action', 
                             data=json.dumps(payload),
                             content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['successful'] == 2
        assert data['failed'] == 1

    def test_auto_heal_services(self, client, mock_orchestrator):
        """Test auto-heal functionality."""
        mock_result = {
            'actions_taken': 3,
            'successful_actions': 2,
            'failed_actions': 1,
            'services_healed': ['service1', 'service2'],
            'services_failed': ['service3'],
            'summary': {
                'unhealthy_services_found': 3,
                'healing_actions': [
                    {'service': 'service1', 'action': 'restart', 'success': True},
                    {'service': 'service2', 'action': 'start', 'success': True},
                    {'service': 'service3', 'action': 'restart', 'success': False}
                ]
            }
        }
        mock_orchestrator.auto_heal_services.return_value = mock_result

        response = client.post('/api/services/auto-heal')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['summary']['actions_taken'] == 3
        assert data['summary']['successful_actions'] == 2

    def test_initialize_services(self, client, mock_orchestrator):
        """Test service initialization."""
        mock_result = {
            'initialized': 4,
            'total': 5,
            'failed': 1,
            'results': {
                'service1': {'success': True, 'message': 'Initialized'},
                'service2': {'success': True, 'message': 'Initialized'},
                'service3': {'success': True, 'message': 'Initialized'},
                'service4': {'success': True, 'message': 'Initialized'},
                'service5': {'success': False, 'error': 'Initialization failed'}
            }
        }
        mock_orchestrator.initialize_services.return_value = mock_result

        response = client.post('/api/services/initialize')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['initialized'] == 4
        assert data['total'] == 5


class TestServiceConfigurationRoutes:
    """Test service configuration endpoints."""

    def test_get_service_config(self, client, mock_orchestrator):
        """Test getting service configuration."""
        mock_config = {
            'service_name': 'test_service',
            'config': {
                'interval_seconds': 30,
                'max_retries': 3,
                'timeout': 10
            },
            'schema': {
                'interval_seconds': {'type': 'integer', 'minimum': 1, 'maximum': 3600},
                'max_retries': {'type': 'integer', 'minimum': 0, 'maximum': 10},
                'timeout': {'type': 'integer', 'minimum': 1, 'maximum': 300}
            }
        }
        mock_orchestrator.get_service_config.return_value = mock_config

        response = client.get('/api/services/test_service/config')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['config']['service_name'] == 'test_service'
        assert 'schema' in data['config']

    def test_update_service_config(self, client, mock_orchestrator):
        """Test updating service configuration."""
        mock_result = {
            'service_name': 'test_service',
            'updated': True,
            'validation_errors': [],
            'config': {
                'interval_seconds': 60,
                'max_retries': 5,
                'timeout': 15
            }
        }
        mock_orchestrator.update_service_config.return_value = mock_result

        payload = {
            'config': {
                'interval_seconds': 60,
                'max_retries': 5,
                'timeout': 15
            }
        }

        response = client.put('/api/services/test_service/config',
                            data=json.dumps(payload),
                            content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['updated'] is True

    def test_validate_service_config(self, client, mock_orchestrator):
        """Test validating service configuration."""
        mock_result = {
            'valid': True,
            'errors': [],
            'warnings': ['Consider using a higher timeout value']
        }
        mock_orchestrator.validate_service_config.return_value = mock_result

        payload = {
            'config': {
                'interval_seconds': 30,
                'max_retries': 3,
                'timeout': 5
            }
        }

        response = client.post('/api/services/test_service/config/validate',
                             data=json.dumps(payload),
                             content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['valid'] is True
        assert len(data['warnings']) == 1


class TestAdvancedServiceRoutes:
    """Test advanced service management endpoints."""

    def test_get_service_templates(self, client, mock_orchestrator):
        """Test getting service templates."""
        mock_templates = {
            'development': {
                'name': 'development',
                'description': 'Development environment template',
                'config': {'interval_seconds': 60, 'debug': True}
            },
            'production': {
                'name': 'production',
                'description': 'Production environment template',
                'config': {'interval_seconds': 30, 'debug': False}
            }
        }
        mock_orchestrator.get_service_templates.return_value = mock_templates

        response = client.get('/api/services/templates')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'development' in data['templates']
        assert 'production' in data['templates']

    def test_apply_service_template(self, client, mock_orchestrator):
        """Test applying service template."""
        mock_result = {
            'template_name': 'development',
            'services_updated': ['service1', 'service2'],
            'services_failed': [],
            'total_services': 2,
            'successful_updates': 2
        }
        mock_orchestrator.apply_service_template.return_value = mock_result

        payload = {
            'template_name': 'development',
            'services': ['service1', 'service2']
        }

        response = client.post('/api/services/templates/apply',
                             data=json.dumps(payload),
                             content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['services_updated'] == ['service1', 'service2']

    def test_get_dependency_graph(self, client, mock_orchestrator):
        """Test getting dependency graph."""
        mock_graph = {
            'nodes': [
                {'id': 'service1', 'category': 'core'},
                {'id': 'service2', 'category': 'data'},
                {'id': 'service3', 'category': 'alerts'}
            ],
            'edges': [
                {'from': 'service2', 'to': 'service1'},
                {'from': 'service3', 'to': 'service1'}
            ],
            'stats': {
                'total_services': 3,
                'total_dependencies': 2,
                'isolated_services': 0
            },
            'categories': ['core', 'data', 'alerts']
        }
        mock_orchestrator.get_dependency_graph.return_value = mock_graph

        response = client.get('/api/services/dependencies/graph')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert len(data['graph']['nodes']) == 3
        assert len(data['graph']['edges']) == 2
        assert data['graph']['stats']['total_services'] == 3


class TestErrorHandling:
    """Test error handling in service management routes."""

    def test_service_not_found(self, client, mock_orchestrator):
        """Test handling of non-existent service."""
        mock_orchestrator.get_service_config.side_effect = ValueError("Service not found")

        response = client.get('/api/services/nonexistent_service/config')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['success'] is False
        assert 'not found' in data['error'].lower()

    def test_invalid_bulk_action(self, client, mock_orchestrator):
        """Test handling of invalid bulk action."""
        payload = {
            'action': 'invalid_action',
            'services': ['service1']
        }

        response = client.post('/api/services/bulk/action',
                             data=json.dumps(payload),
                             content_type='application/json')
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data['success'] is False
        assert 'invalid' in data['error'].lower()

    def test_orchestrator_service_error(self, client, mock_orchestrator):
        """Test handling of orchestrator service errors."""
        mock_orchestrator.get_health_summary.side_effect = Exception("Internal service error")

        response = client.get('/api/services/health/summary')
        
        assert response.status_code == 500
        data = json.loads(response.data)
        assert data['success'] is False
        assert 'error' in data


if __name__ == '__main__':
    pytest.main([__file__])
