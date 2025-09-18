/**
 * Services Index - Centralized API Service Exports
 * 
 * Provides unified access to all API services for the enhanced frontend
 */

// Core API client
export { default as apiClient, ApiClient } from './apiClient';

// Export all API services
export { default as liquidityApi } from './liquidityApi';
export { default as agentApi } from './agentApi';
export { default as servicesApi } from './servicesApi';
export { default as realTimeApi } from './realTimeApi';
export { default as backendRoutesApi } from './backendRoutesApi';

// Legacy service (keep for backward compatibility)
export { default as orchestratorApi } from './orchestratorApi';

// Service status constants
export const SERVICE_STATUS = {
  HEALTHY: 'healthy',
  UNHEALTHY: 'unhealthy',
  DEGRADED: 'degraded',
  UNKNOWN: 'unknown',
};

export const AGENT_STATUS = {
  OK: 'ok',
  ERROR: 'error',
  PARTIAL: 'partial',
  TIMEOUT: 'timeout',
  RETRY: 'retry',
};

export const WORKFLOW_STATUS = {
  PENDING: 'pending',
  RUNNING: 'running',
  COMPLETED: 'completed',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
};

// Utility functions
export const createApiError = (message, code, status) => ({
  message,
  code,
  status,
  timestamp: new Date().toISOString(),
});

export const isApiError = (obj) => {
  return obj && typeof obj === 'object' && 'message' in obj && 'code' in obj;
};

// Service health checker
export const checkAllServices = async () => {
  // Import services locally to avoid circular dependency issues
  const { apiClient } = await import('./apiClient');
  const { default: realTimeApi } = await import('./realTimeApi');
  
  const results = {
    apiClient: false,
    backend: false,
    websocket: false,
  };

  try {
    // Check main API client
    const healthCheck = await apiClient.healthCheck();
    results.apiClient = healthCheck.healthy;
    results.backend = healthCheck.healthy;
  } catch (error) {
    console.error('API health check failed:', error);
  }

  try {
    // Check WebSocket connection
    const wsStatus = realTimeApi.getConnectionStatus();
    results.websocket = wsStatus.connected;
  } catch (error) {
    console.error('WebSocket status check failed:', error);
  }

  return results;
};
