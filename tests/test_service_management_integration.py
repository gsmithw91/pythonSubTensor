"""
Integration tests for service management system.
Tests the complete workflow from backend to frontend integration.
"""

import pytest
import json
import time
from unittest.mock import Mock, patch, MagicMock
from flask import Flask
from threading import Thread

from server.app_factory import create_app
from services.orchestrator_service import OrchestratorService


@pytest.fixture
def app():
    """Create test Flask app with full configuration."""
    app = create_app()
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def live_orchestrator():
    """Create a real orchestrator service for integration testing."""
    orchestrator = OrchestratorService()
    # Initialize with test services
    test_registry = {
        'test_core_service': {
            'name': 'test_core_service',
            'category': 'core',
            'description': 'Core test service',
            'dependencies': [],
            'supports': {'start': True, 'stop': True, 'restart': True, 'config_get': True, 'config_update': True},
            'config_keys': ['INTERVAL_SECONDS', 'MAX_RETRIES'],
            'api_endpoints': ['/api/test/health']
        },
        'test_data_service': {
            'name': 'test_data_service',
            'category': 'data',
            'description': 'Data processing test service',
            'dependencies': ['test_core_service'],
            'supports': {'start': True, 'stop': True, 'restart': True, 'config_get': True},
            'config_keys': ['BATCH_SIZE', 'TIMEOUT'],
            'api_endpoints': ['/api/data/process']
        },
        'test_alert_service': {
            'name': 'test_alert_service',
            'category': 'alerts',
            'description': 'Alert management test service',
            'dependencies': ['test_core_service', 'test_data_service'],
            'supports': {'start': True, 'stop': True, 'restart': True},
            'config_keys': ['ALERT_THRESHOLD'],
            'api_endpoints': ['/api/alerts/send']
        }
    }
    orchestrator._service_registry = test_registry
    return orchestrator


class TestServiceManagementWorkflow:
    """Test complete service management workflows."""

    def test_complete_service_lifecycle(self, client, live_orchestrator):
        """Test complete service lifecycle management."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Get service registry
            response = client.get('/api/services/registry')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'test_core_service' in data['registry']
            assert 'test_data_service' in data['registry']
            assert 'test_alert_service' in data['registry']
            
            # 2. Get health summary
            response = client.get('/api/services/health/summary')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'total_services' in data['summary']
            
            # 3. Get service categories
            response = client.get('/api/services/categories')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'core' in data['categories']
            assert 'data' in data['categories']
            assert 'alerts' in data['categories']
            
            # 4. Start a service
            response = client.post('/api/services/test_core_service/start')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 5. Check service status after start
            response = client.get('/api/services/test_core_service/diagnostics')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 6. Update service configuration
            config_payload = {
                'config': {
                    'interval_seconds': 45,
                    'max_retries': 5
                }
            }
            response = client.put('/api/services/test_core_service/config',
                                data=json.dumps(config_payload),
                                content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 7. Verify configuration was updated
            response = client.get('/api/services/test_core_service/config')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert data['config']['config']['interval_seconds'] == 45
            
            # 8. Stop the service
            response = client.post('/api/services/test_core_service/stop')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True

    def test_bulk_operations_workflow(self, client, live_orchestrator):
        """Test bulk operations on multiple services."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Bulk start multiple services
            bulk_payload = {
                'action': 'start',
                'services': ['test_core_service', 'test_data_service']
            }
            response = client.post('/api/services/bulk/action',
                                 data=json.dumps(bulk_payload),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert data['total'] == 2
            
            # 2. Check health summary after bulk start
            response = client.get('/api/services/health/summary')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 3. Auto-heal services
            response = client.post('/api/services/auto-heal')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 4. Initialize all services
            response = client.post('/api/services/initialize')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 5. Bulk stop all services
            bulk_payload = {
                'action': 'stop',
                'services': ['test_core_service', 'test_data_service', 'test_alert_service']
            }
            response = client.post('/api/services/bulk/action',
                                 data=json.dumps(bulk_payload),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True

    def test_template_management_workflow(self, client, live_orchestrator):
        """Test service template management workflow."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Get available templates
            response = client.get('/api/services/templates')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'templates' in data
            
            # 2. Create a custom preset
            preset_payload = {
                'name': 'test_preset',
                'description': 'Test preset for integration testing',
                'config': {
                    'interval_seconds': 120,
                    'max_retries': 3,
                    'debug': True
                }
            }
            response = client.post('/api/services/presets',
                                 data=json.dumps(preset_payload),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 3. Apply template to services
            apply_payload = {
                'template_name': 'development',
                'services': ['test_core_service', 'test_data_service']
            }
            response = client.post('/api/services/templates/apply',
                                 data=json.dumps(apply_payload),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 4. Verify template was applied
            response = client.get('/api/services/test_core_service/config')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 5. Delete the custom preset
            response = client.delete('/api/services/presets/test_preset')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True

    def test_dependency_analysis_workflow(self, client, live_orchestrator):
        """Test service dependency analysis workflow."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Get dependency graph
            response = client.get('/api/services/dependencies/graph')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'nodes' in data['graph']
            assert 'edges' in data['graph']
            assert 'stats' in data['graph']
            
            # Verify dependency relationships
            nodes = {node['id']: node for node in data['graph']['nodes']}
            assert 'test_core_service' in nodes
            assert 'test_data_service' in nodes
            assert 'test_alert_service' in nodes
            
            # Check edges represent dependencies correctly
            edges = data['graph']['edges']
            dependency_map = {edge['to']: edge['from'] for edge in edges}
            
            # test_data_service depends on test_core_service
            # test_alert_service depends on both test_core_service and test_data_service
            
            # 2. Analyze impact of stopping core service
            response = client.get('/api/services/test_core_service/dependencies/impact')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert 'affected_services' in data['impact']
            
            # Should show that stopping core service affects other services
            affected = data['impact']['affected_services']
            assert 'test_data_service' in affected
            assert 'test_alert_service' in affected

    def test_performance_monitoring_workflow(self, client, live_orchestrator):
        """Test performance monitoring workflow."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Get performance analytics
            response = client.get('/api/services/performance/analytics')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 2. Get service-specific performance data
            response = client.get('/api/services/test_core_service/performance')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 3. Get performance history
            response = client.get('/api/services/test_core_service/performance/history?hours=24')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True

    def test_configuration_validation_workflow(self, client, live_orchestrator):
        """Test configuration validation workflow."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # 1. Get current configuration
            response = client.get('/api/services/test_core_service/config')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            original_config = data['config']['config']
            
            # 2. Validate valid configuration
            valid_config = {
                'config': {
                    'interval_seconds': 60,
                    'max_retries': 3
                }
            }
            response = client.post('/api/services/test_core_service/config/validate',
                                 data=json.dumps(valid_config),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert data['valid'] is True
            
            # 3. Validate invalid configuration
            invalid_config = {
                'config': {
                    'interval_seconds': -1,  # Invalid: negative value
                    'max_retries': 'invalid'  # Invalid: string instead of integer
                }
            }
            response = client.post('/api/services/test_core_service/config/validate',
                                 data=json.dumps(invalid_config),
                                 content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            assert data['valid'] is False
            assert len(data['errors']) > 0
            
            # 4. Update with valid configuration
            response = client.put('/api/services/test_core_service/config',
                                data=json.dumps(valid_config),
                                content_type='application/json')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True
            
            # 5. Try to update with invalid configuration (should fail)
            response = client.put('/api/services/test_core_service/config',
                                data=json.dumps(invalid_config),
                                content_type='application/json')
            assert response.status_code == 400
            data = json.loads(response.data)
            assert data['success'] is False


class TestErrorHandlingAndRecovery:
    """Test error handling and recovery scenarios."""

    def test_service_not_found_handling(self, client, live_orchestrator):
        """Test handling of non-existent services."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # Try to access non-existent service
            response = client.get('/api/services/nonexistent_service/config')
            assert response.status_code == 404
            data = json.loads(response.data)
            assert data['success'] is False
            assert 'not found' in data['error'].lower()
            
            # Try to start non-existent service
            response = client.post('/api/services/nonexistent_service/start')
            assert response.status_code == 404
            data = json.loads(response.data)
            assert data['success'] is False

    def test_invalid_request_handling(self, client, live_orchestrator):
        """Test handling of invalid requests."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # Invalid bulk action
            invalid_payload = {
                'action': 'invalid_action',
                'services': ['test_core_service']
            }
            response = client.post('/api/services/bulk/action',
                                 data=json.dumps(invalid_payload),
                                 content_type='application/json')
            assert response.status_code == 400
            data = json.loads(response.data)
            assert data['success'] is False
            
            # Missing required fields
            incomplete_payload = {
                'services': ['test_core_service']
                # Missing 'action' field
            }
            response = client.post('/api/services/bulk/action',
                                 data=json.dumps(incomplete_payload),
                                 content_type='application/json')
            assert response.status_code == 400
            data = json.loads(response.data)
            assert data['success'] is False

    def test_service_failure_recovery(self, client, live_orchestrator):
        """Test recovery from service failures."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            # Simulate service failure during start
            with patch.object(live_orchestrator, 'start_service', side_effect=Exception("Service start failed")):
                response = client.post('/api/services/test_core_service/start')
                assert response.status_code == 500
                data = json.loads(response.data)
                assert data['success'] is False
            
            # Auto-heal should attempt to recover
            response = client.post('/api/services/auto-heal')
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['success'] is True


class TestConcurrentOperations:
    """Test concurrent service operations."""

    def test_concurrent_service_actions(self, client, live_orchestrator):
        """Test handling of concurrent service actions."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            def start_service():
                return client.post('/api/services/test_core_service/start')
            
            def stop_service():
                return client.post('/api/services/test_core_service/stop')
            
            # Start multiple threads performing actions
            threads = []
            results = []
            
            for i in range(5):
                if i % 2 == 0:
                    thread = Thread(target=lambda: results.append(start_service()))
                else:
                    thread = Thread(target=lambda: results.append(stop_service()))
                threads.append(thread)
                thread.start()
            
            # Wait for all threads to complete
            for thread in threads:
                thread.join()
            
            # All requests should complete (though some may fail due to state conflicts)
            assert len(results) == 5
            for result in results:
                assert result.status_code in [200, 409]  # 409 for conflict

    def test_concurrent_configuration_updates(self, client, live_orchestrator):
        """Test handling of concurrent configuration updates."""
        with patch('server.routes.services_advanced.orchestrator_service', return_value=live_orchestrator):
            
            def update_config(value):
                payload = {
                    'config': {
                        'interval_seconds': value,
                        'max_retries': 3
                    }
                }
                return client.put('/api/services/test_core_service/config',
                                data=json.dumps(payload),
                                content_type='application/json')
            
            # Start multiple threads updating configuration
            threads = []
            results = []
            
            for i in range(3):
                thread = Thread(target=lambda val=30+i*10: results.append(update_config(val)))
                threads.append(thread)
                thread.start()
            
            # Wait for all threads to complete
            for thread in threads:
                thread.join()
            
            # At least one update should succeed
            successful_updates = [r for r in results if r.status_code == 200]
            assert len(successful_updates) >= 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
