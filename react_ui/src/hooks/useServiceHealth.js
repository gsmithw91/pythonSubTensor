/**
 * useServiceHealth Hook
 * Provides real-time service health monitoring and status updates
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import serviceManager from '../services/core/ServiceManager';
import { io } from 'socket.io-client';
import { getBackendBase } from '../utils/backendBase';

export const useServiceHealth = (options = {}) => {
  const {
    enableRealTime = true,
    healthCheckInterval = 30000,
    reconnectAttempts = 5,
    reconnectDelay = 1000
  } = options;

  // State
  const [serviceHealth, setServiceHealth] = useState({});
  const [systemMetrics, setSystemMetrics] = useState({});
  const [isConnected, setIsConnected] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdate, setLastUpdate] = useState(null);

  // Refs
  const socketRef = useRef(null);
  const healthIntervalRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);

  /**
   * Initialize service health monitoring
   */
  const initializeHealthMonitoring = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);

      // Initialize service manager if not already done
      if (!serviceManager.isInitialized) {
        await serviceManager.initialize();
      }

      // Get initial health status
      const initialHealth = serviceManager.getServiceHealth();
      const initialMetrics = serviceManager.getSystemMetrics();
      
      setServiceHealth(initialHealth);
      setSystemMetrics(initialMetrics);
      setLastUpdate(Date.now());

      // Setup real-time monitoring if enabled
      if (enableRealTime) {
        setupSocketConnection();
        setupServiceManagerListeners();
      }

      // Setup periodic health checks as fallback
      setupPeriodicHealthChecks();

      setIsLoading(false);
      console.log('Service health monitoring initialized');

    } catch (err) {
      console.error('Failed to initialize service health monitoring:', err);
      setError(err.message);
      setIsLoading(false);
    }
  }, [enableRealTime, healthCheckInterval]);

  /**
   * Setup Socket.IO connection for real-time updates
   */
  const setupSocketConnection = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.disconnect();
    }

    try {
      socketRef.current = io(`${getBackendBase()}/service-events`, {
        transports: ['polling', 'websocket'],
        reconnection: true,
        reconnectionAttempts: reconnectAttempts,
        reconnectionDelay: reconnectDelay,
        timeout: 10000
      });

      const socket = socketRef.current;

      socket.on('connect', () => {
        console.log('Connected to service health socket');
        setIsConnected(true);
        setError(null);
        reconnectAttemptsRef.current = 0;
      });

      socket.on('disconnect', (reason) => {
        console.log('Disconnected from service health socket:', reason);
        setIsConnected(false);
        
        if (reason === 'io server disconnect') {
          // Server initiated disconnect, try to reconnect
          socket.connect();
        }
      });

      socket.on('connect_error', (err) => {
        console.error('Service health socket connection error:', err);
        setIsConnected(false);
        reconnectAttemptsRef.current++;
        
        if (reconnectAttemptsRef.current >= reconnectAttempts) {
          setError('Failed to connect to real-time service monitoring');
        }
      });

      // Service health events
      socket.on('service_health_update', (data) => {
        console.log('Received service health update:', data);
        setServiceHealth(prev => ({
          ...prev,
          services: {
            ...prev.services,
            ...data.services
          }
        }));
        setLastUpdate(Date.now());
      });

      socket.on('service_status_change', (data) => {
        console.log('Service status changed:', data);
        setServiceHealth(prev => ({
          ...prev,
          services: {
            ...prev.services,
            [data.serviceName]: {
              ...prev.services[data.serviceName],
              status: data.status
            }
          }
        }));
        setLastUpdate(Date.now());
      });

      socket.on('service_metrics_update', (data) => {
        setSystemMetrics(prev => ({
          ...prev,
          ...data
        }));
      });

      socket.on('service_alert', (data) => {
        console.warn('Service alert received:', data);
        // You can emit this to a global alert system
        window.dispatchEvent(new CustomEvent('serviceAlert', { detail: data }));
      });

    } catch (err) {
      console.error('Failed to setup socket connection:', err);
      setError('Failed to setup real-time monitoring');
    }
  }, [reconnectAttempts, reconnectDelay]);

  /**
   * Setup service manager event listeners
   */
  const setupServiceManagerListeners = useCallback(() => {
    const handleHealthUpdate = (health) => {
      setServiceHealth(health);
      setLastUpdate(Date.now());
    };

    const handleStatusChange = (data) => {
      setServiceHealth(prev => ({
        ...prev,
        services: {
          ...prev.services,
          [data.serviceName]: {
            ...prev.services[data.serviceName],
            status: data.status
          }
        }
      }));
    };

    serviceManager.on('health_update', handleHealthUpdate);
    serviceManager.on('service_status_change', handleStatusChange);

    // Cleanup function
    return () => {
      serviceManager.off('health_update', handleHealthUpdate);
      serviceManager.off('service_status_change', handleStatusChange);
    };
  }, []);

  /**
   * Setup periodic health checks as fallback
   */
  const setupPeriodicHealthChecks = useCallback(() => {
    if (healthIntervalRef.current) {
      clearInterval(healthIntervalRef.current);
    }

    healthIntervalRef.current = setInterval(async () => {
      try {
        const health = serviceManager.getServiceHealth();
        const metrics = serviceManager.getSystemMetrics();
        
        setServiceHealth(health);
        setSystemMetrics(metrics);
        setLastUpdate(Date.now());
      } catch (err) {
        console.error('Periodic health check failed:', err);
      }
    }, healthCheckInterval);
  }, [healthCheckInterval]);

  /**
   * Manually refresh service health
   */
  const refreshHealth = useCallback(async () => {
    try {
      setIsLoading(true);
      
      const health = await serviceManager.checkAllServices();
      const metrics = serviceManager.getSystemMetrics();
      
      setServiceHealth(serviceManager.getServiceHealth());
      setSystemMetrics(metrics);
      setLastUpdate(Date.now());
      setError(null);
      
    } catch (err) {
      console.error('Failed to refresh service health:', err);
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }, []);

  /**
   * Get health status for specific service
   */
  const getServiceStatus = useCallback((serviceName) => {
    return serviceHealth.services?.[serviceName] || { status: 'unknown' };
  }, [serviceHealth]);

  /**
   * Check if service is healthy
   */
  const isServiceHealthy = useCallback((serviceName) => {
    const service = getServiceStatus(serviceName);
    return service.status === 'healthy';
  }, [getServiceStatus]);

  /**
   * Get unhealthy services
   */
  const getUnhealthyServices = useCallback(() => {
    if (!serviceHealth.services) return [];
    
    return Object.entries(serviceHealth.services)
      .filter(([_, service]) => service.status !== 'healthy')
      .map(([name, service]) => ({ name, ...service }));
  }, [serviceHealth]);

  // Console log attention summary whenever services change
  useEffect(() => {
    try {
      const entries = Object.entries(serviceHealth.services || {});
      if (!entries.length) return;
      const attention = entries
        .filter(([, s]) => s.status && s.status !== 'healthy')
        .map(([n, s]) => `${n}:${s.status}`);
      if (attention.length > 0) {
        console.log(`⚠️ Services Need Attention (${attention.length})`, attention.join(', '));
      }
    } catch (_) {}
  }, [serviceHealth.services]);

  /**
   * Get system health summary
   */
  const getSystemHealthSummary = useCallback(() => {
    const total = serviceHealth.totalServices || 0;
    const healthy = serviceHealth.healthyServices || 0;
    const degraded = serviceHealth.degradedServices || 0;
    const error = serviceHealth.errorServices || 0;

    return {
      total,
      healthy,
      degraded,
      error,
      healthPercentage: total > 0 ? Math.round((healthy / total) * 100) : 0,
      status: total === 0 ? 'unknown' : 
              healthy === total ? 'healthy' : 
              error > 0 ? 'critical' : 'degraded'
    };
  }, [serviceHealth]);

  // Initialize on mount
  useEffect(() => {
    initializeHealthMonitoring();

    // Cleanup on unmount
    return () => {
      if (socketRef.current) {
        socketRef.current.disconnect();
      }
      if (healthIntervalRef.current) {
        clearInterval(healthIntervalRef.current);
      }
    };
  }, [initializeHealthMonitoring]);

  return {
    // State
    serviceHealth,
    systemMetrics,
    isConnected,
    isLoading,
    error,
    lastUpdate,

    // Actions
    refreshHealth,
    
    // Computed values
    getServiceStatus,
    isServiceHealthy,
    getUnhealthyServices,
    getSystemHealthSummary,

    // Raw data access
    services: serviceHealth.services || {},
    healthySummary: getSystemHealthSummary()
  };
};

export default useServiceHealth;
