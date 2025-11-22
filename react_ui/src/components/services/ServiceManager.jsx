import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { Play, Square, RefreshCw, AlertCircle, CheckCircle, XCircle, Clock, Settings, History } from 'lucide-react';

const ServiceManager = () => {
  const [services, setServices] = useState({});
  const [categories, setCategories] = useState({});
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [loading, setLoading] = useState(false);
  const [operationHistory, setOperationHistory] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [selectedService, setSelectedService] = useState(null);
  const [showConfig, setShowConfig] = useState(false);
  const [config, setConfig] = useState({});
  const [batchOperation, setBatchOperation] = useState({ services: [], operation: '' });

  const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:5001';

  // Fetch service status
  const fetchServiceStatus = useCallback(async () => {
    try {
      setLoading(true);
      const response = await axios.get(`${API_BASE}/api/services/lifecycle/status`);
      if (response.data.success) {
        setServices(response.data.status.services);
        
        // Group by category
        const cats = {};
        Object.entries(response.data.status.services).forEach(([name, info]) => {
          const cat = info.category || 'uncategorized';
          if (!cats[cat]) cats[cat] = [];
          cats[cat].push({ name, ...info });
        });
        setCategories(cats);
      }
    } catch (error) {
      console.error('Failed to fetch service status:', error);
    } finally {
      setLoading(false);
    }
  }, [API_BASE]);

  // Fetch operation history
  const fetchHistory = useCallback(async () => {
    try {
      const response = await axios.get(`${API_BASE}/api/services/lifecycle/history`);
      if (response.data.success) {
        setOperationHistory(response.data.history);
      }
    } catch (error) {
      console.error('Failed to fetch history:', error);
    }
  }, [API_BASE]);

  useEffect(() => {
    fetchServiceStatus();
    const interval = setInterval(fetchServiceStatus, 10000); // Refresh every 10 seconds
    return () => clearInterval(interval);
  }, [fetchServiceStatus]);

  // Service control operations
  const controlService = async (serviceName, operation) => {
    try {
      setLoading(true);
      const endpoint = `${API_BASE}/api/services/lifecycle/${operation}/${serviceName}`;
      const payload = operation === 'start' && config[serviceName] ? { config: config[serviceName] } : {};
      
      const response = await axios.post(endpoint, payload);
      
      if (response.data.success) {
        // Show success notification
        showNotification(`Service ${serviceName} ${operation} successful`, 'success');
        // Refresh status
        await fetchServiceStatus();
        // Update history
        await fetchHistory();
      } else {
        showNotification(`Failed to ${operation} ${serviceName}: ${response.data.error}`, 'error');
      }
    } catch (error) {
      showNotification(`Error: ${error.message}`, 'error');
    } finally {
      setLoading(false);
    }
  };

  // Batch operations
  const executeBatchOperation = async () => {
    if (!batchOperation.operation || batchOperation.services.length === 0) {
      showNotification('Please select services and an operation', 'warning');
      return;
    }

    try {
      setLoading(true);
      const response = await axios.post(`${API_BASE}/api/services/lifecycle/batch`, {
        operation: batchOperation.operation,
        services: batchOperation.services,
        parallel: true
      });

      if (response.data.success) {
        const { successful, failed } = response.data.summary;
        showNotification(`Batch operation completed: ${successful} successful, ${failed} failed`, 
                        failed > 0 ? 'warning' : 'success');
        await fetchServiceStatus();
        setBatchOperation({ services: [], operation: '' });
      }
    } catch (error) {
      showNotification(`Batch operation failed: ${error.message}`, 'error');
    } finally {
      setLoading(false);
    }
  };

  // Notification helper
  const [notification, setNotification] = useState(null);
  const showNotification = (message, type) => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  };

  // Get status icon
  const getStatusIcon = (status) => {
    switch (status) {
      case 'running':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'stopped':
        return <XCircle className="w-5 h-5 text-gray-400" />;
      case 'error':
        return <AlertCircle className="w-5 h-5 text-red-500" />;
      case 'starting':
      case 'stopping':
        return <Clock className="w-5 h-5 text-yellow-500 animate-pulse" />;
      default:
        return <AlertCircle className="w-5 h-5 text-gray-400" />;
    }
  };

  // Get status color
  const getStatusColor = (status) => {
    switch (status) {
      case 'running':
        return 'bg-green-100 text-green-800';
      case 'stopped':
        return 'bg-gray-100 text-gray-800';
      case 'error':
        return 'bg-red-100 text-red-800';
      case 'starting':
      case 'stopping':
        return 'bg-yellow-100 text-yellow-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  // Filter services by category
  const getFilteredServices = () => {
    if (selectedCategory === 'all') {
      return Object.entries(services);
    }
    return Object.entries(services).filter(([_, info]) => info.category === selectedCategory);
  };

  return (
    <div className="p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Service Manager</h1>
        <p className="text-gray-600">Monitor and control all Bittensor services</p>
      </div>

      {/* Notification */}
      {notification && (
        <div className={`mb-4 p-4 rounded-lg flex items-center justify-between ${
          notification.type === 'success' ? 'bg-green-100 text-green-800' :
          notification.type === 'error' ? 'bg-red-100 text-red-800' :
          'bg-yellow-100 text-yellow-800'
        }`}>
          <span>{notification.message}</span>
          <button onClick={() => setNotification(null)} className="ml-4">✕</button>
        </div>
      )}

      {/* Controls Bar */}
      <div className="bg-white rounded-lg shadow mb-6 p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4">
            {/* Category Filter */}
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="all">All Categories</option>
              {Object.keys(categories).map(cat => (
                <option key={cat} value={cat}>
                  {cat.charAt(0).toUpperCase() + cat.slice(1)} ({categories[cat].length})
                </option>
              ))}
            </select>

            {/* Batch Operations */}
            <select
              value={batchOperation.operation}
              onChange={(e) => setBatchOperation({ ...batchOperation, operation: e.target.value })}
              className="px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Batch Operation...</option>
              <option value="start">Start Selected</option>
              <option value="stop">Stop Selected</option>
              <option value="restart">Restart Selected</option>
            </select>
            
            <button
              onClick={executeBatchOperation}
              disabled={loading || !batchOperation.operation || batchOperation.services.length === 0}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Execute Batch ({batchOperation.services.length})
            </button>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={() => { setShowHistory(!showHistory); if (!showHistory) fetchHistory(); }}
              className="p-2 text-gray-600 hover:text-gray-900"
              title="View History"
            >
              <History className="w-5 h-5" />
            </button>
            <button
              onClick={fetchServiceStatus}
              disabled={loading}
              className="p-2 text-gray-600 hover:text-gray-900 disabled:opacity-50"
              title="Refresh"
            >
              <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </div>

      {/* Services Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {getFilteredServices().map(([serviceName, serviceInfo]) => (
          <div key={serviceName} className="bg-white rounded-lg shadow hover:shadow-lg transition-shadow">
            <div className="p-4">
              {/* Service Header */}
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center">
                  <input
                    type="checkbox"
                    checked={batchOperation.services.includes(serviceName)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setBatchOperation({
                          ...batchOperation,
                          services: [...batchOperation.services, serviceName]
                        });
                      } else {
                        setBatchOperation({
                          ...batchOperation,
                          services: batchOperation.services.filter(s => s !== serviceName)
                        });
                      }
                    }}
                    className="mr-3 mt-1"
                  />
                  <div>
                    <h3 className="font-semibold text-gray-900">{serviceName}</h3>
                    <p className="text-sm text-gray-500">{serviceInfo.description}</p>
                  </div>
                </div>
                {getStatusIcon(serviceInfo.status)}
              </div>

              {/* Status Badge */}
              <div className="mb-3">
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(serviceInfo.status)}`}>
                  {serviceInfo.status}
                </span>
                <span className="ml-2 text-xs text-gray-500">
                  {serviceInfo.category}
                </span>
              </div>

              {/* Dependencies */}
              {serviceInfo.dependencies && serviceInfo.dependencies.length > 0 && (
                <div className="mb-3 text-xs text-gray-500">
                  Dependencies: {serviceInfo.dependencies.join(', ')}
                </div>
              )}

              {/* Control Buttons */}
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => controlService(serviceName, 'start')}
                  disabled={loading || serviceInfo.status === 'running'}
                  className="flex-1 px-3 py-1 bg-green-600 text-white text-sm rounded hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                  title="Start Service"
                >
                  <Play className="w-4 h-4 mr-1" />
                  Start
                </button>
                
                <button
                  onClick={() => controlService(serviceName, 'stop')}
                  disabled={loading || serviceInfo.status === 'stopped'}
                  className="flex-1 px-3 py-1 bg-red-600 text-white text-sm rounded hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                  title="Stop Service"
                >
                  <Square className="w-4 h-4 mr-1" />
                  Stop
                </button>
                
                <button
                  onClick={() => controlService(serviceName, 'restart')}
                  disabled={loading}
                  className="flex-1 px-3 py-1 bg-yellow-600 text-white text-sm rounded hover:bg-yellow-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                  title="Restart Service"
                >
                  <RefreshCw className="w-4 h-4 mr-1" />
                  Restart
                </button>
                
                <button
                  onClick={() => { setSelectedService(serviceName); setShowConfig(true); }}
                  className="p-1 text-gray-600 hover:text-gray-900"
                  title="Configure"
                >
                  <Settings className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Operation History Modal */}
      {showHistory && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-4xl w-full max-h-[80vh] overflow-y-auto">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-xl font-bold">Operation History</h2>
              <button onClick={() => setShowHistory(false)} className="text-gray-500 hover:text-gray-700">
                ✕
              </button>
            </div>
            
            <div className="space-y-2">
              {operationHistory.slice(0, 50).map((entry, idx) => (
                <div key={idx} className="border-b pb-2">
                  <div className="flex justify-between">
                    <span className="font-medium">{entry.service}</span>
                    <span className="text-sm text-gray-500">{new Date(entry.timestamp).toLocaleString()}</span>
                  </div>
                  <div className="flex items-center space-x-2 text-sm">
                    <span className="font-medium">{entry.operation}</span>
                    <span className={entry.result.success ? 'text-green-600' : 'text-red-600'}>
                      {entry.result.success ? '✓ Success' : '✗ Failed'}
                    </span>
                    {entry.result.message && <span className="text-gray-600">- {entry.result.message}</span>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Configuration Modal */}
      {showConfig && selectedService && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-2xl w-full">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-xl font-bold">Configure {selectedService}</h2>
              <button onClick={() => setShowConfig(false)} className="text-gray-500 hover:text-gray-700">
                ✕
              </button>
            </div>
            
            <div className="space-y-4">
              <p className="text-sm text-gray-600">
                Add environment variables or configuration parameters for this service.
              </p>
              
              <textarea
                className="w-full h-32 p-3 border rounded-lg font-mono text-sm"
                placeholder='{"env": {"KEY": "value"}, "params": {...}}'
                value={JSON.stringify(config[selectedService] || {}, null, 2)}
                onChange={(e) => {
                  try {
                    const parsed = JSON.parse(e.target.value);
                    setConfig({ ...config, [selectedService]: parsed });
                  } catch (err) {
                    // Invalid JSON, just store as-is for now
                  }
                }}
              />
              
              <div className="flex justify-end space-x-2">
                <button
                  onClick={() => setShowConfig(false)}
                  className="px-4 py-2 border rounded-lg hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  onClick={() => {
                    showNotification(`Configuration saved for ${selectedService}`, 'success');
                    setShowConfig(false);
                  }}
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Save Configuration
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ServiceManager;
