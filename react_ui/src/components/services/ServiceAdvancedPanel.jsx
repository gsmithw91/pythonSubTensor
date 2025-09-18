import React, { useState, useEffect } from 'react';
import { 
  Settings, 
  Activity, 
  Network, 
  Zap, 
  Clock, 
  AlertTriangle,
  CheckCircle,
  XCircle,
  RefreshCw,
  Download,
  Upload,
  Play,
  Square,
  RotateCcw
} from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

export default function ServiceAdvancedPanel({ service, onClose }) {
  const logger = useComponentLogger('ServiceAdvancedPanel');
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState({
    health: null,
    diagnostics: null,
    config: null,
    configHistory: [],
    dependencyImpact: null,
    performance: null
  });
  const [configEditing, setConfigEditing] = useState(false);
  const [configValues, setConfigValues] = useState({});
  const [toast, setToast] = useState({ show: false, message: '', type: 'info' });

  const showToast = (message, type = 'info') => {
    setToast({ show: true, message, type });
    setTimeout(() => setToast({ show: false, message: '', type: 'info' }), 3000);
  };

  useEffect(() => {
    if (service) {
      fetchAdvancedData();
    }
  }, [service]);

  const fetchAdvancedData = async () => {
    setLoading(true);
    try {
      const [healthRes, diagnosticsRes, configRes, historyRes, impactRes, performanceRes] = await Promise.all([
        orchestratorApi.getServiceHealth(service.name).catch(() => null),
        orchestratorApi.getServiceDiagnostics(service.name).catch(() => null),
        orchestratorApi.getServiceConfig(service.name).catch(() => null),
        orchestratorApi.getServiceConfigHistory(service.name, 5).catch(() => null),
        orchestratorApi.getServiceDependencyImpact(service.name).catch(() => null),
        orchestratorApi.getServicePerformanceAnalytics(service.name, 24).catch(() => null)
      ]);

      setData({
        health: healthRes?.success ? healthRes.health : null,
        diagnostics: diagnosticsRes?.success ? diagnosticsRes.diagnostics : null,
        config: configRes?.success ? configRes : null,
        configHistory: historyRes?.success ? historyRes.history : [],
        dependencyImpact: impactRes?.success ? impactRes : null,
        performance: performanceRes?.success ? performanceRes : null
      });

      if (configRes?.success && configRes.config) {
        setConfigValues(configRes.config);
      }
    } catch (error) {
      logger.error('Failed to fetch advanced service data:', error);
      showToast('Failed to load service data', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleServiceAction = async (action) => {
    try {
      setLoading(true);
      const response = await orchestratorApi.controlService(service.name, action);
      
      if (response?.success) {
        showToast(`Service ${action} completed successfully`, 'success');
        // Refresh data after action
        setTimeout(fetchAdvancedData, 1000);
      } else {
        showToast(`Service ${action} failed: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error(`Service ${action} failed:`, error);
      showToast(`Service ${action} failed`, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleConfigSave = async () => {
    try {
      setLoading(true);
      const response = await orchestratorApi.updateServiceConfig(
        service.name, 
        configValues, 
        'database', 
        'ui'
      );
      
      if (response?.success) {
        showToast('Configuration saved successfully', 'success');
        setConfigEditing(false);
        fetchAdvancedData();
      } else {
        showToast(`Configuration save failed: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error('Config save failed:', error);
      showToast('Configuration save failed', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleConfigValidate = async () => {
    try {
      const response = await orchestratorApi.validateServiceConfig(service.name, configValues);
      
      if (response?.success) {
        if (response.valid) {
          showToast('Configuration is valid', 'success');
        } else {
          showToast(`Configuration errors: ${response.errors.join(', ')}`, 'error');
        }
      }
    } catch (error) {
      logger.error('Config validation failed:', error);
      showToast('Configuration validation failed', 'error');
    }
  };

  const renderOverviewTab = () => (
    <div className="space-y-6">
      {/* Service Actions */}
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
          <Zap className="h-5 w-5 mr-2 text-blue-500" />
          Service Actions
        </h3>
        <div className="flex space-x-3">
          <button
            onClick={() => handleServiceAction('start')}
            disabled={loading}
            className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:opacity-50"
          >
            <Play className="h-4 w-4 mr-1" />
            Start
          </button>
          <button
            onClick={() => handleServiceAction('stop')}
            disabled={loading}
            className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-red-600 hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
          >
            <Square className="h-4 w-4 mr-1" />
            Stop
          </button>
          <button
            onClick={() => handleServiceAction('restart')}
            disabled={loading}
            className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-yellow-600 hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-yellow-500 disabled:opacity-50"
          >
            <RotateCcw className="h-4 w-4 mr-1" />
            Restart
          </button>
          <button
            onClick={fetchAdvancedData}
            disabled={loading}
            className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Health Status */}
      {data.health && (
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
            <Activity className="h-5 w-5 mr-2 text-green-500" />
            Health Status
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex items-center">
              <div className={`w-3 h-3 rounded-full mr-3 ${
                data.health.status === 'healthy' ? 'bg-green-500' :
                data.health.status === 'degraded' ? 'bg-yellow-500' :
                data.health.status === 'unhealthy' ? 'bg-orange-500' :
                data.health.status === 'critical' ? 'bg-red-500' : 'bg-gray-500'
              }`} />
              <span className="text-sm font-medium text-gray-900">
                Status: {data.health.status}
              </span>
            </div>
            <div className="flex items-center">
              <span className="text-sm text-gray-600">
                Health Score: {data.health.health_score}/100
              </span>
            </div>
          </div>
          
          {data.health.recommendations && data.health.recommendations.length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-medium text-gray-900 mb-2">Recommendations:</h4>
              <ul className="text-sm text-gray-600 space-y-1">
                {data.health.recommendations.map((rec, index) => (
                  <li key={index} className="flex items-start">
                    <AlertTriangle className="h-4 w-4 mr-2 text-yellow-500 mt-0.5 flex-shrink-0" />
                    {rec}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Dependency Impact */}
      {data.dependencyImpact && (
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
            <Network className="h-5 w-5 mr-2 text-purple-500" />
            Dependency Impact
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <h4 className="text-sm font-medium text-gray-900 mb-2">Dependencies ({data.dependencyImpact.dependencies.length})</h4>
              <div className="space-y-1">
                {data.dependencyImpact.dependencies.map((dep, index) => (
                  <div key={index} className="flex items-center text-sm">
                    <div className={`w-2 h-2 rounded-full mr-2 ${
                      dep.status === 'running' ? 'bg-green-500' : 'bg-red-500'
                    }`} />
                    {dep.name}
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h4 className="text-sm font-medium text-gray-900 mb-2">Dependents ({data.dependencyImpact.dependents.length})</h4>
              <div className="space-y-1">
                {data.dependencyImpact.dependents.map((dep, index) => (
                  <div key={index} className="flex items-center text-sm">
                    <div className={`w-2 h-2 rounded-full mr-2 ${
                      dep.status === 'running' ? 'bg-green-500' : 'bg-red-500'
                    }`} />
                    {dep.name}
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="mt-4 p-3 bg-blue-50 rounded-md">
            <p className="text-sm text-blue-800">
              Impact Score: {data.dependencyImpact.impact_score}
            </p>
          </div>
        </div>
      )}
    </div>
  );

  const renderConfigTab = () => (
    <div className="space-y-6">
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <Settings className="h-5 w-5 mr-2 text-gray-500" />
            Configuration
          </h3>
          <div className="flex space-x-2">
            {!configEditing ? (
              <button
                onClick={() => setConfigEditing(true)}
                className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
                Edit
              </button>
            ) : (
              <>
                <button
                  onClick={handleConfigValidate}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  Validate
                </button>
                <button
                  onClick={handleConfigSave}
                  disabled={loading}
                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50"
                >
                  Save
                </button>
                <button
                  onClick={() => {
                    setConfigEditing(false);
                    setConfigValues(data.config?.config || {});
                  }}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  Cancel
                </button>
              </>
            )}
          </div>
        </div>

        {data.config && (
          <div className="space-y-4">
            {Object.entries(configValues).map(([key, value]) => (
              <div key={key}>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  {key}
                </label>
                {configEditing ? (
                  <input
                    type="text"
                    value={value || ''}
                    onChange={(e) => setConfigValues(prev => ({
                      ...prev,
                      [key]: e.target.value
                    }))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                ) : (
                  <div className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-md text-sm text-gray-900">
                    {value || 'Not set'}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Configuration History */}
      {data.configHistory.length > 0 && (
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
            <Clock className="h-5 w-5 mr-2 text-gray-500" />
            Configuration History
          </h3>
          <div className="space-y-3">
            {data.configHistory.map((entry, index) => (
              <div key={index} className="border-l-4 border-blue-500 pl-4 py-2">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-gray-900">
                    Version {entry.version}
                  </span>
                  <span className="text-xs text-gray-500">
                    {new Date(entry.updated_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm text-gray-600">
                  Updated by: {entry.updated_by}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  const renderPerformanceTab = () => (
    <div className="space-y-6">
      {data.performance && (
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <h3 className="text-lg font-medium text-gray-900 mb-4 flex items-center">
            <Activity className="h-5 w-5 mr-2 text-green-500" />
            Performance Analytics (24h)
          </h3>
          {Object.entries(data.performance.analytics).map(([serviceName, metrics]) => (
            <div key={serviceName} className="mb-6">
              <h4 className="text-md font-medium text-gray-800 mb-3">{serviceName}</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {Object.entries(metrics).map(([metricName, metricData]) => (
                  <div key={metricName} className="bg-gray-50 rounded-lg p-3">
                    <h5 className="text-sm font-medium text-gray-700 mb-2">{metricName}</h5>
                    <div className="space-y-1 text-xs text-gray-600">
                      <div>Count: {metricData.count}</div>
                      <div>Min: {metricData.min?.toFixed(2)}</div>
                      <div>Max: {metricData.max?.toFixed(2)}</div>
                      <div>Avg: {metricData.avg?.toFixed(2)}</div>
                      <div className={`font-medium ${
                        metricData.trend === 'increasing' ? 'text-green-600' :
                        metricData.trend === 'decreasing' ? 'text-red-600' : 'text-gray-600'
                      }`}>
                        Trend: {metricData.trend}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'config', label: 'Configuration', icon: Settings },
    { id: 'performance', label: 'Performance', icon: Activity }
  ];

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-6xl w-full max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">{service.name}</h2>
            <p className="text-sm text-gray-600">{service.description}</p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600"
          >
            <XCircle className="h-6 w-6" />
          </button>
        </div>

        {/* Tabs */}
        <div className="border-b border-gray-200">
          <nav className="flex space-x-8 px-6">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`py-4 px-1 border-b-2 font-medium text-sm flex items-center ${
                    activeTab === tab.id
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

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-200px)]">
          {loading && (
            <div className="flex items-center justify-center py-8">
              <RefreshCw className="h-6 w-6 animate-spin text-blue-500" />
              <span className="ml-2 text-gray-600">Loading...</span>
            </div>
          )}
          
          {!loading && (
            <>
              {activeTab === 'overview' && renderOverviewTab()}
              {activeTab === 'config' && renderConfigTab()}
              {activeTab === 'performance' && renderPerformanceTab()}
            </>
          )}
        </div>
      </div>

      {/* Toast */}
      {toast.show && (
        <div className={`fixed bottom-4 right-4 px-4 py-2 rounded-md shadow-lg text-white ${
          toast.type === 'success' ? 'bg-green-600' :
          toast.type === 'error' ? 'bg-red-600' : 'bg-blue-600'
        }`}>
          {toast.message}
        </div>
      )}
    </div>
  );
}
