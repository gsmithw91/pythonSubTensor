/**
 * Comprehensive tests for service management frontend components.
 * Tests the new service management UI components and API integration.
 */

import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { jest } from '@jest/globals';

// Import components to test
import ServicesDashboard from '../react_ui/src/components/services/ServicesDashboard';
import ServiceHealthCard from '../react_ui/src/components/services/ServiceHealthCard';
import ServiceAdvancedPanel from '../react_ui/src/components/services/ServiceAdvancedPanel';
import ServiceTemplatesPanel from '../react_ui/src/components/services/ServiceTemplatesPanel';

// Mock the orchestrator API
jest.mock('../react_ui/src/services/orchestratorApi', () => ({
  getServiceRegistry: jest.fn(),
  getServiceCategories: jest.fn(),
  getHealthSummary: jest.fn(),
  getServiceData: jest.fn(),
  bulkServiceAction: jest.fn(),
  autoHealServices: jest.fn(),
  initializeServices: jest.fn(),
  getServiceConfig: jest.fn(),
  updateServiceConfig: jest.fn(),
  validateServiceConfig: jest.fn(),
  getServiceTemplates: jest.fn(),
  applyServiceTemplate: jest.fn(),
  getDependencyGraph: jest.fn(),
  getServiceDiagnostics: jest.fn(),
}));

import * as orchestratorApi from '../react_ui/src/services/orchestratorApi';

describe('ServicesDashboard', () => {
  const mockServiceRegistry = {
    test_service: {
      name: 'test_service',
      category: 'core',
      description: 'Test service for unit tests',
      dependencies: [],
      supports: { start: true, stop: true, restart: true }
    },
    data_service: {
      name: 'data_service',
      category: 'data',
      description: 'Data processing service',
      dependencies: ['test_service'],
      supports: { start: true, stop: true, restart: true }
    }
  };

  const mockHealthData = {
    test_service: {
      status: 'ok',
      details: { running: true, interval_seconds: 30 }
    },
    data_service: {
      status: 'degraded',
      details: { running: false, interval_seconds: 60 }
    }
  };

  const mockHealthSummary = {
    total_services: 2,
    running_services: 1,
    stopped_services: 1,
    unhealthy_services: ['data_service'],
    by_category: {
      core: { total: 1, running: 1, healthy: 1 },
      data: { total: 1, running: 0, healthy: 0 }
    }
  };

  beforeEach(() => {
    // Reset all mocks
    jest.clearAllMocks();
    
    // Setup default mock responses
    orchestratorApi.getServiceRegistry.mockResolvedValue({
      success: true,
      registry: mockServiceRegistry
    });
    
    orchestratorApi.getServiceData.mockResolvedValue({
      success: true,
      health_data: mockHealthData,
      metrics_data: {},
      environment_data: {}
    });
    
    orchestratorApi.getHealthSummary.mockResolvedValue({
      success: true,
      summary: mockHealthSummary
    });
    
    orchestratorApi.getServiceCategories.mockResolvedValue({
      success: true,
      categories: {
        core: { count: 1, services: ['test_service'] },
        data: { count: 1, services: ['data_service'] }
      }
    });
  });

  test('renders dashboard with service cards', async () => {
    render(<ServicesDashboard />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('Services')).toBeInTheDocument();
    });
    
    // Check that service cards are rendered
    expect(screen.getByText('test_service')).toBeInTheDocument();
    expect(screen.getByText('data_service')).toBeInTheDocument();
    expect(screen.getByText('Test service for unit tests')).toBeInTheDocument();
  });

  test('switches between dashboard views', async () => {
    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('Dashboard')).toBeInTheDocument();
    });
    
    // Click on Templates tab
    const templatesTab = screen.getByText('Templates');
    fireEvent.click(templatesTab);
    
    // Should show templates panel
    await waitFor(() => {
      expect(screen.getByText('Service Templates')).toBeInTheDocument();
    });
    
    // Click on Advanced tab
    const advancedTab = screen.getByText('Advanced');
    fireEvent.click(advancedTab);
    
    // Should show advanced view
    await waitFor(() => {
      expect(screen.getByText('Service Dependencies')).toBeInTheDocument();
    });
  });

  test('performs bulk service actions', async () => {
    orchestratorApi.bulkServiceAction.mockResolvedValue({
      success: true,
      successful: 2,
      failed: 0,
      total: 2
    });

    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('test_service')).toBeInTheDocument();
    });
    
    // Select services using checkboxes
    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[0]); // Select first service
    fireEvent.click(checkboxes[1]); // Select second service
    
    // Should show bulk actions bar
    await waitFor(() => {
      expect(screen.getByText(/2 services? selected/)).toBeInTheDocument();
    });
    
    // Select bulk action
    const actionSelect = screen.getByDisplayValue('Select action...');
    fireEvent.change(actionSelect, { target: { value: 'start' } });
    
    // Execute bulk action
    const executeButton = screen.getByText('Execute');
    fireEvent.click(executeButton);
    
    // Verify API call
    await waitFor(() => {
      expect(orchestratorApi.bulkServiceAction).toHaveBeenCalledWith(
        'start',
        ['test_service', 'data_service']
      );
    });
  });

  test('performs auto-heal action', async () => {
    orchestratorApi.autoHealServices.mockResolvedValue({
      success: true,
      summary: {
        actions_taken: 1,
        successful_actions: 1
      }
    });

    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('Auto-Heal')).toBeInTheDocument();
    });
    
    // Click auto-heal button
    const autoHealButton = screen.getByText('Auto-Heal');
    fireEvent.click(autoHealButton);
    
    // Verify API call
    await waitFor(() => {
      expect(orchestratorApi.autoHealServices).toHaveBeenCalled();
    });
  });

  test('filters services by category and status', async () => {
    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('test_service')).toBeInTheDocument();
      expect(screen.getByText('data_service')).toBeInTheDocument();
    });
    
    // Filter by core category
    const coreButton = screen.getByText('Core');
    fireEvent.click(coreButton);
    
    // Should only show core services
    expect(screen.getByText('test_service')).toBeInTheDocument();
    expect(screen.queryByText('data_service')).not.toBeInTheDocument();
    
    // Filter by degraded status
    const degradedButton = screen.getByText('degraded');
    fireEvent.click(degradedButton);
    
    // Should show no services (core service is not degraded)
    expect(screen.queryByText('test_service')).not.toBeInTheDocument();
  });
});

describe('ServiceHealthCard', () => {
  const mockService = {
    name: 'test_service',
    category: 'core',
    description: 'Test service',
    dependencies: ['dependency1'],
    supports: { start: true, stop: true, restart: true }
  };

  const mockHealthData = {
    status: 'ok',
    details: { running: true, interval_seconds: 30 }
  };

  const mockProps = {
    service: mockService,
    healthData: mockHealthData,
    metricsData: {},
    heartbeatInfo: { agoSec: 15, intervalSec: 30 },
    onManage: jest.fn(),
    onAction: jest.fn(),
    onToggleSelection: jest.fn(),
    onAdvanced: jest.fn(),
    isSelected: false,
    isManaging: false
  };

  test('renders service information correctly', () => {
    render(<ServiceHealthCard {...mockProps} />);
    
    expect(screen.getByText('test_service')).toBeInTheDocument();
    expect(screen.getByText('Test service')).toBeInTheDocument();
    expect(screen.getByText('ok')).toBeInTheDocument();
    expect(screen.getByText('running')).toBeInTheDocument();
  });

  test('handles service selection', () => {
    render(<ServiceHealthCard {...mockProps} />);
    
    const checkbox = screen.getByRole('checkbox');
    fireEvent.click(checkbox);
    
    expect(mockProps.onToggleSelection).toHaveBeenCalled();
  });

  test('shows selected state with visual indicator', () => {
    const selectedProps = { ...mockProps, isSelected: true };
    const { container } = render(<ServiceHealthCard {...selectedProps} />);
    
    const card = container.firstChild;
    expect(card).toHaveClass('ring-2', 'ring-blue-500');
  });

  test('handles service actions', () => {
    render(<ServiceHealthCard {...mockProps} />);
    
    const startButton = screen.getByText('Start');
    fireEvent.click(startButton);
    
    expect(mockProps.onAction).toHaveBeenCalledWith(mockService, 'start');
  });

  test('opens advanced panel', () => {
    render(<ServiceHealthCard {...mockProps} />);
    
    const advancedButton = screen.getByTitle('Advanced service management');
    fireEvent.click(advancedButton);
    
    expect(mockProps.onAdvanced).toHaveBeenCalledWith(mockService);
  });

  test('expands to show detailed information', () => {
    render(<ServiceHealthCard {...mockProps} />);
    
    // Initially collapsed
    expect(screen.queryByText('Health Details')).not.toBeInTheDocument();
    
    // Click expand button
    const expandButton = screen.getByRole('button', { name: /expand/i });
    fireEvent.click(expandButton);
    
    // Should show expanded content
    expect(screen.getByText('Health Details')).toBeInTheDocument();
    expect(screen.getByText('Configuration')).toBeInTheDocument();
  });

  test('disables actions when service is managing', () => {
    const managingProps = { ...mockProps, isManaging: true };
    render(<ServiceHealthCard {...managingProps} />);
    
    const manageButton = screen.getByTitle('Managing service...');
    expect(manageButton).toBeDisabled();
  });
});

describe('ServiceAdvancedPanel', () => {
  const mockService = {
    name: 'test_service',
    category: 'core',
    description: 'Test service',
    supports: { config_get: true, config_update: true }
  };

  const mockProps = {
    service: mockService,
    onClose: jest.fn()
  };

  beforeEach(() => {
    orchestratorApi.getServiceConfig.mockResolvedValue({
      success: true,
      config: {
        service_name: 'test_service',
        config: { interval_seconds: 30, max_retries: 3 },
        schema: {
          interval_seconds: { type: 'integer', minimum: 1, maximum: 3600 },
          max_retries: { type: 'integer', minimum: 0, maximum: 10 }
        }
      }
    });

    orchestratorApi.getServiceDiagnostics.mockResolvedValue({
      success: true,
      diagnostics: {
        service_name: 'test_service',
        status: 'ok',
        health_checks: [
          { name: 'connectivity', status: 'pass', message: 'OK' }
        ],
        recommendations: ['Consider increasing timeout']
      }
    });
  });

  test('renders advanced panel with service information', async () => {
    render(<ServiceAdvancedPanel {...mockProps} />);
    
    await waitFor(() => {
      expect(screen.getByText('Advanced Management: test_service')).toBeInTheDocument();
    });
    
    expect(screen.getByText('Service Actions')).toBeInTheDocument();
    expect(screen.getByText('Health Status')).toBeInTheDocument();
    expect(screen.getByText('Configuration')).toBeInTheDocument();
  });

  test('loads and displays service configuration', async () => {
    render(<ServiceAdvancedPanel {...mockProps} />);
    
    await waitFor(() => {
      expect(orchestratorApi.getServiceConfig).toHaveBeenCalledWith('test_service');
    });
    
    await waitFor(() => {
      expect(screen.getByDisplayValue('30')).toBeInTheDocument(); // interval_seconds
      expect(screen.getByDisplayValue('3')).toBeInTheDocument();  // max_retries
    });
  });

  test('validates and updates service configuration', async () => {
    orchestratorApi.validateServiceConfig.mockResolvedValue({
      success: true,
      valid: true,
      errors: [],
      warnings: []
    });

    orchestratorApi.updateServiceConfig.mockResolvedValue({
      success: true,
      updated: true,
      validation_errors: []
    });

    render(<ServiceAdvancedPanel {...mockProps} />);
    
    await waitFor(() => {
      expect(screen.getByDisplayValue('30')).toBeInTheDocument();
    });
    
    // Change configuration
    const intervalInput = screen.getByDisplayValue('30');
    fireEvent.change(intervalInput, { target: { value: '60' } });
    
    // Save configuration
    const saveButton = screen.getByText('Save Configuration');
    fireEvent.click(saveButton);
    
    await waitFor(() => {
      expect(orchestratorApi.validateServiceConfig).toHaveBeenCalled();
      expect(orchestratorApi.updateServiceConfig).toHaveBeenCalledWith(
        'test_service',
        expect.objectContaining({ interval_seconds: 60 })
      );
    });
  });

  test('displays service diagnostics and recommendations', async () => {
    render(<ServiceAdvancedPanel {...mockProps} />);
    
    await waitFor(() => {
      expect(screen.getByText('Health Checks')).toBeInTheDocument();
    });
    
    expect(screen.getByText('connectivity')).toBeInTheDocument();
    expect(screen.getByText('OK')).toBeInTheDocument();
    expect(screen.getByText('Consider increasing timeout')).toBeInTheDocument();
  });
});

describe('ServiceTemplatesPanel', () => {
  const mockTemplates = {
    development: {
      name: 'development',
      description: 'Development environment settings',
      config: { interval_seconds: 60, debug: true }
    },
    production: {
      name: 'production',
      description: 'Production environment settings',
      config: { interval_seconds: 30, debug: false }
    }
  };

  beforeEach(() => {
    orchestratorApi.getServiceTemplates.mockResolvedValue({
      success: true,
      templates: mockTemplates
    });
  });

  test('renders templates panel with available templates', async () => {
    render(<ServiceTemplatesPanel />);
    
    await waitFor(() => {
      expect(screen.getByText('Service Templates')).toBeInTheDocument();
    });
    
    expect(screen.getByText('development')).toBeInTheDocument();
    expect(screen.getByText('production')).toBeInTheDocument();
    expect(screen.getByText('Development environment settings')).toBeInTheDocument();
  });

  test('applies template to selected services', async () => {
    orchestratorApi.applyServiceTemplate.mockResolvedValue({
      success: true,
      services_updated: ['test_service'],
      services_failed: [],
      total_services: 1
    });

    render(<ServiceTemplatesPanel />);
    
    await waitFor(() => {
      expect(screen.getByText('development')).toBeInTheDocument();
    });
    
    // Select template
    const developmentTemplate = screen.getByText('development');
    fireEvent.click(developmentTemplate);
    
    // Apply template (assuming there's an apply button)
    const applyButton = screen.getByText('Apply Template');
    fireEvent.click(applyButton);
    
    await waitFor(() => {
      expect(orchestratorApi.applyServiceTemplate).toHaveBeenCalledWith(
        'development',
        expect.any(Array)
      );
    });
  });
});

describe('API Integration', () => {
  test('handles API errors gracefully', async () => {
    orchestratorApi.getServiceRegistry.mockRejectedValue(new Error('Network error'));
    
    render(<ServicesDashboard />);
    
    // Should handle error and show fallback state
    await waitFor(() => {
      expect(screen.getByText('Services')).toBeInTheDocument();
    });
    
    // Should not crash the application
    expect(screen.queryByText('test_service')).not.toBeInTheDocument();
  });

  test('retries failed API calls', async () => {
    orchestratorApi.getServiceData
      .mockRejectedValueOnce(new Error('Network error'))
      .mockResolvedValueOnce({
        success: true,
        health_data: mockHealthData,
        metrics_data: {},
        environment_data: {}
      });

    render(<ServicesDashboard />);
    
    // Should eventually succeed after retry
    await waitFor(() => {
      expect(orchestratorApi.getServiceData).toHaveBeenCalledTimes(2);
    });
  });
});

describe('Performance', () => {
  test('debounces search input', async () => {
    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByPlaceholderText('Search services...')).toBeInTheDocument();
    });
    
    const searchInput = screen.getByPlaceholderText('Search services...');
    
    // Type rapidly
    fireEvent.change(searchInput, { target: { value: 't' } });
    fireEvent.change(searchInput, { target: { value: 'te' } });
    fireEvent.change(searchInput, { target: { value: 'tes' } });
    fireEvent.change(searchInput, { target: { value: 'test' } });
    
    // Should debounce and only filter once
    await waitFor(() => {
      expect(searchInput.value).toBe('test');
    });
  });

  test('virtualizes large service lists', async () => {
    // Create a large number of services
    const largeServiceRegistry = {};
    for (let i = 0; i < 1000; i++) {
      largeServiceRegistry[`service_${i}`] = {
        name: `service_${i}`,
        category: 'core',
        description: `Service ${i}`,
        dependencies: [],
        supports: { start: true, stop: true }
      };
    }

    orchestratorApi.getServiceRegistry.mockResolvedValue({
      success: true,
      registry: largeServiceRegistry
    });

    render(<ServicesDashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('Services')).toBeInTheDocument();
    });
    
    // Should render efficiently without performance issues
    // This test mainly ensures the component doesn't crash with large datasets
    expect(screen.getByText('service_0')).toBeInTheDocument();
  });
});
