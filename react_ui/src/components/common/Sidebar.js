import React, { useState, useEffect } from 'react';
import { 
  Bot, 
  Activity, 
  Server, 
  Zap, 
  BarChart3, 
  Database, 
  TrendingUp,
  PieChart,
  Settings,
  PlayCircle,
  Menu,
  X,
  Bell,
  Layers,
  Workflow
} from 'lucide-react';
import { buildBackendUrl } from '../../utils/backendBase';
import { appLogger } from '../../utils/logger';
import orchestratorApi from '../../services/orchestratorApi';

const Sidebar = ({ 
  isOpen, 
  onToggle, 
  activeTab, 
  onTabChange, 
  isConnected,
  alertsCount = 0 
}) => {
  const [serviceStatus, setServiceStatus] = useState({});
  const [serviceRegistry, setServiceRegistry] = useState({});
  const [navigationItems, setNavigationItems] = useState([]);
  const [loading, setLoading] = useState(false);

  // Core navigation items that are always available
  const coreNavigationItems = [
    { id: 'dashboard', label: 'Portfolio Dashboard', icon: <PieChart className="w-5 h-5" />, color: 'blue', category: 'core' },
    { id: 'services', label: 'Services', icon: <Layers className="w-5 h-5" />, color: 'indigo', category: 'core', enhanced: true },
    { id: 'chat', label: 'AI Assistant', icon: <Bot className="w-5 h-5" />, color: 'orange', category: 'core' },
  ];

  // Service category to navigation mapping
  const serviceNavMapping = {
    'agents': { icon: <Bot className="w-5 h-5" />, color: 'purple', priority: 1 },
    'workflows': { icon: <PlayCircle className="w-5 h-5" />, color: 'green', priority: 2 },
    'data': { icon: <Database className="w-5 h-5" />, color: 'indigo', priority: 3 },
    'alerts': { icon: <Bell className="w-5 h-5" />, color: 'orange', priority: 5 },
    'analysis': { icon: <TrendingUp className="w-5 h-5" />, color: 'teal', priority: 6 },
    'trading': { icon: <BarChart3 className="w-5 h-5" />, color: 'green', priority: 7 },
    'utilities': { icon: <Settings className="w-5 h-5" />, color: 'rose', priority: 8 }
  };

  // Static navigation items for features not tied to services
  const staticNavigationItems = [
    { id: 'agent_workflows', label: 'Agent Workflows', icon: <Workflow className="w-5 h-5" />, color: 'purple', category: 'static' },
    { id: 'returns', label: 'Returns Summary', icon: <TrendingUp className="w-5 h-5" />, color: 'teal', category: 'static' },
    { id: 'price', label: 'Price Snapshot', icon: <BarChart3 className="w-5 h-5" />, color: 'cyan', category: 'static' },
    { id: 'leaderboard', label: 'Strategy Leaderboard', icon: <BarChart3 className="w-5 h-5" />, color: 'green', category: 'static' },
    { id: 'trading_advisor', label: 'Trading Advisor', icon: <Bot className="w-5 h-5" />, color: 'emerald', category: 'static' },
    { id: 'rebalance', label: 'Rebalance', icon: <PieChart className="w-5 h-5" />, color: 'orange', category: 'static' },
    { id: 'alert_rules', label: 'Alert Rules', icon: <Bell className="w-5 h-5" />, color: 'orange', category: 'static', badgeCount: alertsCount },
    { id: 'alerts', label: 'Alerts Overview', icon: <Bell className="w-5 h-5" />, color: 'orange', category: 'static' },
    { id: 'workflows', label: 'Workflow Manager', icon: <PlayCircle className="w-5 h-5" />, color: 'green', category: 'static' },
    { id: 'automation', label: 'Strategy Automation', icon: <Zap className="w-5 h-5" />, color: 'orange', category: 'static' },
    { id: 'progress', label: 'Real-time Progress', icon: <Activity className="w-5 h-5" />, color: 'purple', category: 'static' },
    { id: 'data', label: 'Data Files', icon: <Database className="w-5 h-5" />, color: 'indigo', category: 'static' },
    { id: 'databases', label: 'Databases', icon: <Database className="w-5 h-5" />, color: 'indigo', category: 'static' },
    { id: 'subnet_docs', label: 'Subnet Docs', icon: <BarChart3 className="w-5 h-5" />, color: 'cyan', category: 'static' },
    { id: 'registry', label: 'Subnet Registry', icon: <Server className="w-5 h-5" />, color: 'blue', category: 'static' },
    { id: 'agents', label: 'Agent Directory', icon: <Bot className="w-5 h-5" />, color: 'purple', category: 'static' },
    { id: 'logs', label: 'Logs', icon: <Activity className="w-5 h-5" />, color: 'purple', category: 'static' },
    { id: 'docs', label: 'Docs', icon: <BarChart3 className="w-5 h-5" />, color: 'cyan', category: 'static' },
    { id: 'mcp', label: 'MCP Tools', icon: <Settings className="w-5 h-5" />, color: 'rose', category: 'static' },
  ];

  // Fetch service registry and status for dynamic navigation
  useEffect(() => {
    const fetchServiceData = async () => {
      setLoading(true);
      try {
        const [registryResponse, healthResponse, metricsResponse] = await Promise.all([
          orchestratorApi.request('/api/services/registry'),
          orchestratorApi.getHealth(),
          orchestratorApi.getMetrics()
        ]);

        // Update service registry
        if (registryResponse?.success && registryResponse.services) {
          setServiceRegistry(registryResponse.services);
          appLogger.debug('Service registry updated', { 
            categories: Object.keys(registryResponse.services),
            totalServices: Object.values(registryResponse.services).reduce((acc, cat) => acc + Object.keys(cat).length, 0)
          });
        }

        // Update service status
        if (healthResponse?.success && metricsResponse?.success) {
          const combinedStatus = {};
          const services = healthResponse.services || {};
          const metrics = metricsResponse.services || {};

          Object.keys(services).forEach(serviceName => {
            combinedStatus[serviceName] = {
              ...services[serviceName],
              metrics: metrics[serviceName] || {}
            };
          });

          setServiceStatus(combinedStatus);
          appLogger.debug('Service status updated', { serviceCount: Object.keys(combinedStatus).length });
        }
      } catch (error) {
        appLogger.warn('Failed to fetch service data for sidebar', error);
      } finally {
        setLoading(false);
      }
    };

    if (isConnected) {
      fetchServiceData();
      // Refresh service data every 30 seconds
      const interval = setInterval(fetchServiceData, 30000);
      return () => clearInterval(interval);
    }
  }, [isConnected]);

  // Build dynamic navigation items based on service registry
  useEffect(() => {
    const buildNavigationItems = () => {
      let items = [...coreNavigationItems];

      // Add service-based navigation items
      Object.keys(serviceRegistry).forEach(category => {
        const categoryConfig = serviceNavMapping[category];
        if (categoryConfig && Object.keys(serviceRegistry[category]).length > 0) {
          const serviceCount = Object.keys(serviceRegistry[category]).length;
          items.push({
            id: category,
            label: `${category.charAt(0).toUpperCase() + category.slice(1)} (${serviceCount})`,
            icon: categoryConfig.icon,
            color: categoryConfig.color,
            category: 'service',
            serviceCategory: category,
            priority: categoryConfig.priority,
            enhanced: true
          });
        }
      });

      // Add static navigation items
      items = [...items, ...staticNavigationItems];

      // Sort by priority (lower numbers first) and then alphabetically
      items.sort((a, b) => {
        if (a.priority && b.priority) return a.priority - b.priority;
        if (a.priority) return -1;
        if (b.priority) return 1;
        return a.label.localeCompare(b.label);
      });

      setNavigationItems(items);
      appLogger.debug('Navigation items built', { 
        totalItems: items.length,
        coreItems: items.filter(i => i.category === 'core').length,
        serviceItems: items.filter(i => i.category === 'service').length,
        staticItems: items.filter(i => i.category === 'static').length
      });
    };

    buildNavigationItems();
  }, [serviceRegistry, alertsCount]);

  // Calculate overall service health for enhanced items
  const getServiceHealth = (tabId) => {
    if (!serviceStatus || Object.keys(serviceStatus).length === 0) return 'unknown';
    
    const services = Object.values(serviceStatus);
    const statuses = services.map(s => s.status || 'unknown');
    
    if (statuses.includes('error')) return 'error';
    if (statuses.includes('degraded')) return 'degraded'; 
    if (statuses.includes('ok')) return 'ok';
    return 'unknown';
  };

  const getServiceCount = () => {
    return Object.keys(serviceStatus).length;
  };

  const colorClasses = {
    blue: (isActive) => isActive ? 'bg-blue-100 text-blue-700 border-blue-200' : 'text-gray-600 hover:bg-blue-50 hover:text-blue-600',
    green: (isActive) => isActive ? 'bg-green-100 text-green-700 border-green-200' : 'text-gray-600 hover:bg-green-50 hover:text-green-600',
    purple: (isActive) => isActive ? 'bg-purple-100 text-purple-700 border-purple-200' : 'text-gray-600 hover:bg-purple-50 hover:text-purple-600',
    indigo: (isActive) => isActive ? 'bg-indigo-100 text-indigo-700 border-indigo-200' : 'text-gray-600 hover:bg-indigo-50 hover:text-indigo-600',
    orange: (isActive) => isActive ? 'bg-orange-100 text-orange-700 border-orange-200' : 'text-gray-600 hover:bg-orange-50 hover:text-orange-600',
    teal: (isActive) => isActive ? 'bg-teal-100 text-teal-700 border-teal-200' : 'text-gray-600 hover:bg-teal-50 hover:text-teal-600',
    cyan: (isActive) => isActive ? 'bg-cyan-100 text-cyan-700 border-cyan-200' : 'text-gray-600 hover:bg-cyan-50 hover:text-cyan-600',
    emerald: (isActive) => isActive ? 'bg-emerald-100 text-emerald-700 border-emerald-200' : 'text-gray-600 hover:bg-emerald-50 hover:text-emerald-600',
    rose: (isActive) => isActive ? 'bg-rose-100 text-rose-700 border-rose-200' : 'text-gray-600 hover:bg-rose-50 hover:text-rose-600',
  };

  const getHealthIndicator = (health) => {
    switch (health) {
      case 'ok': return <div className="w-2 h-2 bg-green-500 rounded-full" />;
      case 'degraded': return <div className="w-2 h-2 bg-amber-500 rounded-full" />;
      case 'error': return <div className="w-2 h-2 bg-red-500 rounded-full" />;
      default: return <div className="w-2 h-2 bg-gray-300 rounded-full" />;
    }
  };

  return (
    <div className={`${isOpen ? 'w-64' : 'w-16'} bg-white shadow-lg transition-all duration-300 flex flex-col h-screen overflow-hidden`}>
      {/* Sidebar Header */}
      <div className="p-4 border-b">
        <div className="flex items-center justify-between">
          {isOpen && (
            <div>
              <h2 className="text-lg font-bold text-gray-800">Bittensor AI</h2>
              <p className="text-xs text-gray-500">Multi-Agent System</p>
            </div>
          )}
          <button
            data-testid="sidebar-toggle"
            onClick={onToggle}
            className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
          >
            {isOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-4 space-y-2 overflow-y-auto">
        {navigationItems.map((item) => {
          const isActive = activeTab === item.id;
          const serviceHealth = item.enhanced ? getServiceHealth(item.id) : null;
          
          return (
            <button
              key={item.id}
              data-testid={`nav-${item.id}`}
              onClick={() => {
                appLogger.userInteraction('navigate', 'SidebarItem', { to: item.id });
                onTabChange(item.id);
              }}
              className={`w-full flex items-center space-x-3 px-3 py-3 rounded-lg border transition-all relative ${
                isActive ? 'border-current' : 'border-transparent'
              } ${colorClasses[item.color] ? colorClasses[item.color](isActive) : colorClasses.blue(isActive)}`}
            >
              <div className="flex items-center space-x-2">
                {item.icon}
                {item.enhanced && serviceHealth && (
                  <div className="relative">
                    {getHealthIndicator(serviceHealth)}
                  </div>
                )}
              </div>
              
              {isOpen && (
                <div className="flex-1 flex items-center justify-between">
                  <span className="font-medium">{item.label}</span>
                  
                  {/* Badges and indicators */}
                  <div className="flex items-center space-x-1">
                    {item.badgeCount > 0 && (
                      <span className="inline-flex items-center justify-center text-[10px] font-medium w-4 h-4 rounded-full bg-red-500 text-white">
                        {item.badgeCount}
                      </span>
                    )}
                    
                    {item.enhanced && serviceHealth && (
                      <span className="text-xs px-1 py-0.5 rounded bg-gray-100 text-gray-600">
                        {getServiceCount()}
                      </span>
                    )}
                  </div>
                </div>
              )}
            </button>
          );
        })}

        {/* External Returns Explorer Link */}
        <a
          href={buildBackendUrl('/returns')}
          target="_blank"
          rel="noreferrer"
          className="w-full flex items-center space-x-3 px-3 py-3 rounded-lg border transition-all text-gray-600 hover:bg-teal-50 hover:text-teal-700 border-transparent"
        >
          <TrendingUp className="w-5 h-5" />
          {isOpen && <span className="font-medium">Open Returns Explorer</span>}
        </a>
      </nav>

      {/* Sidebar Footer - System Status */}
      <div className="p-4 border-t">
        <div className={`flex items-center space-x-2 ${isOpen ? 'justify-start' : 'justify-center'}`}>
          <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`}></div>
          {isOpen && (
            <div className="flex flex-col">
              <span className={`text-sm ${isConnected ? 'text-green-600' : 'text-red-600'}`}>
                {isConnected ? 'Connected' : 'Disconnected'}
              </span>
              {isConnected && Object.keys(serviceStatus).length > 0 && (
                <span className="text-xs text-gray-500">
                  {Object.keys(serviceStatus).length} services
                </span>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Sidebar;
