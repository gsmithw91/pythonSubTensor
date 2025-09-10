import React, { useState, useEffect, useMemo } from 'react';
import { RefreshCw, Search, Filter, Play, Square, RotateCcw, Settings } from 'lucide-react';
import ServiceCategoryNav, { CATEGORY_CONFIG } from './ServiceCategoryNav';
import ServiceHealthCard from './ServiceHealthCard';
import orchestratorApi from '../services/orchestratorApi';
import ServicesStatusCard from './ServicesStatusCard';
import useComponentLogger from '../hooks/useComponentLogger';

// Fallback service registry - will be replaced by backend data
const FALLBACK_SERVICE_REGISTRY = {
  // Alerts Category
  price_alert_service: {
    name: 'price_alert_service',
    category: 'alerts',
    description: 'Price-based alert monitoring and notifications',
    dependencies: ['generic_db_service'],
    config_keys: ['PRICE_ALERT_INTERVAL_SECONDS', 'DISCORD_ALERT_CHANNEL_ID'],
    api_endpoints: ['/api/alerts/price/*']
  },
  all_subnets_alert_service: {
    name: 'all_subnets_alert_service',
    category: 'alerts',
    description: 'Comprehensive subnet monitoring and alerting',
    dependencies: ['generic_db_service'],
    config_keys: ['ALL_SUBNETS_ALERT_INTERVAL_SECONDS'],
    api_endpoints: ['/api/alerts/subnets/*']
  },
  alerts_router_service: {
    name: 'alerts_router_service',
    category: 'alerts',
    description: 'Routes alerts to different notification channels',
    dependencies: ['discord_bot_service', 'email_notifier'],
    config_keys: ['ALERTS_ROUTER_COOLDOWN'],
    api_endpoints: ['/api/alerts/router/*']
  },
  
  // Discord Category
  discord_bot_service: {
    name: 'discord_bot_service',
    category: 'discord',
    description: 'Enhanced modular Discord bot with orchestrator integration',
    dependencies: [],
    config_keys: ['DISCORD_TOKEN', 'DISCORD_CHANNEL_ID'],
    api_endpoints: ['/api/discord/*']
  },
  
  // Core Category
  generic_db_service: {
    name: 'generic_db_service',
    category: 'core',
    description: 'Generic database service for SQLite operations',
    dependencies: [],
    config_keys: ['GENERIC_DB_PATH'],
    api_endpoints: ['/api/db/*']
  },
  
  // Data Category
  ohlc_db_service: {
    name: 'ohlc_db_service',
    category: 'data',
    description: 'OHLC data database operations and management',
    dependencies: ['generic_db_service'],
    config_keys: ['OHLC_DB_PATH'],
    api_endpoints: ['/api/data/ohlc/*']
  },
  price_snapshot_service: {
    name: 'price_snapshot_service',
    category: 'data',
    description: 'Price snapshot collection and storage',
    dependencies: ['generic_db_service'],
    config_keys: ['ENABLE_PRICE_SNAPSHOT_SERVICE', 'PRICE_SNAPSHOT_INTERVAL_SECONDS'],
    api_endpoints: ['/api/metrics/price-snapshot']
  },
  
  // Monitoring Category
  anomaly_detector_service: {
    name: 'anomaly_detector_service',
    category: 'monitoring',
    description: 'Statistical anomaly detection for market data',
    dependencies: ['generic_db_service'],
    config_keys: ['ANOMALY_INTERVAL_SECONDS'],
    api_endpoints: ['/api/monitoring/anomalies/*']
  },
  minute_spike_service: {
    name: 'minute_spike_service',
    category: 'monitoring',
    description: 'Minute-level price spike detection and collection',
    dependencies: ['generic_db_service'],
    config_keys: ['MINUTE_SPIKE_INTERVAL_SECONDS'],
    api_endpoints: ['/api/monitoring/spikes/*']
  },
  ohlc_minute_service: {
    name: 'ohlc_minute_service',
    category: 'monitoring',
    description: 'Real-time OHLC data collection and monitoring',
    dependencies: ['ohlc_db_service'],
    config_keys: ['OHLC_MINUTE_INTERVAL_SECONDS'],
    api_endpoints: ['/api/monitoring/ohlc/*']
  },
  
  // Execution Category
  rebalance_execution_service: {
    name: 'rebalance_execution_service',
    category: 'execution',
    description: 'Portfolio rebalancing execution and management',
    dependencies: ['generic_db_service'],
    config_keys: ['REBALANCE_EXECUTION_CONFIG'],
    api_endpoints: ['/api/execution/rebalance/*']
  }
};

export default function ServicesDashboard() {
  const logger = useComponentLogger('ServicesDashboard');
  const [activeCategory, setActiveCategory] = useState('alerts');
  const [searchTerm, setSearchTerm] = useState('');
  const [serviceRegistry, setServiceRegistry] = useState({});
  const [healthData, setHealthData] = useState({});
  const [metricsData, setMetricsData] = useState({});
  const [environmentData, setEnvironmentData] = useState({});
  const [servicesStatus, setServicesStatus] = useState({});
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [managingService, setManagingService] = useState(null);

  // Get current service registry (from backend or fallback)
  const currentRegistry = useMemo(() => {
    return Object.keys(serviceRegistry).length > 0 ? serviceRegistry : FALLBACK_SERVICE_REGISTRY;
  }, [serviceRegistry]);

  // Filter services by category and search term
  const filteredServices = useMemo(() => {
    let services = Object.values(currentRegistry);
    
    if (activeCategory !== 'all') {
      services = services.filter(service => service.category === activeCategory);
    }
    
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      services = services.filter(service => 
        service.name.toLowerCase().includes(term) ||
        service.description.toLowerCase().includes(term)
      );
    }
    
    return services;
  }, [currentRegistry, activeCategory, searchTerm]);

  // Count services by category
  const serviceCounts = useMemo(() => {
    const counts = {};
    Object.values(currentRegistry).forEach(service => {
      counts[service.category] = (counts[service.category] || 0) + 1;
    });
    return counts;
  }, [currentRegistry]);

  // Fetch service registry from backend
  const fetchServiceRegistry = async () => {
    try {
      logger.apiCall('/api/services/registry', 'GET');
      const response = await orchestratorApi.request('/api/services/registry');
      if (response?.success && response.services) {
        setServiceRegistry(response.services);
        logger.apiResponse('/api/services/registry', true, response);
      }
    } catch (error) {
      logger.warn('Service registry not available, using fallback', error);
    }
  };

  // Fetch health, metrics, and environment data
  const fetchServiceData = async () => {
    setLoading(true);
    logger.apiCall('/api/health', 'GET');
    logger.apiCall('/api/metrics', 'GET');
    logger.apiCall('/api/health/checklist', 'GET');
    logger.apiCall('/api/services/status', 'GET');
    
    try {
      const [healthResponse, metricsResponse, checklistResponse, statusResponse] = await Promise.all([
        orchestratorApi.getHealth(),
        orchestratorApi.getMetrics(),
        orchestratorApi.getHealthChecklist(),
        orchestratorApi.getServicesStatus()
      ]);
      
      if (healthResponse?.success) {
        setHealthData(healthResponse.services || {});
        logger.apiResponse('/api/health', true, healthResponse);
      }
      
      if (metricsResponse?.success) {
        setMetricsData(metricsResponse.services || {});
        logger.apiResponse('/api/metrics', true, metricsResponse);
      }
      
      if (checklistResponse?.success && checklistResponse.health?.env) {
        setEnvironmentData(checklistResponse.health.env);
        logger.apiResponse('/api/health/checklist', true, checklistResponse);
      }
      if (statusResponse?.success) {
        setServicesStatus({
          summary: statusResponse.summary || {},
          heartbeats: statusResponse.heartbeats || {},
          runtime: statusResponse.runtime || {}
        });
        logger.apiResponse('/api/services/status', true, statusResponse);
      }
      
      setLastUpdated(new Date());
    } catch (error) {
      logger.error('Failed to fetch service data', error);
    } finally {
      setLoading(false);
    }
  };

  // Initial load of service registry and data
  useEffect(() => {
    fetchServiceRegistry();
    fetchServiceData();
  }, []);

  // Auto-refresh every 10 seconds
  useEffect(() => {
    const interval = setInterval(fetchServiceData, 10000);
    return () => clearInterval(interval);
  }, []);

  // Calculate overall status
  const overallStatus = useMemo(() => {
    const statuses = Object.values(healthData).map(h => h.status);
    if (statuses.includes('error')) return 'error';
    if (statuses.includes('degraded')) return 'degraded';
    if (statuses.length > 0) return 'ok';
    return 'unknown';
  }, [healthData]);

  // Service management actions
  const handleServiceAction = async (service, action) => {
    logger.userInteraction('service_action', `${service.name}:${action}`);
    setManagingService(service.name);
    
    try {
      let response;
      switch (action) {
        case 'start':
          response = await orchestratorApi.request(`/api/services/${service.name}/start`, { method: 'POST' });
          break;
        case 'stop':
          response = await orchestratorApi.request(`/api/services/${service.name}/stop`, { method: 'POST' });
          break;
        case 'restart':
          response = await orchestratorApi.request(`/api/services/${service.name}/restart`, { method: 'POST' });
          break;
        case 'configure':
          // TODO: Show configuration modal
          console.log(`Configure ${service.name}`);
          return;
        default:
          console.log(`Unknown action: ${action} for ${service.name}`);
          return;
      }
      
      if (response?.success) {
        logger.apiResponse(`/api/services/${service.name}/${action}`, true, response);
        // Refresh data after action
        setTimeout(fetchServiceData, 1000);
      } else {
        logger.error(`Service ${action} failed`, response);
      }
    } catch (error) {
      logger.error(`Failed to ${action} service ${service.name}`, error);
    } finally {
      setManagingService(null);
    }
  };

  const handleServiceManage = (service) => {
    setManagingService(service.name);
    // For now, just show available actions
    const actions = [
      { id: 'start', label: 'Start', icon: Play, color: 'text-green-600' },
      { id: 'stop', label: 'Stop', icon: Square, color: 'text-red-600' },
      { id: 'restart', label: 'Restart', icon: RotateCcw, color: 'text-blue-600' },
      { id: 'configure', label: 'Configure', icon: Settings, color: 'text-gray-600' }
    ];
    
    // Simple action selection for now - in a real app this would be a modal
    const selectedAction = prompt(`Select action for ${service.name}:\n${actions.map((a, i) => `${i + 1}. ${a.label}`).join('\n')}\n\nEnter number (1-${actions.length}):`);
    
    if (selectedAction) {
      const actionIndex = parseInt(selectedAction, 10) - 1;
      if (actionIndex >= 0 && actionIndex < actions.length) {
        handleServiceAction(service, actions[actionIndex].id);
      }
    } else {
      setManagingService(null);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Services Dashboard</h1>
          <p className="text-sm text-gray-600 mt-1">
            Monitor and manage {Object.keys(currentRegistry).length} backend services
          </p>
        </div>
        
        <div className="flex items-center space-x-3">
          {lastUpdated && (
            <span className="text-xs text-gray-500">
              Updated {lastUpdated.toLocaleTimeString()}
            </span>
          )}
          
          <button
            onClick={fetchServiceData}
            disabled={loading}
            className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Overall Status */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className={`w-3 h-3 rounded-full ${
              overallStatus === 'ok' ? 'bg-green-500' :
              overallStatus === 'degraded' ? 'bg-amber-500' :
              overallStatus === 'error' ? 'bg-red-500' : 'bg-gray-500'
            }`} />
            <span className="text-sm font-medium text-gray-900">
              System Status: <span className="capitalize">{overallStatus}</span>
            </span>
          </div>
          
          <div className="text-sm text-gray-600">
            {Object.keys(healthData).length} / {Object.keys(currentRegistry).length} services reporting
          </div>
        </div>
      </div>

      {/* Heartbeat-based Liveness */}
      <ServicesStatusCard status={servicesStatus} onRefresh={fetchServiceData} />

      {/* Category Navigation */}
      <ServiceCategoryNav
        activeCategory={activeCategory}
        onCategoryChange={setActiveCategory}
        serviceCounts={serviceCounts}
      />

      {/* Search and Filters */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
        <div className="flex items-center space-x-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search services..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>
          
          <div className="flex items-center text-sm text-gray-600">
            <Filter className="h-4 w-4 mr-1" />
            {filteredServices.length} services
          </div>
        </div>
      </div>

      {/* Services Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 md:gap-6">
        {filteredServices.map((service) => (
          <ServiceHealthCard
            key={service.name}
            service={service}
            healthData={healthData[service.name] || {}}
            metricsData={metricsData[service.name] || {}}
            onManage={handleServiceManage}
            isManaging={managingService === service.name}
            environmentData={environmentData}
          />
        ))}
      </div>

      {/* Empty State */}
      {filteredServices.length === 0 && (
        <div className="text-center py-12">
          <div className="text-gray-400 mb-4">
            <Search className="h-12 w-12 mx-auto" />
          </div>
          <h3 className="text-lg font-medium text-gray-900 mb-2">No services found</h3>
          <p className="text-gray-600">
            {searchTerm 
              ? `No services match "${searchTerm}" in the ${CATEGORY_CONFIG[activeCategory]?.label || activeCategory} category.`
              : `No services available in the ${CATEGORY_CONFIG[activeCategory]?.label || activeCategory} category.`
            }
          </p>
        </div>
      )}
    </div>
  );
}
