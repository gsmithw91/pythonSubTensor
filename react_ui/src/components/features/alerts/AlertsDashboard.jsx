/**
 * Alerts Dashboard - Consolidated Alert Management
 * Combines alert overview, rules management, and configuration
 */

import React, { useState, useEffect } from 'react';
import { 
  Bell, 
  AlertTriangle, 
  CheckCircle, 
  XCircle, 
  Settings, 
  Plus,
  Trash2,
  Edit,
  Clock,
  TrendingUp,
  Volume2
} from 'lucide-react';
import { useServices } from '../../core/ServiceProvider';

const AlertsDashboard = () => {
  const { executeServiceCommand, getServiceStatus } = useServices();
  
  const [alerts, setAlerts] = useState([]);
  const [alertRules, setAlertRules] = useState([]);
  const [activeTab, setActiveTab] = useState('overview');
  const [isLoading, setIsLoading] = useState(true);
  const [newRule, setNewRule] = useState({
    name: '',
    type: 'price_change',
    conditions: {},
    enabled: true
  });

  // Fetch alerts and rules on mount
  useEffect(() => {
    fetchAlertsData();
  }, []);

  const fetchAlertsData = async () => {
    try {
      setIsLoading(true);
      
      // Fetch recent alerts
      const alertsResponse = await executeServiceCommand('alerts', 'getRecentAlerts', { limit: 50 });
      if (alertsResponse.success) {
        setAlerts(alertsResponse.data || []);
      }

      // Fetch alert rules
      const rulesResponse = await executeServiceCommand('alerts', 'getAlertRules');
      if (rulesResponse.success) {
        setAlertRules(rulesResponse.data || []);
      }

    } catch (error) {
      console.error('Failed to fetch alerts data:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCreateRule = async () => {
    try {
      const response = await executeServiceCommand('alerts', 'createAlertRule', newRule);
      if (response.success) {
        setAlertRules(prev => [...prev, response.data]);
        setNewRule({
          name: '',
          type: 'price_change',
          conditions: {},
          enabled: true
        });
      }
    } catch (error) {
      console.error('Failed to create alert rule:', error);
    }
  };

  const handleDeleteRule = async (ruleId) => {
    try {
      const response = await executeServiceCommand('alerts', 'deleteAlertRule', { ruleId });
      if (response.success) {
        setAlertRules(prev => prev.filter(rule => rule.id !== ruleId));
      }
    } catch (error) {
      console.error('Failed to delete alert rule:', error);
    }
  };

  const handleToggleRule = async (ruleId, enabled) => {
    try {
      const response = await executeServiceCommand('alerts', 'updateAlertRule', { 
        ruleId, 
        updates: { enabled } 
      });
      if (response.success) {
        setAlertRules(prev => prev.map(rule => 
          rule.id === ruleId ? { ...rule, enabled } : rule
        ));
      }
    } catch (error) {
      console.error('Failed to toggle alert rule:', error);
    }
  };

  const getAlertTypeColor = (type) => {
    switch (type) {
      case 'price_change':
        return 'text-blue-600 bg-blue-100';
      case 'volume_spike':
        return 'text-green-600 bg-green-100';
      case 'portfolio_risk':
        return 'text-red-600 bg-red-100';
      case 'service_health':
        return 'text-yellow-600 bg-yellow-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getAlertSeverityColor = (severity) => {
    switch (severity) {
      case 'critical':
        return 'text-red-600 bg-red-100';
      case 'warning':
        return 'text-yellow-600 bg-yellow-100';
      case 'info':
        return 'text-blue-600 bg-blue-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const formatTimestamp = (timestamp) => {
    return new Date(timestamp).toLocaleString();
  };

  const recentAlerts = alerts.slice(0, 10);
  const criticalAlerts = alerts.filter(alert => alert.severity === 'critical');
  const activeRules = alertRules.filter(rule => rule.enabled);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <Bell className="w-6 h-6 text-orange-600" />
          <h1 className="text-2xl font-bold text-gray-900">Alerts Dashboard</h1>
        </div>
        
        <button
          onClick={fetchAlertsData}
          className="flex items-center space-x-2 px-3 py-1 bg-orange-600 text-white rounded-md hover:bg-orange-700"
        >
          <Bell className="w-4 h-4" />
          <span>Refresh</span>
        </button>
      </div>

      {/* Alert Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Alerts</p>
              <p className="text-2xl font-bold text-gray-900">{alerts.length}</p>
            </div>
            <div className="p-3 rounded-full bg-blue-100 text-blue-600">
              <Bell className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">Last 24 hours</p>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Critical Alerts</p>
              <p className="text-2xl font-bold text-red-600">{criticalAlerts.length}</p>
            </div>
            <div className="p-3 rounded-full bg-red-100 text-red-600">
              <AlertTriangle className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">Require attention</p>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Active Rules</p>
              <p className="text-2xl font-bold text-green-600">{activeRules.length}</p>
            </div>
            <div className="p-3 rounded-full bg-green-100 text-green-600">
              <CheckCircle className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">Out of {alertRules.length} total</p>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Alert Rate</p>
              <p className="text-2xl font-bold text-purple-600">
                {alerts.length > 0 ? Math.round(alerts.length / 24) : 0}/hr
              </p>
            </div>
            <div className="p-3 rounded-full bg-purple-100 text-purple-600">
              <TrendingUp className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-gray-500 mt-2">Average rate</p>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {[
            { id: 'overview', name: 'Overview', icon: Bell },
            { id: 'rules', name: 'Alert Rules', icon: Settings },
            { id: 'history', name: 'History', icon: Clock }
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center space-x-2 py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-orange-500 text-orange-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              <tab.icon className="w-4 h-4" />
              <span>{tab.name}</span>
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Recent Alerts */}
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Recent Alerts</h3>
            </div>
            <div className="p-6">
              {recentAlerts.length > 0 ? (
                <div className="space-y-4">
                  {recentAlerts.map((alert, index) => (
                    <div key={index} className="flex items-start space-x-3 p-3 border border-gray-200 rounded-lg">
                      <div className={`p-2 rounded-full ${getAlertSeverityColor(alert.severity)}`}>
                        {alert.severity === 'critical' ? (
                          <AlertTriangle className="w-4 h-4" />
                        ) : (
                          <Bell className="w-4 h-4" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-gray-900">{alert.title || alert.message}</p>
                        <p className="text-sm text-gray-600">{alert.description || alert.source}</p>
                        <div className="flex items-center space-x-4 mt-2">
                          <span className={`px-2 py-1 rounded-full text-xs ${getAlertTypeColor(alert.type)}`}>
                            {alert.type}
                          </span>
                          <span className="text-xs text-gray-500">
                            {formatTimestamp(alert.timestamp)}
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <Bell className="w-12 h-12 mx-auto mb-3 text-gray-400" />
                  <p>No recent alerts</p>
                </div>
              )}
            </div>
          </div>

          {/* Critical Alerts */}
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Critical Alerts</h3>
            </div>
            <div className="p-6">
              {criticalAlerts.length > 0 ? (
                <div className="space-y-4">
                  {criticalAlerts.map((alert, index) => (
                    <div key={index} className="flex items-start space-x-3 p-3 border border-red-200 rounded-lg bg-red-50">
                      <div className="p-2 rounded-full bg-red-100 text-red-600">
                        <AlertTriangle className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-red-900">{alert.title || alert.message}</p>
                        <p className="text-sm text-red-700">{alert.description || alert.source}</p>
                        <span className="text-xs text-red-600 mt-1 block">
                          {formatTimestamp(alert.timestamp)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <CheckCircle className="w-12 h-12 mx-auto mb-3 text-green-400" />
                  <p>No critical alerts</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'rules' && (
        <div className="space-y-6">
          {/* Create New Rule */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Create Alert Rule</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Rule Name</label>
                <input
                  type="text"
                  value={newRule.name}
                  onChange={(e) => setNewRule(prev => ({ ...prev, name: e.target.value }))}
                  placeholder="Enter rule name"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Alert Type</label>
                <select
                  value={newRule.type}
                  onChange={(e) => setNewRule(prev => ({ ...prev, type: e.target.value }))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-500"
                >
                  <option value="price_change">Price Change</option>
                  <option value="volume_spike">Volume Spike</option>
                  <option value="portfolio_risk">Portfolio Risk</option>
                  <option value="service_health">Service Health</option>
                </select>
              </div>
              <div className="flex items-end">
                <button
                  onClick={handleCreateRule}
                  disabled={!newRule.name.trim()}
                  className="w-full flex items-center justify-center space-x-2 px-4 py-2 bg-orange-600 text-white rounded-md hover:bg-orange-700 disabled:opacity-50"
                >
                  <Plus className="w-4 h-4" />
                  <span>Create Rule</span>
                </button>
              </div>
            </div>
          </div>

          {/* Alert Rules List */}
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Alert Rules</h3>
            </div>
            <div className="p-6">
              {alertRules.length > 0 ? (
                <div className="space-y-4">
                  {alertRules.map((rule) => (
                    <div key={rule.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                      <div className="flex items-center space-x-4">
                        <div className={`p-2 rounded-full ${getAlertTypeColor(rule.type)}`}>
                          <Bell className="w-4 h-4" />
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{rule.name}</p>
                          <p className="text-sm text-gray-600">{rule.type}</p>
                        </div>
                      </div>
                      <div className="flex items-center space-x-3">
                        <label className="flex items-center">
                          <input
                            type="checkbox"
                            checked={rule.enabled}
                            onChange={(e) => handleToggleRule(rule.id, e.target.checked)}
                            className="rounded"
                          />
                          <span className="ml-2 text-sm text-gray-600">Enabled</span>
                        </label>
                        <button
                          onClick={() => handleDeleteRule(rule.id)}
                          className="p-2 text-red-600 hover:bg-red-50 rounded-md"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <Settings className="w-12 h-12 mx-auto mb-3 text-gray-400" />
                  <p>No alert rules configured</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'history' && (
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">Alert History</h3>
          </div>
          <div className="p-6">
            {alerts.length > 0 ? (
              <div className="space-y-3">
                {alerts.map((alert, index) => (
                  <div key={index} className="flex items-center justify-between p-3 border border-gray-200 rounded-lg">
                    <div className="flex items-center space-x-3">
                      <div className={`p-2 rounded-full ${getAlertSeverityColor(alert.severity)}`}>
                        {alert.severity === 'critical' ? (
                          <AlertTriangle className="w-4 h-4" />
                        ) : (
                          <Bell className="w-4 h-4" />
                        )}
                      </div>
                      <div>
                        <p className="font-medium text-gray-900">{alert.title || alert.message}</p>
                        <p className="text-sm text-gray-600">{alert.source}</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <span className={`px-2 py-1 rounded-full text-xs ${getAlertSeverityColor(alert.severity)}`}>
                        {alert.severity}
                      </span>
                      <p className="text-xs text-gray-500 mt-1">
                        {formatTimestamp(alert.timestamp)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                <Clock className="w-12 h-12 mx-auto mb-3 text-gray-400" />
                <p>No alert history available</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default AlertsDashboard;
