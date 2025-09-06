import React, { useState, useEffect } from 'react';
import { 
  Play, 
  Pause, 
  Square, 
  RotateCcw, 
  Clock, 
  CheckCircle, 
  XCircle, 
  Activity,
  ChevronDown,
  ChevronUp,
  Eye,
  PlayCircle,
  Settings
} from 'lucide-react';

const WorkflowManager = ({ orchestratorApi, onWorkflowSelect }) => {
  const [workflows, setWorkflows] = useState([]);
  const [activeWorkflows, setActiveWorkflows] = useState([]);
  const [selectedTemplate, setSelectedTemplate] = useState('');
  const [workflowParams, setWorkflowParams] = useState({});
  const [expandedWorkflow, setExpandedWorkflow] = useState(null);
  const [loading, setLoading] = useState(true);

  // Available workflow templates
  const workflowTemplates = {
    'complete_portfolio_analysis': {
      name: 'Complete Portfolio Analysis',
      description: 'Comprehensive analysis with risk assessment and performance metrics',
      icon: <Activity className="w-4 h-4" />,
      color: 'blue',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        analysis_type: { 
          type: 'select', 
          label: 'Analysis Type', 
          options: ['comprehensive', 'risk_focused', 'performance_only'],
          default: 'comprehensive'
        }
      }
    },
    'investment_pipeline_with_execution': {
      name: 'Investment Pipeline',
      description: 'Full pipeline from analysis to strategy execution',
      icon: <PlayCircle className="w-4 h-4" />,
      color: 'green',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        investment_amount: { type: 'number', label: 'Investment Amount (TAO)', default: 1.0 },
        risk_tolerance: { 
          type: 'select', 
          label: 'Risk Tolerance', 
          options: ['conservative', 'moderate', 'aggressive'],
          default: 'moderate'
        }
      }
    },
    'automated_rebalancing': {
      name: 'Automated Rebalancing',
      description: 'Smart portfolio rebalancing with ML optimization',
      icon: <RotateCcw className="w-4 h-4" />,
      color: 'purple',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        rebalance_threshold: { type: 'number', label: 'Rebalance Threshold (%)', default: 10 },
        max_positions: { type: 'number', label: 'Max Positions', default: 5 }
      }
    },
    'strategy_development': {
      name: 'Strategy Development',
      description: 'Create and backtest investment strategies',
      icon: <Settings className="w-4 h-4" />,
      color: 'orange',
      params: {
        strategy_type: { 
          type: 'select', 
          label: 'Strategy Type', 
          options: ['momentum', 'contrarian', 'balanced', 'custom'],
          default: 'balanced'
        },
        lookback_period: { type: 'number', label: 'Lookback Period (days)', default: 30 }
      }
    }
  };

  useEffect(() => {
    loadActiveWorkflows();
  }, []);

  const loadActiveWorkflows = async () => {
    try {
      const response = await orchestratorApi.getActiveWorkflows();
      if (response.success) {
        setActiveWorkflows(response.workflows || []);
      }
    } catch (error) {
      console.error('Failed to load active workflows:', error);
    } finally {
      setLoading(false);
    }
  };

  const startWorkflow = async () => {
    if (!selectedTemplate) return;

    try {
      const template = workflowTemplates[selectedTemplate];
      const params = {};
      
      // Collect parameter values
      Object.keys(template.params).forEach(key => {
        params[key] = workflowParams[key] || template.params[key].default;
      });

      const response = await orchestratorApi.createWorkflow({
        workflow_name: selectedTemplate,
        parameters: params,
        output_format: 'json',
        enable_real_time_updates: true
      });

      if (response.success) {
        setActiveWorkflows(prev => [...prev, response.workflow]);
        setSelectedTemplate('');
        setWorkflowParams({});
        
        // Execute first step automatically
        if (response.workflow.workflow_id) {
          await orchestratorApi.executeWorkflowStep({
            workflow_id: response.workflow.workflow_id,
            step_number: 1
          });
        }
      }
    } catch (error) {
      console.error('Failed to start workflow:', error);
    }
  };

  const stopWorkflow = async (workflowId) => {
    try {
      await orchestratorApi.stopWorkflow({ workflow_id: workflowId });
      loadActiveWorkflows(); // Refresh the list
    } catch (error) {
      console.error('Failed to stop workflow:', error);
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'running':
        return <Play className="w-4 h-4 text-yellow-500 animate-pulse" />;
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'paused':
        return <Pause className="w-4 h-4 text-blue-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'running':
        return 'border-yellow-200 bg-yellow-50';
      case 'completed':
        return 'border-green-200 bg-green-50';
      case 'failed':
        return 'border-red-200 bg-red-50';
      case 'paused':
        return 'border-blue-200 bg-blue-50';
      default:
        return 'border-gray-200 bg-gray-50';
    }
  };

  const getTemplateColor = (color) => {
    const colors = {
      blue: 'bg-blue-100 text-blue-800 border-blue-200',
      green: 'bg-green-100 text-green-800 border-green-200',
      purple: 'bg-purple-100 text-purple-800 border-purple-200',
      orange: 'bg-orange-100 text-orange-800 border-orange-200'
    };
    return colors[color] || colors.blue;
  };

  return (
    <div className="space-y-6">
      {/* Workflow Creation */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Create New Workflow</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          {Object.entries(workflowTemplates).map(([key, template]) => (
            <div
              key={key}
              className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                selectedTemplate === key 
                  ? getTemplateColor(template.color) 
                  : 'border-gray-200 hover:border-gray-300'
              }`}
              onClick={() => setSelectedTemplate(key)}
            >
              <div className="flex items-center space-x-3 mb-2">
                {template.icon}
                <h4 className="font-medium">{template.name}</h4>
              </div>
              <p className="text-sm text-gray-600">{template.description}</p>
            </div>
          ))}
        </div>

        {/* Parameter Configuration */}
        {selectedTemplate && (
          <div className="border-t pt-4">
            <h4 className="font-medium text-gray-900 mb-3">Configuration</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Object.entries(workflowTemplates[selectedTemplate].params).map(([key, param]) => (
                <div key={key}>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    {param.label}
                  </label>
                  {param.type === 'select' ? (
                    <select
                      value={workflowParams[key] || param.default}
                      onChange={(e) => setWorkflowParams(prev => ({ ...prev, [key]: e.target.value }))}
                      className="w-full p-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500"
                    >
                      {param.options.map(option => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={param.type}
                      value={workflowParams[key] || param.default}
                      onChange={(e) => setWorkflowParams(prev => ({ 
                        ...prev, 
                        [key]: param.type === 'number' ? parseFloat(e.target.value) : e.target.value 
                      }))}
                      className="w-full p-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500"
                    />
                  )}
                </div>
              ))}
            </div>
            <div className="flex justify-end mt-4">
              <button
                onClick={startWorkflow}
                className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                <Play className="w-4 h-4" />
                <span>Start Workflow</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Active Workflows */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Active Workflows</h3>
          <button
            onClick={loadActiveWorkflows}
            className="text-blue-600 hover:text-blue-700"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>

        {loading ? (
          <div className="animate-pulse space-y-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-16 bg-gray-200 rounded-lg"></div>
            ))}
          </div>
        ) : activeWorkflows.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <Activity className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p>No active workflows</p>
            <p className="text-sm">Create a workflow above to get started</p>
          </div>
        ) : (
          <div className="space-y-3">
            {activeWorkflows.map((workflow) => (
              <div
                key={workflow.workflow_id}
                className={`border rounded-lg p-4 transition-all ${getStatusColor(workflow.status)}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    {getStatusIcon(workflow.status)}
                    <div>
                      <h4 className="font-medium text-gray-900">
                        {workflowTemplates[workflow.workflow_name]?.name || workflow.workflow_name}
                      </h4>
                      <p className="text-sm text-gray-600">
                        Step {workflow.current_step}/{workflow.total_steps} • {workflow.progress_percentage}%
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => onWorkflowSelect?.(workflow)}
                      className="p-1 text-blue-600 hover:bg-blue-100 rounded"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                    {workflow.status === 'running' && (
                      <button
                        onClick={() => stopWorkflow(workflow.workflow_id)}
                        className="p-1 text-red-600 hover:bg-red-100 rounded"
                      >
                        <Square className="w-4 h-4" />
                      </button>
                    )}
                    <button
                      onClick={() => setExpandedWorkflow(
                        expandedWorkflow === workflow.workflow_id ? null : workflow.workflow_id
                      )}
                      className="p-1 text-gray-600 hover:bg-gray-100 rounded"
                    >
                      {expandedWorkflow === workflow.workflow_id ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Progress Bar */}
                <div className="mt-3">
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full transition-all duration-300 ${
                        workflow.status === 'completed' 
                          ? 'bg-green-500' 
                          : workflow.status === 'failed'
                          ? 'bg-red-500'
                          : 'bg-blue-500'
                      }`}
                      style={{ width: `${workflow.progress_percentage}%` }}
                    ></div>
                  </div>
                </div>

                {/* Expanded Details */}
                {expandedWorkflow === workflow.workflow_id && (
                  <div className="mt-4 pt-4 border-t border-gray-200 space-y-3">
                    <div>
                      <h5 className="text-sm font-medium text-gray-700 mb-2">Parameters</h5>
                      <div className="bg-gray-50 p-3 rounded text-sm">
                        <pre>{JSON.stringify(workflow.parameters, null, 2)}</pre>
                      </div>
                    </div>
                    
                    {workflow.steps_status && (
                      <div>
                        <h5 className="text-sm font-medium text-gray-700 mb-2">Step Status</h5>
                        <div className="space-y-2">
                          {workflow.steps_status.map((step, index) => (
                            <div key={index} className="flex items-center justify-between text-sm">
                              <span>{step.agent}: {step.action}</span>
                              <div className="flex items-center space-x-1">
                                {getStatusIcon(step.status)}
                                <span className="capitalize">{step.status}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {workflow.execution_metrics && (
                      <div>
                        <h5 className="text-sm font-medium text-gray-700 mb-2">Execution Metrics</h5>
                        <div className="grid grid-cols-2 gap-4 text-sm">
                          <div>
                            <span className="text-gray-600">Start Time:</span>
                            <p>{new Date(workflow.execution_metrics.start_time).toLocaleString()}</p>
                          </div>
                          <div>
                            <span className="text-gray-600">Duration:</span>
                            <p>{workflow.execution_metrics.total_execution_time?.toFixed(1) || 0}s</p>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default WorkflowManager;
