/**
 * Services Health and Monitoring API Service
 * 
 * Handles service health monitoring, metrics collection, and status tracking
 * for the 22+ backend services in the system
 */

import apiClient from './apiClient';

class ServicesApiService {
  constructor() {
    this.baseEndpoint = '/api';
  }

  // Overall System Health
  async getSystemHealth() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/health`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Comprehensive Health Checklist
  async getHealthChecklist() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/health/checklist`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // System Metrics
  async getSystemMetrics(options = {}) {
    const { timeRange = '1h', includeHistorical = false } = options;
    
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/metrics`, {
        time_range: timeRange,
        include_historical: includeHistorical,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Individual Service Health
  async getServiceHealth(serviceName) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/services/${serviceName}/health`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Service Metrics
  async getServiceMetrics(serviceName, options = {}) {
    const { timeRange = '1h', metricTypes } = options;
    
    try {
      const params = { time_range: timeRange };
      if (metricTypes) params.metric_types = metricTypes.join(',');
      
      const data = await apiClient.get(`${this.baseEndpoint}/services/${serviceName}/metrics`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Service Directory
  async getServiceDirectory() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/services/directory`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Service Control Operations
  async startService(serviceName) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/services/${serviceName}/start`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async stopService(serviceName) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/services/${serviceName}/stop`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async restartService(serviceName) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/services/${serviceName}/restart`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Alert Management
  async getAlerts(options = {}) {
    const { 
      severity, 
      status = 'active', 
      limit = 50, 
      offset = 0,
      timeRange = '24h' 
    } = options;
    
    try {
      const params = {
        status,
        limit,
        offset,
        time_range: timeRange,
      };
      
      if (severity) params.severity = severity;
      
      const data = await apiClient.get(`${this.baseEndpoint}/alerts`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async acknowledgeAlert(alertId) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/alerts/${alertId}/acknowledge`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async resolveAlert(alertId, resolution) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/alerts/${alertId}/resolve`, {
        resolution,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // OHLC Data Management
  async getOHLCData(options = {}) {
    const { 
      netuid, 
      timeframe = '1h', 
      limit = 100,
      startDate,
      endDate 
    } = options;
    
    try {
      const params = {
        timeframe,
        limit,
      };
      
      if (netuid) params.netuid = netuid;
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
      
      const data = await apiClient.get(`${this.baseEndpoint}/ohlc`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async triggerOHLCBackfill(options = {}) {
    const { 
      subnets, 
      startDate, 
      endDate,
      timeframe = '1h',
      createCsv = false 
    } = options;
    
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/ohlc/backfill`, {
        subnets,
        start_date: startDate,
        end_date: endDate,
        timeframe,
        create_csv: createCsv,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Data Management
  async getDataSummary() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/data/summary`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async getDataFiles(options = {}) {
    const { 
      fileType, 
      limit = 50, 
      offset = 0,
      sortBy = 'modified_date',
      sortOrder = 'desc' 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
        sort_by: sortBy,
        sort_order: sortOrder,
      };
      
      if (fileType) params.file_type = fileType;
      
      const data = await apiClient.get(`${this.baseEndpoint}/data/files`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Utility Methods
  formatHealthStatus(healthData) {
    if (!healthData) return { status: 'unknown', services: [] };
    
    const services = Object.entries(healthData.services || {}).map(([name, status]) => ({
      name,
      status: status.healthy ? 'healthy' : 'unhealthy',
      lastCheck: status.last_check,
      uptime: status.uptime,
      metrics: status.metrics || {},
    }));
    
    const healthyCount = services.filter(s => s.status === 'healthy').length;
    const totalCount = services.length;
    
    return {
      status: healthyCount === totalCount ? 'healthy' : 'degraded',
      healthyServices: healthyCount,
      totalServices: totalCount,
      services,
      lastUpdate: healthData.timestamp,
    };
  }

  formatMetricsData(metricsData) {
    if (!metricsData) return {};
    
    return {
      cpu: metricsData.cpu_percent || 0,
      memory: metricsData.memory_percent || 0,
      disk: metricsData.disk_percent || 0,
      network: metricsData.network_io || {},
      requests: metricsData.request_count || 0,
      errors: metricsData.error_count || 0,
      latency: metricsData.avg_latency_ms || 0,
      timestamp: metricsData.timestamp,
    };
  }

  calculateServiceScore(serviceMetrics) {
    if (!serviceMetrics) return 0;
    
    const { cpu = 0, memory = 0, errors = 0, latency = 0 } = serviceMetrics;
    
    // Simple scoring algorithm (0-100)
    let score = 100;
    
    // Penalize high resource usage
    if (cpu > 80) score -= 20;
    else if (cpu > 60) score -= 10;
    
    if (memory > 80) score -= 20;
    else if (memory > 60) score -= 10;
    
    // Penalize errors
    if (errors > 10) score -= 30;
    else if (errors > 5) score -= 15;
    
    // Penalize high latency
    if (latency > 5000) score -= 25;
    else if (latency > 2000) score -= 10;
    
    return Math.max(0, score);
  }
}

// Create singleton instance
const servicesApi = new ServicesApiService();

export default servicesApi;
