import React, { useState, useEffect } from 'react';
import { 
  File as FileTemplate, 
  Play, 
  Settings, 
  CheckCircle, 
  XCircle, 
  AlertTriangle,
  RefreshCw,
  Download,
  Upload,
  Save,
  Eye,
  EyeOff
} from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

export default function ServiceTemplatesPanel() {
  const logger = useComponentLogger('ServiceTemplatesPanel');
  const [templates, setTemplates] = useState({});
  const [presets, setPresets] = useState([]);
  const [loading, setLoading] = useState(false);
  const [applyingTemplate, setApplyingTemplate] = useState(null);
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [showPresetModal, setShowPresetModal] = useState(false);
  const [presetForm, setPresetForm] = useState({ name: '', description: '', config: {} });
  const [toast, setToast] = useState({ show: false, message: '', type: 'info' });

  const showToast = (message, type = 'info') => {
    setToast({ show: true, message, type });
    setTimeout(() => setToast({ show: false, message: '', type: 'info' }), 3000);
  };

  useEffect(() => {
    fetchTemplatesAndPresets();
  }, []);

  const fetchTemplatesAndPresets = async () => {
    setLoading(true);
    try {
      const [templatesRes, presetsRes] = await Promise.all([
        orchestratorApi.getServiceTemplates(),
        orchestratorApi.getServicePresets()
      ]);

      if (templatesRes?.success) {
        setTemplates(templatesRes.templates);
      }

      if (presetsRes?.success) {
        setPresets(presetsRes.presets);
      }
    } catch (error) {
      logger.error('Failed to fetch templates and presets:', error);
      showToast('Failed to load templates and presets', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleApplyTemplate = async (templateName) => {
    setApplyingTemplate(templateName);
    try {
      const response = await orchestratorApi.applyServiceTemplate(templateName);
      
      if (response?.success) {
        const successCount = Object.values(response.results).filter(r => r.success).length;
        const totalCount = Object.keys(response.results).length;
        
        showToast(`Template applied: ${successCount}/${totalCount} services configured successfully`, 'success');
        
        // Show detailed results
        console.log('Template application results:', response.results);
      } else {
        showToast(`Failed to apply template: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error(`Failed to apply template ${templateName}:`, error);
      showToast('Failed to apply template', 'error');
    } finally {
      setApplyingTemplate(null);
    }
  };

  const handleSavePreset = async () => {
    if (!presetForm.name.trim()) {
      showToast('Preset name is required', 'error');
      return;
    }

    try {
      const response = await orchestratorApi.saveServicePreset(
        presetForm.name,
        presetForm.description,
        presetForm.config,
        'ui'
      );

      if (response?.success) {
        showToast('Preset saved successfully', 'success');
        setShowPresetModal(false);
        setPresetForm({ name: '', description: '', config: {} });
        fetchTemplatesAndPresets();
      } else {
        showToast(`Failed to save preset: ${response?.error || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      logger.error('Failed to save preset:', error);
      showToast('Failed to save preset', 'error');
    }
  };

  const renderTemplateCard = (templateName, template) => (
    <div key={templateName} className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center">
          <FileTemplate className="h-6 w-6 text-blue-500 mr-3" />
          <div>
            <h3 className="text-lg font-medium text-gray-900">{template.name}</h3>
            <p className="text-sm text-gray-600 mt-1">{template.description}</p>
          </div>
        </div>
        <div className="flex space-x-2">
          <button
            onClick={() => setSelectedTemplate(selectedTemplate === templateName ? null : templateName)}
            className="p-2 text-gray-400 hover:text-gray-600"
            title={selectedTemplate === templateName ? 'Hide details' : 'Show details'}
          >
            {selectedTemplate === templateName ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
          <button
            onClick={() => handleApplyTemplate(templateName)}
            disabled={applyingTemplate === templateName}
            className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
          >
            {applyingTemplate === templateName ? (
              <RefreshCw className="h-4 w-4 mr-1 animate-spin" />
            ) : (
              <Play className="h-4 w-4 mr-1" />
            )}
            Apply
          </button>
        </div>
      </div>

      {selectedTemplate === templateName && (
        <div className="mt-4 border-t border-gray-200 pt-4">
          <h4 className="text-sm font-medium text-gray-900 mb-3">Service Configuration:</h4>
          <div className="space-y-3">
            {Object.entries(template.services).map(([serviceName, config]) => (
              <div key={serviceName} className="bg-gray-50 rounded-md p-3">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-medium text-gray-800">{serviceName}</span>
                  <div className={`w-2 h-2 rounded-full ${
                    config.enabled ? 'bg-green-500' : 'bg-red-500'
                  }`} />
                </div>
                <div className="text-xs text-gray-600 space-y-1">
                  {Object.entries(config).filter(([key]) => key !== 'enabled').map(([key, value]) => (
                    <div key={key} className="flex justify-between">
                      <span>{key}:</span>
                      <span className="font-mono">{String(value)}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  const renderPresetCard = (preset, index) => (
    <div key={index} className="bg-white rounded-lg border border-gray-200 p-4">
      <div className="flex items-start justify-between">
        <div>
          <h4 className="text-md font-medium text-gray-900">{preset.name}</h4>
          <p className="text-sm text-gray-600 mt-1">{preset.description}</p>
          <div className="text-xs text-gray-500 mt-2">
            Created by {preset.created_by} on {new Date(preset.created_at).toLocaleDateString()}
          </div>
        </div>
        <button
          onClick={() => {
            setPresetForm({
              name: preset.name,
              description: preset.description,
              config: preset.config
            });
            setShowPresetModal(true);
          }}
          className="text-gray-400 hover:text-gray-600"
        >
          <Eye className="h-4 w-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      {/* Header */}
      <div className="mb-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900 flex items-center">
              <FileTemplate className="h-6 w-6 mr-3 text-blue-500" />
              Service Templates & Presets
            </h1>
            <p className="text-sm text-gray-600 mt-1">
              Manage service configuration templates and custom presets
            </p>
          </div>
          <div className="flex space-x-3">
            <button
              onClick={() => setShowPresetModal(true)}
              className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500"
            >
              <Save className="h-4 w-4 mr-2" />
              Create Preset
            </button>
            <button
              onClick={fetchTemplatesAndPresets}
              disabled={loading}
              className="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-12">
          <RefreshCw className="h-8 w-8 animate-spin text-blue-500" />
          <span className="ml-3 text-gray-600">Loading templates and presets...</span>
        </div>
      )}

      {!loading && (
        <div className="space-y-8">
          {/* Built-in Templates */}
          <div>
            <h2 className="text-xl font-semibold text-gray-900 mb-4">Built-in Templates</h2>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {Object.entries(templates).map(([templateName, template]) =>
                renderTemplateCard(templateName, template)
              )}
            </div>
          </div>

          {/* Custom Presets */}
          <div>
            <h2 className="text-xl font-semibold text-gray-900 mb-4">Custom Presets</h2>
            {presets.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {presets.map((preset, index) => renderPresetCard(preset, index))}
              </div>
            ) : (
              <div className="text-center py-8 bg-gray-50 rounded-lg">
                <FileTemplate className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">No Custom Presets</h3>
                <p className="text-gray-600">Create your first custom preset to get started.</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Create Preset Modal */}
      {showPresetModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[80vh] overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Create Service Preset</h3>
            </div>
            
            <div className="p-6 overflow-y-auto max-h-[60vh]">
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Preset Name
                  </label>
                  <input
                    type="text"
                    value={presetForm.name}
                    onChange={(e) => setPresetForm(prev => ({ ...prev, name: e.target.value }))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Enter preset name..."
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Description
                  </label>
                  <textarea
                    value={presetForm.description}
                    onChange={(e) => setPresetForm(prev => ({ ...prev, description: e.target.value }))}
                    rows={3}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Describe this preset..."
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Configuration (JSON)
                  </label>
                  <textarea
                    value={JSON.stringify(presetForm.config, null, 2)}
                    onChange={(e) => {
                      try {
                        const config = JSON.parse(e.target.value);
                        setPresetForm(prev => ({ ...prev, config }));
                      } catch {
                        // Invalid JSON, don't update
                      }
                    }}
                    rows={10}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono text-sm"
                    placeholder='{"service_name": {"enabled": true, "config_key": "value"}}'
                  />
                </div>
              </div>
            </div>
            
            <div className="px-6 py-4 border-t border-gray-200 flex justify-end space-x-3">
              <button
                onClick={() => {
                  setShowPresetModal(false);
                  setPresetForm({ name: '', description: '', config: {} });
                }}
                className="px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                onClick={handleSavePreset}
                className="px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700"
              >
                Save Preset
              </button>
            </div>
          </div>
        </div>
      )}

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
