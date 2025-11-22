/**
 * Service Manager - Frontend Service Architecture
 * Mirrors the backend BaseService interface for consistent service management
 */

import { EventEmitter } from 'events';
import { getBackendBase } from '../../utils/backendBase';
import BaseService from './BaseService';

class ServiceManager extends EventEmitter {
  constructor() {
    super();
    this.services = new Map();
    this.healthChecks = new Map();
    this.healthInterval = null;
    this.isInitialized = false;
    this.initPromise = null;
    this.initTime = null;
    this.healthCheckInterval = 30000; // 30 seconds
    this.retryAttempts = 3;
    this.retryDelay = 1000;
  }

  /**
   * Initialize the service manager and register all services
   */
  async initialize() {
    if (this.isInitialized) {
      console.warn('ServiceManager already initialized');
      return;
    }
    if (this.initPromise) {
      await this.initPromise;
      return;
    }

    this.initPromise = (async () => {
      try {
        console.log('Initializing ServiceManager...');
        // Register core services
        await this.registerCoreServices();
        // Start health monitoring (idempotent)
        this.startHealthMonitoring();
        this.isInitialized = true;
        this.initTime = Date.now();
        this.emit('initialized');
        console.log(`ServiceManager initialized with ${this.services.size} services`);
      } catch (error) {
        console.error('Failed to initialize ServiceManager:', error);
        throw error;
      } finally {
        this.initPromise = null;
      }
    })();
    await this.initPromise;
  }

  /**
   * Register all core services
   */
  async registerCoreServices() {
    const { default: orchestratorApi } = await import('../orchestratorApi');
    const { default: servicesApi } = await import('../servicesApi');
    // Optional: keep liquidity API if present for future commands
    let liquidityApi = null;
    try { ({ default: liquidityApi } = await import('../liquidityApi')); } catch (_) {}

    // Register services with reliable health endpoints
    this.registerService('orchestrator', {
      api: orchestratorApi,
      healthEndpoint: '/api/status',
      capabilities: ['multi_agent_coordination', 'workflow_management']
    });

    // Alerts router is our canonical alerts service
    this.registerService('alerts', {
      api: orchestratorApi,
      healthEndpoint: '/api/services/manage/health/alerts_router_service',
      capabilities: ['alert_management', 'notifications']
    });

    // Portfolio maps to rebalance execution service health
    this.registerService('portfolio', {
      api: servicesApi,
      healthEndpoint: '/api/services/manage/health/rebalance_execution_service',
      capabilities: ['portfolio_management', 'rebalancing']
    });

    // Staking-related health approximation via portfolio risk alerts
    this.registerService('staking', {
      api: servicesApi,
      healthEndpoint: '/api/services/manage/health/portfolio_risk_alert_service',
      capabilities: ['stake_operations', 'balance_management']
    });

    // Data collection/market monitoring via OHLC minute service
    this.registerService('liquidity', {
      api: liquidityApi || servicesApi,
      healthEndpoint: '/api/services/manage/health/ohlc_minute_service',
      capabilities: ['liquidity_analysis', 'market_data']
    });
  }

  /**
   * Register a service with the manager
   */
  registerService(name, serviceConfig) {
    if (this.services.has(name)) {
      console.warn(`Service ${name} already registered, updating...`);
    }

    // Support either plain config or an instance of BaseService
    let service;
    if (serviceConfig instanceof BaseService) {
      service = serviceConfig;
    } else {
      service = new BaseService({
        name,
        api: serviceConfig.api,
        healthEndpoint: serviceConfig.healthEndpoint,
        capabilities: serviceConfig.capabilities || []
      });
    }

    this.services.set(name, service);
    this.setupHealthCheck(name, service);
    
    console.log(`Registered service: ${name}`);
    this.emit('service_registered', { name, service });
  }

  /**
   * Setup health check for a service
   */
  setupHealthCheck(name, service) {
    const healthCheck = async () => {
      return await this.performHealthCheck(name, service);
    };

    this.healthChecks.set(name, healthCheck);
  }

  /**
   * Perform health check for a specific service
   */
  async performHealthCheck(name, service) {
    const startTime = Date.now();
    
    try {
      // Prefer service-level healthCheck when available
      let response;
      if (typeof service.healthCheck === 'function') {
        response = await service.healthCheck({ timeoutMs: 5000 });
        // Adapt to local shape
        if (response && response.success && !response.data) {
          response = { data: { health: { status: response.status } } };
        }
      } else {
        // Make health check request with timeout
        response = await this.makeRequest(service.healthEndpoint, {
          timeout: 5000,
          retries: 1
        });
      }

      const responseTime = Date.now() - startTime;
      
      // Update service status
      const previousStatus = service.status;
      let newStatus = 'degraded';
      try {
        const payload = response.data || {};
        const hs = (payload.health || {}).status;
        if (typeof hs === 'string') {
          const m = hs.toLowerCase();
          if (m === 'ok' || m === 'healthy') newStatus = 'healthy';
          else if (m === 'degraded') newStatus = 'degraded';
          else if (m === 'error' || m === 'critical') newStatus = 'error';
          else if (m === 'stopped' || m === 'starting') newStatus = m;
          else newStatus = 'unknown';
        } else if (payload.success === true) {
          newStatus = 'healthy';
        } else if (service.healthEndpoint === '/api/status' || name === 'orchestrator') {
          // Orchestrator system status endpoint uses 'active'/'inactive'
          const s = String(payload.status || payload.orchestrator_status || '').toLowerCase();
          if (s === 'active') newStatus = 'healthy';
          else if (s) newStatus = 'degraded';
        }
      } catch (_) {}
      service.status = newStatus;
      service.lastHealthCheck = Date.now();
      service.metrics.consecutiveFailures = (service.status === 'healthy') ? 0 : (service.metrics.consecutiveFailures || 0) + 1;

      // Update metrics
      service.metrics.totalRequests++;
      if (service.status === 'healthy') {
        service.metrics.successfulRequests++;
      } else {
        service.metrics.failedRequests++;
      }
      
      // Update average response time
      const totalSuccessful = service.metrics.successfulRequests;
      if (totalSuccessful === 1) {
        service.metrics.avgResponseTime = responseTime;
      } else if (totalSuccessful > 1) {
        service.metrics.avgResponseTime = (
          (service.metrics.avgResponseTime * (totalSuccessful - 1) + responseTime) / totalSuccessful
        );
      }

      // Emit status change event
      if (previousStatus !== service.status) {
        this.emit('service_status_change', { 
          serviceName: name, 
          status: service.status,
          previousStatus 
        });
      }

      return {
        success: true,
        status: service.status,
        responseTime,
        details: (response.data && response.data.health) ? response.data.health : (response.data || {})
      };

    } catch (error) {
      const responseTime = Date.now() - startTime;
      
      // Update service status on error
      const previousStatus = service.status;
      service.status = 'error';
      service.lastHealthCheck = Date.now();
      service.metrics.consecutiveFailures = (service.metrics.consecutiveFailures || 0) + 1;
      service.metrics.totalRequests++;
      service.metrics.failedRequests++;

      // Emit status change event
      if (previousStatus !== service.status) {
        this.emit('service_status_change', { 
          serviceName: name, 
          status: service.status,
          previousStatus,
          error: error.message 
        });
      }

      console.error(`Health check failed for ${name}:`, error);
      
      return {
        success: false,
        status: service.status,
        responseTime,
        error: error.message
      };
    }
  }

  /**
   * Start health monitoring for all services
   */
  startHealthMonitoring() {
    if (this.healthInterval) {
      return; // already started
    }

    this.healthInterval = setInterval(async () => {
      const healthResults = await this.checkAllServices();
      this.emit('health_update', healthResults);
    }, this.healthCheckInterval);

    console.log(`Started health monitoring (interval: ${this.healthCheckInterval}ms)`);
  }

  /**
   * Stop health monitoring
   */
  stopHealthMonitoring() {
    if (this.healthInterval) {
      clearInterval(this.healthInterval);
      this.healthInterval = null;
      console.log('Stopped health monitoring');
    }
  }

  /**
   * Check health of all registered services
   */
  async checkAllServices() {
    const results = {};
    const promises = [];

    for (const [name, service] of this.services) {
      const promise = this.performHealthCheck(name, service)
        .then(result => ({ name, result }))
        .catch(error => ({ name, result: { success: false, error: error.message } }));
      
      promises.push(promise);
    }

    const healthChecks = await Promise.allSettled(promises);
    
    healthChecks.forEach(({ status, value }) => {
      if (status === 'fulfilled' && value) {
        results[value.name] = value.result;
      }
    });

    return results;
  }

  /**
   * Get service health summary
   */
  getServiceHealth() {
    const summary = {
      totalServices: this.services.size,
      healthyServices: 0,
      degradedServices: 0,
      errorServices: 0,
      services: {}
    };

    for (const [name, service] of this.services) {
      summary.services[name] = {
        status: service.status,
        lastHealthCheck: service.lastHealthCheck,
        consecutiveFailures: service.consecutiveFailures,
        capabilities: service.capabilities,
        metrics: { ...service.metrics }
      };

      // Count by status
      switch (service.status) {
        case 'healthy':
          summary.healthyServices++;
          break;
        case 'degraded':
          summary.degradedServices++;
          break;
        case 'error':
          summary.errorServices++;
          break;
      }
    }

    return summary;
  }

  /**
   * Get specific service
   */
  getService(name) {
    return this.services.get(name);
  }

  /**
   * Make HTTP request with retry logic
   */
  async makeRequest(endpoint, options = {}) {
    const {
      method = 'GET',
      data = null,
      timeout = 10000,
      retries = this.retryAttempts
    } = options;

    const url = `${getBackendBase()}${endpoint}`;
    
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeout);

        const fetchOptions = {
          method,
          headers: {
            'Content-Type': 'application/json',
          },
          signal: controller.signal
        };

        if (data && method !== 'GET') {
          fetchOptions.body = JSON.stringify(data);
        }

        const response = await fetch(url, fetchOptions);
        clearTimeout(timeoutId);

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        const result = await response.json();
        return { success: true, data: result };

      } catch (error) {
        if (attempt === retries) {
          throw error;
        }
        
        // Wait before retry with exponential backoff
        await new Promise(resolve => 
          setTimeout(resolve, this.retryDelay * Math.pow(2, attempt))
        );
      }
    }
  }

  /**
   * Execute service command with error handling
   */
  async executeServiceCommand(serviceName, command, params = {}) {
    const service = this.services.get(serviceName);
    if (!service) {
      throw new Error(`Service ${serviceName} not found`);
    }

    try {
      // Use the service's API to execute the command
      if (service.api && typeof service.api[command] === 'function') {
        return await service.api[command](params);
      } else {
        throw new Error(`Command ${command} not available on service ${serviceName}`);
      }
    } catch (error) {
      console.error(`Failed to execute ${command} on ${serviceName}:`, error);
      throw error;
    }
  }

  /**
   * Get system-wide metrics
   */
  getSystemMetrics() {
    const services = Array.from(this.services.values());
    
    const totalRequests = services.reduce((sum, s) => sum + s.metrics.totalRequests, 0);
    const totalSuccessful = services.reduce((sum, s) => sum + s.metrics.successfulRequests, 0);
    const totalFailed = services.reduce((sum, s) => sum + s.metrics.failedRequests, 0);
    
    const avgResponseTime = services.length > 0 
      ? services.reduce((sum, s) => sum + s.metrics.avgResponseTime, 0) / services.length
      : 0;

    return {
      totalServices: this.services.size,
      totalRequests,
      successRate: totalRequests > 0 ? (totalSuccessful / totalRequests) * 100 : 0,
      failureRate: totalRequests > 0 ? (totalFailed / totalRequests) * 100 : 0,
      avgResponseTime: Math.round(avgResponseTime),
      uptime: Date.now() - (this.initTime || Date.now())
    };
  }

  /**
   * Cleanup resources
   */
  destroy() {
    this.stopHealthMonitoring();
    this.services.clear();
    this.healthChecks.clear();
    this.removeAllListeners();
    this.isInitialized = false;
    console.log('ServiceManager destroyed');
  }
}

// Create singleton instance
const serviceManager = new ServiceManager();

export default serviceManager;
export { ServiceManager };
