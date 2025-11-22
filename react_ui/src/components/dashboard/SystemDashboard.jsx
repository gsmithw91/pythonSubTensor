/**
 * System Dashboard - Comprehensive Service Health Overview
 * Displays real-time service health, metrics, and system status
 */

import React, { useState, useEffect } from 'react';
import { 
  Server, 
  Activity, 
  AlertTriangle, 
  CheckCircle, 
  XCircle, 
  RefreshCw,
  TrendingUp,
  Clock,
  Zap
} from 'lucide-react';
import { useServices } from '../core/ServiceProvider';
import LivePortfolioValueCard from './LivePortfolioValueCard';
import MetricsScrapeCard from './MetricsScrapeCard';
import ServiceHealthCard from '../shared/ServiceHealthCard';

const SystemDashboard = () => {
  const {
    serviceHealth,
    systemMetrics,
    isConnected,
    healthLoading,
    healthError,
    refreshHealth,
    getUnhealthyServices,
    getSystemHealthSummary,
    services,
    agents
  } = useServices();

  const [lastRefresh, setLastRefresh] = useState(Date.now());
  const [autoRefresh, setAutoRefresh] = useState(true);

  const healthSummary = getSystemHealthSummary();
  const unhealthyServices = getUnhealthyServices();

  // Auto-refresh every 30 seconds
  useEffect(() => {
    if (!autoRefresh) return;

    const interval = setInterval(() => {
      refreshHealth();
      setLastRefresh(Date.now());
    }, 30000);

    return () => clearInterval(interval);
  }, [autoRefresh, refreshHealth]);

  const handleManualRefresh = async () => {
    await refreshHealth();
    setLastRefresh(Date.now());
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'healthy':
      case 'ok':
        return 'text-green-600 bg-green-100';
      case 'degraded':
        return 'text-yellow-600 bg-yellow-100';
      case 'error':
      case 'critical':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'healthy':
      case 'ok':
        return <CheckCircle className="w-4 h-4" />;
      case 'degraded':
        return <AlertTriangle className="w-4 h-4" />;
      case 'error':
      case 'critical':
        return <XCircle className="w-4 h-4" />;
      default:
        return <Activity className="w-4 h-4" />;
    }
  };

  if (healthLoading && Object.keys(services).length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex items-center space-x-2">
          <RefreshCw className="w-5 h-5 animate-spin" />
          <span>Loading system health...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <Server className="w-6 h-6 text-blue-600" />
          <h1 className="text-2xl font-bold text-gray-900">System Dashboard</h1>
        </div>
        
        <div className="flex items-center space-x-4">
        <div className="flex items-center space-x-2" aria-live="polite">
          <div className={`w-3 h-3 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`} />
          <span className="text-sm text-gray-600">
            {isConnected ? 'Connected' : 'Disconnected'}
          </span>
        </div>
          
          <button
            onClick={handleManualRefresh}
            disabled={healthLoading}
            className="flex items-center space-x-2 px-3 py-1 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${healthLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          
          <label className="flex items-center space-x-2">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded"
            />
            <span className="text-sm text-gray-600">Auto-refresh</span>
          </label>
        </div>
      </div>

      {/* Error Alert */}
      {healthError && (
        <div className="bg-red-50 border border-red-200 rounded-md p-4">
          <div className="flex items-center space-x-2">
            <XCircle className="w-5 h-5 text-red-600" />
            <span className="text-red-800 font-medium">Health Check Error</span>
          </div>
          <p className="text-red-700 mt-1">{healthError}</p>
        </div>
      )}

      {/* System Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Overall System Health */}
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">System Health</p>
              <p className="text-2xl font-bold text-gray-900">{healthSummary.healthPercentage}%</p>
            </div>
            <div className={`p-3 rounded-full ${getStatusColor(healthSummary.status)}`}>
              {getStatusIcon(healthSummary.status)}
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {healthSummary.healthy}/{healthSummary.total} services healthy
          </p>
        </div>

        {/* Total Services */}
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Services</p>
              <p className="text-2xl font-bold text-gray-900">{Object.keys(services).length}</p>
            </div>
            <div className="p-3 rounded-full bg-blue-100 text-blue-600">
              <Server className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {Object.keys(agents).length} agents available
          </p>
        </div>

        {/* Response Time */}
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Avg Response</p>
              <p className="text-2xl font-bold text-gray-900">
                {systemMetrics.avgResponseTime || 0}ms
              </p>
            </div>
            <div className="p-3 rounded-full bg-green-100 text-green-600">
              <Zap className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {systemMetrics.successRate?.toFixed(1) || 0}% success rate
          </p>
        </div>

        {/* Live Portfolio Value */}
        <LivePortfolioValueCard />
      </div>

      {/* Unhealthy Services Alert */}
      {unhealthyServices.length > 0 && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-md p-4" aria-live="polite">
          <div className="flex items-center space-x-2 mb-2">
            <AlertTriangle className="w-5 h-5 text-yellow-600" />
            <span className="text-yellow-800 font-medium">
              {unhealthyServices.length} Service{unhealthyServices.length > 1 ? 's' : ''} Need Attention
            </span>
          </div>
          <div className="space-y-1">
            {unhealthyServices.map((service) => (
              <div key={service.name} className="flex items-center justify-between text-sm">
                <span className="text-yellow-700">{service.name}</span>
                <span className={`px-2 py-1 rounded-full text-xs ${getStatusColor(service.status)}`}>
                  {service.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Services Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Services Status */}
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">Services Status</h3>
          </div>
          <div className="p-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Object.entries(services).map(([name, service]) => (
                <ServiceHealthCard
                  key={name}
                  serviceName={name}
                  status={service.status}
                  capabilities={service.capabilities || []}
                  metrics={service.metrics || {}}
                  lastCheck={service.lastHealthCheck}
                />
              ))}
            </div>
          </div>
        </div>

        {/* Agents Status */}
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">Agents Status</h3>
          </div>
          <div className="p-6">
            <div className="space-y-4">
              {Object.entries(agents).map(([name, agent]) => (
                <div key={name} className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className={`p-2 rounded-full ${getStatusColor(agent.status)}`}>
                      {getStatusIcon(agent.status)}
                    </div>
                    <div>
                      <p className="font-medium text-gray-900">{name}</p>
                      <p className="text-sm text-gray-500">
                        {agent.capabilities?.slice(0, 2).join(', ')}
                        {agent.capabilities?.length > 2 && '...'}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <span className={`px-2 py-1 rounded-full text-xs ${getStatusColor(agent.status)}`}>
                      {agent.status || 'unknown'}
                    </span>
                    {agent.metrics && (
                      <p className="text-xs text-gray-500 mt-1">
                        {agent.metrics.totalExecutions || 0} executions
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* System Metrics */}
      {systemMetrics && Object.keys(systemMetrics).length > 0 && (
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">System Metrics</h3>
          </div>
          <div className="p-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="text-center">
                <p className="text-2xl font-bold text-gray-900">{systemMetrics.totalRequests || 0}</p>
                <p className="text-sm text-gray-600">Total Requests</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-green-600">{systemMetrics.successRate?.toFixed(1) || 0}%</p>
                <p className="text-sm text-gray-600">Success Rate</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-red-600">{systemMetrics.failureRate?.toFixed(1) || 0}%</p>
                <p className="text-sm text-gray-600">Failure Rate</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-blue-600">{systemMetrics.avgResponseTime || 0}ms</p>
                <p className="text-sm text-gray-600">Avg Response</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Prometheus scrape (raw) */}
      <MetricsScrapeCard />
    </div>
  );
};

export default SystemDashboard;
