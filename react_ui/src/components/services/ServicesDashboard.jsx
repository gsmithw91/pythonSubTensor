import React, { useState, useEffect, useMemo } from 'react';
import { 
  Activity, 
  AlertTriangle, 
  CheckCircle, 
  XCircle, 
  RefreshCw, 
  Settings, 
  Play, 
  Square, 
  RotateCcw,
  Zap,
  Database,
  Bell,
  Users,
  Server,
  Shield,
  TrendingUp,
  Globe,
  Cpu,
  File as FileTemplate,
  Network,
  BarChart3,
  Wrench,
  Search,
  Filter
} from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';
import ServiceAdvancedPanel from './ServiceAdvancedPanel';
import ServiceTemplatesPanel from './ServiceTemplatesPanel';
import ServiceConfigModal from './ServiceConfigModal';
import LoggingControls from '../common/LoggingControls';
import ServicesStatusCard from './ServicesStatusCard';
import ServiceCategoryNav, { CATEGORY_CONFIG } from './ServiceCategoryNav';
import ServiceHealthCard from './ServiceHealthCard';
import AutoTraderPanel from './AutoTraderPanel';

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
  const [activeView, setActiveView] = useState('dashboard'); // dashboard | templates | advanced
  const [selectedService, setSelectedService] = useState(null);
  const [showAdvancedPanel, setShowAdvancedPanel] = useState(false);
  const [healthSummary, setHealthSummary] = useState(null);
  const [bulkAction, setBulkAction] = useState('');
  const [selectedServices, setSelectedServices] = useState(new Set());
  const [dependencyGraph, setDependencyGraph] = useState(null);
  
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
      const response = await orchestratorApi.getServiceRegistry();
      if (response?.success && response.services) {
        setServiceRegistry(response.services);
        logger.apiResponse('/api/services/registry', true, response);
        logger.info(`Loaded ${Object.keys(response.services).length} services from backend registry`);
      } else {
        logger.warn('Backend registry returned no services, using fallback');
      }
    } catch (error) {
      logger.warn('Service registry not available, using fallback', error);
    }
  };

  // Fetch enhanced health summary
  const fetchHealthSummary = async () => {
    try {
      const response = await orchestratorApi.getServiceHealthSummary();
      if (response?.success) {
        setHealthSummary(response.summary);
      }
    } catch (error) {
      logger.warn('Failed to fetch health summary:', error);
    }
  };

  // Fetch dependency graph
  const fetchDependencyGraph = async () => {
    try {
      const response = await orchestratorApi.getServiceDependencyGraph();
      if (response?.success) {
        setDependencyGraph(response);
      }
    } catch (error) {
      logger.warn('Failed to fetch dependency graph:', error);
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
    fetchHealthSummary();
    if (activeView === 'advanced') {
      fetchDependencyGraph();
    }
  }, [activeView]);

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

  // Bulk service actions
  const handleBulkAction = async () => {
    if (!bulkAction || selectedServices.size === 0) return;
    
    setLoading(true);
    try {
      const serviceNames = Array.from(selectedServices);
      const response = await orchestratorApi.bulkServiceAction(bulkAction, serviceNames);
      
      if (response?.success) {
        const { successful, failed, total } = response;
        showToast(`Bulk ${bulkAction}: ${successful}/${total} services completed successfully`, 
                  failed > 0 ? 'warning' : 'success');
        
        // Clear selection and refresh data
        setSelectedServices(new Set());
        setBulkAction('');
        setTimeout(fetchServiceData, 1000);
      } else {
        showToast(`Bulk ${bulkAction} failed: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error('Bulk action failed:', error);
      showToast(`Bulk ${bulkAction} failed`, 'error');
    } finally {
      setLoading(false);
    }
  };

  // Auto-heal services
  const handleAutoHeal = async () => {
    setLoading(true);
    try {
      const response = await orchestratorApi.autoHealServices();
      
      if (response?.success) {
        const { actions_taken, successful_actions } = response.summary;
        showToast(`Auto-heal completed: ${successful_actions}/${actions_taken} actions successful`, 'success');
        setTimeout(fetchServiceData, 1000);
      } else {
        showToast(`Auto-heal failed: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error('Auto-heal failed:', error);
      showToast('Auto-heal failed', 'error');
    } finally {
      setLoading(false);
    }
  };

  // Initialize services
  const handleInitializeServices = async () => {
    setLoading(true);
    try {
      const response = await orchestratorApi.initializeServices();
      
      if (response?.success) {
        const { initialized, total } = response;
        showToast(`Service initialization: ${initialized}/${total} services initialized`, 'success');
        setTimeout(fetchServiceData, 1000);
      } else {
        showToast(`Service initialization failed: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error('Service initialization failed:', error);
      showToast('Service initialization failed', 'error');
    } finally {
      setLoading(false);
    }
  };

  // Toggle service selection for bulk actions
  const toggleServiceSelection = (serviceName) => {
    const newSelection = new Set(selectedServices);
    if (newSelection.has(serviceName)) {
      newSelection.delete(serviceName);
    } else {
      newSelection.add(serviceName);
    }
    setSelectedServices(newSelection);
  };

  // Select all filtered services
  const selectAllServices = () => {
    const allServiceNames = filteredServices.map(s => s.name);
    setSelectedServices(new Set(allServiceNames));
  };

  // Clear service selection
  const clearServiceSelection = () => {
    setSelectedServices(new Set());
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

        {/* View Tabs */}
        <div className="border-t border-gray-200 mt-4">
          <nav className="flex space-x-8">
            {[
              { id: 'dashboard', label: 'Dashboard', icon: Activity },
              { id: 'templates', label: 'Templates', icon: FileTemplate },
              { id: 'advanced', label: 'Advanced', icon: Wrench }
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveView(tab.id)}
                  className={`py-4 px-1 border-b-2 font-medium text-sm flex items-center ${
                    activeView === tab.id
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  <Icon className="h-4 w-4 mr-2" />
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Render content based on active view */}
      {activeView === 'templates' && <ServiceTemplatesPanel />}
      
      {activeView === 'dashboard' && (
        <>
          {/* Bulk Actions Bar */}
          {selectedServices.size > 0 && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-4">
                  <span className="text-sm font-medium text-blue-900">
                    {selectedServices.size} service{selectedServices.size !== 1 ? 's' : ''} selected
                  </span>
                  <select
                    value={bulkAction}
                    onChange={(e) => setBulkAction(e.target.value)}
                    className="text-sm border border-blue-300 rounded px-3 py-1"
                  >
                    <option value="">Select action...</option>
                    <option value="start">Start All</option>
                    <option value="stop">Stop All</option>
                    <option value="restart">Restart All</option>
                  </select>
                  <button
                    onClick={handleBulkAction}
                    disabled={!bulkAction || loading}
                    className="inline-flex items-center px-3 py-1 border border-transparent text-sm font-medium rounded text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50"
                  >
                    <Zap className="h-4 w-4 mr-1" />
                    Execute
                  </button>
                </div>
                <div className="flex items-center space-x-2">
                  <button
                    onClick={selectAllServices}
                    className="text-sm text-blue-600 hover:text-blue-800"
                  >
                    Select All
                  </button>
                  <button
                    onClick={clearServiceSelection}
                    className="text-sm text-blue-600 hover:text-blue-800"
                  >
                    Clear
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Enhanced Actions Bar */}
          <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <button
                  onClick={handleAutoHeal}
                  disabled={loading}
                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 disabled:opacity-50"
                >
                  <Shield className="h-4 w-4 mr-2" />
                  Auto-Heal
                </button>
                <button
                  onClick={handleInitializeServices}
                  disabled={loading}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
                >
                  <Play className="h-4 w-4 mr-2" />
                  Initialize All
                </button>
              </div>
              
              {healthSummary && (
                <div className="flex items-center space-x-4 text-sm">
                  <div className="flex items-center">
                    <div className="w-3 h-3 bg-green-500 rounded-full mr-2"></div>
                    <span>Running: {healthSummary.running_services}</span>
                  </div>
                  <div className="flex items-center">
                    <div className="w-3 h-3 bg-red-500 rounded-full mr-2"></div>
                    <span>Stopped: {healthSummary.stopped_services}</span>
                  </div>
                  <div className="flex items-center">
                    <div className="w-3 h-3 bg-yellow-500 rounded-full mr-2"></div>
                    <span>Unhealthy: {healthSummary.unhealthy_services?.length || 0}</span>
                  </div>
                </div>
              )}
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

      {/* Automated Trader Panel */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4 mb-4">
        <h3 className="text-lg font-medium text-gray-900 mb-2 flex items-center">
          <TrendingUp className="h-5 w-5 mr-2 text-emerald-600" />
          Automated Trading
        </h3>
        <AutoTraderPanel />
      </div>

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
            isSelected={selectedServices.has(service.name)}
            onToggleSelection={() => toggleServiceSelection(service.name)}
            onAdvanced={() => {
              setSelectedService(service);
              setShowAdvancedPanel(true);
            }}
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
        </>
      )}

      {/* Advanced View */}
      {activeView === 'advanced' && (
        <div className="space-y-6">
          {/* Dependency Graph */}
          {dependencyGraph && (
            <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
              <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
                <Network className="h-5 w-5 mr-2 text-purple-500" />
                Service Dependencies
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <h4 className="text-sm font-medium text-gray-700 mb-3">Statistics</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span>Total Services:</span>
                      <span className="font-medium">{dependencyGraph.stats?.total_services || 0}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Total Dependencies:</span>
                      <span className="font-medium">{dependencyGraph.stats?.total_dependencies || 0}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Isolated Services:</span>
                      <span className="font-medium">{dependencyGraph.stats?.isolated_services || 0}</span>
                    </div>
                  </div>
                </div>
                <div>
                  <h4 className="text-sm font-medium text-gray-700 mb-3">Categories</h4>
                  <div className="flex flex-wrap gap-2">
                    {dependencyGraph.categories?.map((category, index) => (
                      <span
                        key={index}
                        className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800"
                      >
                        {category}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Performance Analytics */}
          <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
            <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
              <BarChart3 className="h-5 w-5 mr-2 text-green-500" />
              Performance Analytics
            </h3>
            <p className="text-gray-600">
              Performance analytics and metrics visualization will be displayed here.
              This includes service response times, throughput, error rates, and resource usage.
            </p>
          </div>

          {/* System Health Overview */}
          {healthSummary && (
            <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
              <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
                <Activity className="h-5 w-5 mr-2 text-blue-500" />
                System Health Overview
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {Object.entries(healthSummary.by_category || {}).map(([category, stats]) => (
                  <div key={category} className="border border-gray-200 rounded-lg p-4">
                    <h4 className="text-sm font-medium text-gray-900 mb-2 capitalize">{category}</h4>
                    <div className="space-y-1 text-sm text-gray-600">
                      <div className="flex justify-between">
                        <span>Total:</span>
                        <span>{stats.total}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>Running:</span>
                        <span className="text-green-600">{stats.running}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>Healthy:</span>
                        <span className="text-blue-600">{stats.healthy}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Advanced Service Panel */}
      {showAdvancedPanel && selectedService && (
        <ServiceAdvancedPanel
          service={selectedService}
          onClose={() => {
            setShowAdvancedPanel(false);
            setSelectedService(null);
          }}
        />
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
