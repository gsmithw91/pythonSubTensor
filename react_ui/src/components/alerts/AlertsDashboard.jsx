import React, { useEffect, useState } from 'react';
import { Bell, AlertTriangle, Settings, Download, Plus, Trash2, Play, Pause } from 'lucide-react';
import { servicesApi, backendRoutesApi } from '../../services';
import useComponentLogger from '../../hooks/useComponentLogger';

const AlertsDashboard = ({ orchestratorApi }) => {
  const logger = useComponentLogger('AlertsDashboard');
  
  // State for alerts display
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [severity, setSeverity] = useState('');
  const [source, setSource] = useState('');
  const [limit, setLimit] = useState(50);
  
  // State for alert rules
  const [rules, setRules] = useState([]);
  const [rulesLoading, setRulesLoading] = useState(false);
  const [activeOnly, setActiveOnly] = useState(true);
  
  // State for configuration
  const [config, setConfig] = useState({});
  const [configLoading, setConfigLoading] = useState(false);
  
  // State for creating new rules
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newRule, setNewRule] = useState({
    preset: 'price_change',
    name: '',
    channels: 'discord',
    thresholdPercent: 5,
    timeframeMinutes: 60,
    direction: 'both',
    multiplierThreshold: 2.0,
    baselineHours: 24,
    cooldownMinutes: 60
  });
  
  // State for watchlist and spike detection
  const [watchlist, setWatchlist] = useState([]);
  const [spikeSettings, setSpikeSettings] = useState({
    enabled: true,
    threshold: 10,
    timeWindow: 5
  });

  const severities = ['info', 'warning', 'error', 'critical'];
  const presets = ['price_change', 'volume_spike', 'anomaly_detection', 'custom'];
  const channels = ['discord', 'email', 'slack', 'webhook'];

  // Load alerts
  const fetchAlerts = async () => {
    setLoading(true);
    try {
      const res = await backendRoutesApi.getRecentAlerts({ 
        limit, 
        source: source || undefined, 
        severity: severity || undefined 
      });
      if (res && res.success) {
        setAlerts(res.data.rows || []);
      }
    } catch (error) {
      logger.error('Failed to load alerts', error);
    } finally {
      setLoading(false);
    }
  };

  // Load alert rules
  const fetchRules = async () => {
    setRulesLoading(true);
    try {
      const res = await fetch(`/api/alerts/rules?active_only=${activeOnly ? '1' : '0'}`);
      const data = await res.json();
      if (data && data.success !== false) {
        setRules(data.rules || data.rows || []);
      }
    } catch (error) {
      logger.error('Failed to load rules', error);
    } finally {
      setRulesLoading(false);
    }
  };

  // Load configuration
  const fetchConfig = async () => {
    setConfigLoading(true);
    try {
      const res = await backendRoutesApi.getAlertsConfig();
      if (res && res.success) {
        setConfig(res.data.config || {});
      }
    } catch (error) {
      logger.error('Failed to load config', error);
    } finally {
      setConfigLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
    fetchRules();
    fetchConfig();
  }, []);

  useEffect(() => {
    fetchAlerts();
  }, [severity, source, limit]);

  useEffect(() => {
    fetchRules();
  }, [activeOnly]);

  // Create new alert rule
  const createRule = async () => {
    try {
      const payload = { preset: newRule.preset };
      
      if (newRule.preset === 'price_change') {
        Object.assign(payload, {
          name: newRule.name || `Price change ${newRule.thresholdPercent}%/${newRule.timeframeMinutes}m`,
          threshold_percent: Number(newRule.thresholdPercent),
          timeframe_minutes: Number(newRule.timeframeMinutes),
          direction: newRule.direction,
          notification_channels: newRule.channels.split(',').map(s => s.trim()).filter(Boolean),
          cooldown_minutes: Number(newRule.cooldownMinutes)
        });
      } else if (newRule.preset === 'volume_spike') {
        Object.assign(payload, {
          name: newRule.name || `Volume spike ${newRule.multiplierThreshold}x`,
          multiplier_threshold: Number(newRule.multiplierThreshold),
          baseline_hours: Number(newRule.baselineHours),
          notification_channels: newRule.channels.split(',').map(s => s.trim()).filter(Boolean),
          cooldown_minutes: Number(newRule.cooldownMinutes)
        });
      }

      const res = await fetch('/api/alerts/rules', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        setShowCreateForm(false);
        setNewRule({
          preset: 'price_change',
          name: '',
          channels: 'discord',
          thresholdPercent: 5,
          timeframeMinutes: 60,
          direction: 'both',
          multiplierThreshold: 2.0,
          baselineHours: 24,
          cooldownMinutes: 60
        });
        fetchRules();
      }
    } catch (error) {
      logger.error('Failed to create rule', error);
    }
  };

  // Toggle rule active status
  const toggleRule = async (ruleId, active) => {
    try {
      const res = await fetch(`/api/alerts/rules/${ruleId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ active })
      });
      if (res.ok) {
        fetchRules();
      }
    } catch (error) {
      logger.error('Failed to toggle rule', error);
    }
  };

  // Delete rule
  const deleteRule = async (ruleId) => {
    if (!window.confirm('Delete this alert rule?')) return;
    try {
      const res = await fetch(`/api/alerts/rules/${ruleId}`, { method: 'DELETE' });
      if (res.ok) {
        fetchRules();
      }
    } catch (error) {
      logger.error('Failed to delete rule', error);
    }
  };

  // Export alerts
  const exportAlerts = () => {
    const url = orchestratorApi?.getAlertsExportUrl?.({ 
      hours: 24, 
      source: source || undefined, 
      severity: severity || undefined 
    });
    if (url) {
      window.open(url, '_blank');
    }
  };

  // Emit test alert
  const emitTestAlert = async () => {
    try {
      await backendRoutesApi.emitAlert({
        source: 'dashboard_test',
        severity: 'info',
        message: 'Test alert from alerts dashboard',
        payload: { test: true, timestamp: new Date().toISOString() }
      });
      fetchAlerts();
    } catch (error) {
      logger.error('Failed to emit test alert', error);
    }
  };

  const getSeverityColor = (severity) => {
    switch (severity) {
      case 'critical': return 'text-red-700 bg-red-100';
      case 'error': return 'text-red-600 bg-red-50';
      case 'warning': return 'text-yellow-600 bg-yellow-50';
      case 'info': return 'text-blue-600 bg-blue-50';
      default: return 'text-gray-600 bg-gray-50';
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <Bell className="w-6 h-6 text-blue-600" />
            <h2 className="text-xl font-semibold text-gray-900">Alerts Dashboard</h2>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
              {alerts.length} alerts
            </span>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={emitTestAlert}
              className="px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded hover:bg-gray-200"
            >
              Test Alert
            </button>
            <button
              onClick={exportAlerts}
              className="px-3 py-1 text-sm bg-green-100 text-green-700 rounded hover:bg-green-200 flex items-center space-x-1"
            >
              <Download className="w-4 h-4" />
              <span>Export</span>
            </button>
          </div>
        </div>
      </div>

      {/* Filters and Controls */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Severity</label>
            <select 
              className="w-full border border-gray-300 rounded px-3 py-2" 
              value={severity} 
              onChange={e => setSeverity(e.target.value)}
            >
              <option value="">All Severities</option>
              {severities.map(s => (
                <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Source</label>
            <input 
              className="w-full border border-gray-300 rounded px-3 py-2" 
              value={source} 
              onChange={e => setSource(e.target.value)} 
              placeholder="e.g., price, anomaly_detector" 
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Limit</label>
            <input 
              className="w-full border border-gray-300 rounded px-3 py-2" 
              type="number"
              value={limit} 
              onChange={e => setLimit(Number(e.target.value))} 
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={fetchAlerts}
              disabled={loading}
              className="w-full px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? 'Loading...' : 'Refresh'}
            </button>
          </div>
        </div>
      </div>

      {/* Recent Alerts */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Recent Alerts</h3>
        </div>
        <div className="max-h-96 overflow-y-auto">
          {loading ? (
            <div className="p-4 text-center text-gray-500">Loading alerts...</div>
          ) : alerts.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No alerts found</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {alerts.map((alert, index) => (
                <div key={index} className="p-4 hover:bg-gray-50">
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getSeverityColor(alert.severity)}`}>
                          {alert.severity}
                        </span>
                        <span className="text-sm text-gray-500">{alert.source}</span>
                      </div>
                      <p className="text-sm text-gray-900 mb-1">{alert.message}</p>
                      <p className="text-xs text-gray-500">
                        {new Date(alert.timestamp || alert.created_at).toLocaleString()}
                      </p>
                    </div>
                    {alert.severity === 'critical' && (
                      <AlertTriangle className="w-5 h-5 text-red-500" />
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Alert Rules Management */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <Settings className="w-5 h-5 text-gray-600" />
            <h3 className="text-lg font-medium text-gray-900">Alert Rules</h3>
            <label className="flex items-center space-x-2">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={e => setActiveOnly(e.target.checked)}
                className="rounded"
              />
              <span className="text-sm text-gray-600">Active only</span>
            </label>
          </div>
          <button
            onClick={() => setShowCreateForm(!showCreateForm)}
            className="px-3 py-1 bg-blue-600 text-white rounded hover:bg-blue-700 flex items-center space-x-1"
          >
            <Plus className="w-4 h-4" />
            <span>New Rule</span>
          </button>
        </div>

        {/* Create Rule Form */}
        {showCreateForm && (
          <div className="p-4 border-b border-gray-200 bg-gray-50">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Preset</label>
                <select
                  className="w-full border border-gray-300 rounded px-3 py-2"
                  value={newRule.preset}
                  onChange={e => setNewRule({...newRule, preset: e.target.value})}
                >
                  {presets.map(p => (
                    <option key={p} value={p}>{p.replace('_', ' ').toUpperCase()}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
                <input
                  className="w-full border border-gray-300 rounded px-3 py-2"
                  value={newRule.name}
                  onChange={e => setNewRule({...newRule, name: e.target.value})}
                  placeholder="Auto-generated if empty"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Channels</label>
                <input
                  className="w-full border border-gray-300 rounded px-3 py-2"
                  value={newRule.channels}
                  onChange={e => setNewRule({...newRule, channels: e.target.value})}
                  placeholder="discord,email,slack"
                />
              </div>

              {newRule.preset === 'price_change' && (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Threshold %</label>
                    <input
                      type="number"
                      className="w-full border border-gray-300 rounded px-3 py-2"
                      value={newRule.thresholdPercent}
                      onChange={e => setNewRule({...newRule, thresholdPercent: Number(e.target.value)})}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Timeframe (min)</label>
                    <input
                      type="number"
                      className="w-full border border-gray-300 rounded px-3 py-2"
                      value={newRule.timeframeMinutes}
                      onChange={e => setNewRule({...newRule, timeframeMinutes: Number(e.target.value)})}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Direction</label>
                    <select
                      className="w-full border border-gray-300 rounded px-3 py-2"
                      value={newRule.direction}
                      onChange={e => setNewRule({...newRule, direction: e.target.value})}
                    >
                      <option value="both">Both</option>
                      <option value="up">Up</option>
                      <option value="down">Down</option>
                    </select>
                  </div>
                </>
              )}

              {newRule.preset === 'volume_spike' && (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Multiplier</label>
                    <input
                      type="number"
                      step="0.1"
                      className="w-full border border-gray-300 rounded px-3 py-2"
                      value={newRule.multiplierThreshold}
                      onChange={e => setNewRule({...newRule, multiplierThreshold: Number(e.target.value)})}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Baseline (hours)</label>
                    <input
                      type="number"
                      className="w-full border border-gray-300 rounded px-3 py-2"
                      value={newRule.baselineHours}
                      onChange={e => setNewRule({...newRule, baselineHours: Number(e.target.value)})}
                    />
                  </div>
                </>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Cooldown (min)</label>
                <input
                  type="number"
                  className="w-full border border-gray-300 rounded px-3 py-2"
                  value={newRule.cooldownMinutes}
                  onChange={e => setNewRule({...newRule, cooldownMinutes: Number(e.target.value)})}
                />
              </div>
            </div>
            <div className="mt-4 flex space-x-2">
              <button
                onClick={createRule}
                className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
              >
                Create Rule
              </button>
              <button
                onClick={() => setShowCreateForm(false)}
                className="px-4 py-2 bg-gray-300 text-gray-700 rounded hover:bg-gray-400"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Rules List */}
        <div className="max-h-64 overflow-y-auto">
          {rulesLoading ? (
            <div className="p-4 text-center text-gray-500">Loading rules...</div>
          ) : rules.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No alert rules found</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {rules.map((rule, index) => (
                <div key={index} className="p-4 flex items-center justify-between hover:bg-gray-50">
                  <div className="flex-1">
                    <div className="flex items-center space-x-2 mb-1">
                      <span className="font-medium text-gray-900">{rule.name}</span>
                      <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                        rule.active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'
                      }`}>
                        {rule.active ? 'Active' : 'Inactive'}
                      </span>
                    </div>
                    <p className="text-sm text-gray-600">
                      {rule.preset} • Channels: {rule.notification_channels?.join(', ') || 'None'}
                    </p>
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => toggleRule(rule.id, !rule.active)}
                      className={`p-1 rounded ${rule.active ? 'text-yellow-600 hover:bg-yellow-50' : 'text-green-600 hover:bg-green-50'}`}
                      title={rule.active ? 'Pause' : 'Resume'}
                    >
                      {rule.active ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                    </button>
                    <button
                      onClick={() => deleteRule(rule.id)}
                      className="p-1 text-red-600 hover:bg-red-50 rounded"
                      title="Delete"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AlertsDashboard;
