import React, { useState, useEffect, useMemo } from 'react';
import { RefreshCw, Search, Filter, Play, Square, RotateCcw, Settings } from 'lucide-react';
import ServiceCategoryNav, { CATEGORY_CONFIG } from './ServiceCategoryNav';
import ServiceHealthCard from './ServiceHealthCard';
import orchestratorApi from '../../services/orchestratorApi';
import ServicesStatusCard from './ServicesStatusCard';
import useComponentLogger from '../../hooks/useComponentLogger';
import ServiceConfigModal from './ServiceConfigModal';
import LoggingControls from '../common/LoggingControls';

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
  const [activeCategory, setActiveCategory] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [serviceRegistry, setServiceRegistry] = useState({});
  const [healthData, setHealthData] = useState({});
  const [metricsData, setMetricsData] = useState({});
  const [environmentData, setEnvironmentData] = useState({});
  const [servicesStatus, setServicesStatus] = useState({});
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [managingService, setManagingService] = useState(null);
  const [configService, setConfigService] = useState(null);
  const [autoRefreshEnabled, setAutoRefreshEnabled] = useState(true);
  const [refreshIntervalMs, setRefreshIntervalMs] = useState(10000);
  const [statusFilter, setStatusFilter] = useState('all'); // all | ok | degraded | error
  const [runningFilter, setRunningFilter] = useState('all'); // all | running | stopped
  const [toast, setToast] = useState({ open: false, message: '', kind: 'info' });
  const [lateFilter, setLateFilter] = useState('all'); // all | late | ontime
  const showToast = (message, kind='info', ms=2500) => {
    setToast({ open: true, message, kind });
    setTimeout(() => setToast({ open: false, message: '', kind: 'info' }), ms);
  };

  // Get current service registry (from backend or fallback)
  const currentRegistry = useMemo(() => {
    return Object.keys(serviceRegistry).length > 0 ? serviceRegistry : FALLBACK_SERVICE_REGISTRY;
  }, [serviceRegistry]);

  // Filter services by category and search term
  const getHeartbeatInfo = (service) => {
    try {
      const hbMap = servicesStatus?.heartbeats || {};
      const hb = hbMap[service.name] || {};
      const now = Date.now();
      let lastTs = null;
      // Prefer numeric epoch ms from heartbeats
      if (typeof hb.last_ts === 'number') lastTs = hb.last_ts;
      // Try iso in health details
      if (!lastTs) {
        const iso = healthData[service.name]?.details?.last_cycle;
        if (iso && typeof iso === 'string') {
          const t = Date.parse(iso);
          if (!Number.isNaN(t)) lastTs = t;
        }
      }
      const intervalSec = Number(healthData[service.name]?.details?.interval_seconds || hb.interval_seconds || 0) || 0;
      const agoSec = lastTs ? Math.max(0, Math.round((now - lastTs) / 1000)) : null;
      const late = agoSec != null && intervalSec > 0 ? (agoSec > intervalSec * 2) : false;
      return { lastTs, agoSec, intervalSec, late };
    } catch (_) {
      return { lastTs: null, agoSec: null, intervalSec: 0, late: false };
    }
  };

  const filteredServices = useMemo(() => {
    let services = Object.values(currentRegistry);
    
    if (activeCategory !== 'all') {
      services = services.filter(service => service.category === activeCategory);
    }
    if (statusFilter !== 'all') {
      services = services.filter(service => (healthData[service.name]?.status || 'unknown') === statusFilter);
    }
    if (runningFilter !== 'all') {
      services = services.filter(service => {
        const running = healthData[service.name]?.details?.running === true;
        return runningFilter === 'running' ? running : !running;
      });
    }
    if (lateFilter !== 'all') {
      services = services.filter(service => {
        const info = getHeartbeatInfo(service);
        return lateFilter === 'late' ? info.late : !info.late;
      });
    }
    
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      services = services.filter(service => 
        service.name.toLowerCase().includes(term) ||
        service.description.toLowerCase().includes(term)
      );
    }
    
    return services;
  }, [currentRegistry, activeCategory, statusFilter, runningFilter, lateFilter, searchTerm, healthData, servicesStatus]);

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
    if (!autoRefreshEnabled) return;
    const interval = setInterval(fetchServiceData, refreshIntervalMs);
    return () => clearInterval(interval);
  }, [autoRefreshEnabled, refreshIntervalMs]);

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
        showToast(`${service.name}: ${action} sent`, 'success');
      } else {
        logger.error(`Service ${action} failed`, response);
        showToast(`${service.name}: ${action} failed${response?.error ? ` - ${response.error}` : ''}`, 'error');
      }
    } catch (error) {
      logger.error(`Failed to ${action} service ${service.name}`, error);
      showToast(`${service.name}: ${action} error`, 'error');
    } finally {
      setManagingService(null);
    }
  };

  const handleServiceManage = (service) => {
    setManagingService(service.name);
    const supports = service?.supports || {};
    if (supports.config_get || supports.config_update) {
      setConfigService(service);
    } else {
      // fallback: no config support, keep previous prompt for actions
      const actions = [
        { id: 'start', label: 'Start' },
        { id: 'stop', label: 'Stop' },
        { id: 'restart', label: 'Restart' }
      ];
      const selectedAction = prompt(`Select action for ${service.name}:\n${actions.map((a, i) => `${i + 1}. ${a.label}`).join('\n')}\n\nEnter number (1-${actions.length}):`);
      if (selectedAction) {
        const actionIndex = parseInt(selectedAction, 10) - 1;
        if (actionIndex >= 0 && actionIndex < actions.length) {
          handleServiceAction(service, actions[actionIndex].id);
        }
      } else {
        setManagingService(null);
      }
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 space-y-4">
      {/* Header (sticky) */}
      <div className="sticky top-0 z-10 bg-white/95 backdrop-blur border-b border-slate-200 -mx-4 sm:-mx-6 lg:-mx-8 px-4 sm:px-6 lg:px-8 py-2">
        <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Services</h1>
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

          {/* Auto-refresh controls */}
          <div className="flex items-center space-x-2">
            <label className="text-xs text-gray-600">Auto</label>
            <input
              type="checkbox"
              checked={autoRefreshEnabled}
              onChange={(e) => setAutoRefreshEnabled(e.target.checked)}
              className="h-4 w-4"
            />
            <select
              value={String(refreshIntervalMs)}
              onChange={(e) => setRefreshIntervalMs(parseInt(e.target.value, 10))}
              disabled={!autoRefreshEnabled}
              className="text-xs border rounded px-2 py-1 text-gray-700"
            >
              <option value="5000">5s</option>
              <option value="10000">10s</option>
              <option value="30000">30s</option>
              <option value="60000">60s</option>
            </select>
          </div>
        </div>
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

      {/* Logging Controls */}
      <LoggingControls />

      {/* Heartbeat-based Liveness */}
      <ServicesStatusCard status={servicesStatus} onRefresh={fetchServiceData} />

      {/* Category Navigation */}
      <ServiceCategoryNav
        activeCategory={activeCategory}
        onCategoryChange={setActiveCategory}
        serviceCounts={serviceCounts}
      />

      {/* Search and Filters */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-3">
        <div className="flex items-center flex-wrap gap-3">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search services..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-3 py-1.5 border border-gray-300 rounded-md focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>
          
          {/* Status filter chips */}
          <div className="flex items-center gap-2 text-xs">
            <span className="text-gray-500 flex items-center"><Filter className="h-4 w-4 mr-1" />Status:</span>
            {['all','ok','degraded','error'].map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2 py-1 rounded-full border text-xs ${statusFilter===s ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'}`}
              >
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>

          {/* Running filter chips */}
          <div className="flex items-center gap-2 text-xs">
            <span className="text-gray-500 flex items-center"><Filter className="h-4 w-4 mr-1" />Running:</span>
            {['all','running','stopped'].map(s => (
              <button
                key={s}
                onClick={() => setRunningFilter(s)}
                className={`px-2 py-1 rounded-full border text-xs ${runningFilter===s ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'}`}
              >
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>

          {/* Late filter chips */}
          <div className="flex items-center gap-2 text-xs">
            <span className="text-gray-500 flex items-center"><Filter className="h-4 w-4 mr-1" />Late:</span>
            {['all','late','ontime'].map(s => (
              <button
                key={s}
                onClick={() => setLateFilter(s)}
                className={`px-2 py-1 rounded-full border text-xs ${lateFilter===s ? 'bg-amber-600 text-white border-amber-600' : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'}`}
              >
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>

          <div className="flex items-center text-sm text-gray-600 ml-auto">
            <Filter className="h-4 w-4 mr-1" />
            {filteredServices.length} services
          </div>
        </div>
      </div>

      {/* Services Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 md:gap-6">
        {filteredServices.map((service) => (
          <ServiceHealthCard
            key={`${service.category || 'uncat'}:${service.name}`}
            service={service}
            healthData={healthData[service.name] || {}}
            metricsData={metricsData[service.name] || {}}
            heartbeatInfo={getHeartbeatInfo(service)}
            onManage={handleServiceManage}
            onAction={(svc, action) => handleServiceAction(svc, action)}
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

      {/* Config Modal */}
      {configService && (
        <ServiceConfigModal
          service={configService}
          onClose={() => { setConfigService(null); setManagingService(null); }}
          onSaved={() => { setConfigService(null); setManagingService(null); fetchServiceData(); }}
        />
      )}

      {/* Toast */}
      {toast.open && (
        <div className={`fixed bottom-4 right-4 z-50 px-4 py-2 rounded shadow text-sm ${toast.kind==='success' ? 'bg-green-600 text-white' : toast.kind==='error' ? 'bg-red-600 text-white' : 'bg-gray-800 text-white'}`}>
          {toast.message}
        </div>
      )}
    </div>
  );
}
