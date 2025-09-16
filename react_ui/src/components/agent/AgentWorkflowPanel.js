import React, { useState, useEffect } from 'react';
import { 
  Play, 
  Pause, 
  Square, 
  ChevronRight, 
  Clock, 
  CheckCircle, 
  AlertCircle,
  Activity,
  Zap
} from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

const WORKFLOW_TEMPLATES = {
  complete_analysis: {
    name: 'Complete Analysis',
    description: 'End-to-end subnet analysis with data loading',
    steps: ['subnet_data_agent', 'data_loader_agent', 'analysis_agent'],
    icon: Activity,
    category: 'analysis'
  },
  investment_strategy: {
    name: 'Investment Strategy',
    description: 'Generate investment strategies from analysis',
    steps: ['analysis_agent', 'strategy_agent', 'decision_agent'],
    icon: Zap,
    category: 'strategy'
  },
  complete_investment_pipeline: {
    name: 'Complete Investment Pipeline',
    description: 'Full pipeline from data to execution',
    steps: ['subnet_data_agent', 'data_loader_agent', 'analysis_agent', 'strategy_agent', 'decision_agent', 'stake_agent'],
    icon: Play,
    category: 'execution'
  },
  automated_rebalancing: {
    name: 'Automated Rebalancing',
    description: 'Portfolio rebalancing workflow',
    steps: ['stake_agent', 'analysis_agent', 'strategy_agent', 'decision_agent'],
    icon: Activity,
    category: 'execution'
  }
};

const WORKFLOW_STATUS_CONFIG = {
  pending: { color: 'text-gray-600 bg-gray-50', icon: Clock },
  running: { color: 'text-blue-600 bg-blue-50', icon: Play },
  completed: { color: 'text-green-600 bg-green-50', icon: CheckCircle },
  failed: { color: 'text-red-600 bg-red-50', icon: AlertCircle },
  paused: { color: 'text-amber-600 bg-amber-50', icon: Pause }
};

function WorkflowCard({ template, onExecute, disabled = false }) {
  const Icon = template.icon;
  
  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-4 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-3">
          <div className="p-2 bg-indigo-50 rounded-lg">
            <Icon className="h-5 w-5 text-indigo-600" />
          </div>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-gray-900">{template.name}</h3>
            <p className="text-xs text-gray-600 mt-1">{template.description}</p>
            
            {/* Steps */}
            <div className="mt-3 flex items-center space-x-1">
              {template.steps.map((step, index) => (
                <React.Fragment key={step}>
                  <span className="text-xs px-2 py-1 bg-gray-100 rounded text-gray-700">
                    {step.replace('_agent', '').replace('_', ' ')}
                  </span>
                  {index < template.steps.length - 1 && (
                    <ChevronRight className="h-3 w-3 text-gray-400" />
                  )}
                </React.Fragment>
              ))}
            </div>
          </div>
        </div>
        
        <button
          onClick={() => onExecute(template)}
          disabled={disabled}
          className="inline-flex items-center px-3 py-1 border border-transparent text-xs font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Play className="h-3 w-3 mr-1" />
          Execute
        </button>
      </div>
    </div>
  );
}

function WorkflowStatus({ workflow }) {
  const status = workflow.status || 'pending';
  const config = WORKFLOW_STATUS_CONFIG[status] || WORKFLOW_STATUS_CONFIG.pending;
  const StatusIcon = config.icon;
  
  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-4">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center space-x-2">
          <div className={`p-1.5 rounded-lg ${config.color}`}>
            <StatusIcon className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-gray-900">{workflow.name}</h3>
            <span className={`text-xs px-2 py-0.5 rounded-full ${config.color}`}>
              {status}
            </span>
          </div>
        </div>
        
        <div className="text-xs text-gray-500">
          {workflow.created_at && `Started ${new Date(workflow.created_at).toLocaleTimeString()}`}
        </div>
      </div>
      
      {/* Progress */}
      {workflow.progress && (
        <div className="space-y-2">
          <div className="flex justify-between text-xs text-gray-600">
            <span>Progress</span>
            <span>{Math.round(workflow.progress * 100)}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div 
              className="bg-indigo-600 h-2 rounded-full transition-all duration-300"
              style={{ width: `${workflow.progress * 100}%` }}
            />
          </div>
        </div>
      )}
      
      {/* Current Step */}
      {workflow.current_step && (
        <div className="mt-3 text-xs text-gray-600">
          Current: <span className="font-medium">{workflow.current_step}</span>
        </div>
      )}
      
      {/* Error */}
      {workflow.error && (
        <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-xs text-red-700">
          {workflow.error}
        </div>
      )}
    </div>
  );
}

export default function AgentWorkflowPanel() {
  const logger = useComponentLogger('AgentWorkflowPanel');
  const [activeWorkflows, setActiveWorkflows] = useState([]);
  const [loading, setLoading] = useState(false);
  
  // Mock some active workflows for demonstration
  useEffect(() => {
    // In a real implementation, this would fetch from orchestratorApi
    setActiveWorkflows([
      {
        id: 'wf_001',
        name: 'Complete Analysis',
        status: 'running',
        progress: 0.6,
        current_step: 'analysis_agent',
        created_at: new Date(Date.now() - 5 * 60 * 1000).toISOString()
      },
      {
        id: 'wf_002', 
        name: 'Investment Strategy',
        status: 'completed',
        progress: 1.0,
        created_at: new Date(Date.now() - 15 * 60 * 1000).toISOString()
      }
    ]);
  }, []);

  const handleExecuteWorkflow = async (template) => {
    setLoading(true);
    logger.userInteraction('execute_workflow', template.name);
    
    try {
      // Execute workflow via orchestrator API
      const response = await orchestratorApi.executeWorkflow({
        workflow_name: Object.keys(WORKFLOW_TEMPLATES).find(key => 
          WORKFLOW_TEMPLATES[key] === template
        ),
        parameters: {}
      });
      
      if (response?.success) {
        logger.apiResponse('executeWorkflow', true, response);
        // Add to active workflows
        const newWorkflow = {
          id: response.workflow_id || `wf_${Date.now()}`,
          name: template.name,
          status: 'running',
          progress: 0,
          current_step: template.steps[0],
          created_at: new Date().toISOString()
        };
        setActiveWorkflows(prev => [newWorkflow, ...prev]);
      }
    } catch (error) {
      logger.error('Failed to execute workflow', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Agent Workflows</h1>
        <p className="text-sm text-gray-600 mt-1">
          Orchestrate multi-agent operations and monitor execution
        </p>
      </div>

      {/* Active Workflows */}
      {activeWorkflows.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Active Workflows</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {activeWorkflows.map((workflow) => (
              <WorkflowStatus key={workflow.id} workflow={workflow} />
            ))}
          </div>
        </div>
      )}

      {/* Workflow Templates */}
      <div>
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Available Workflows</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Object.values(WORKFLOW_TEMPLATES).map((template) => (
            <WorkflowCard
              key={template.name}
              template={template}
              onExecute={handleExecuteWorkflow}
              disabled={loading}
            />
          ))}
        </div>
      </div>

      {/* Empty State for Active Workflows */}
      {activeWorkflows.length === 0 && (
        <div className="text-center py-8 bg-white rounded-lg border border-slate-200">
          <Activity className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No Active Workflows</h3>
          <p className="text-gray-600">Start a workflow from the templates above to see real-time progress.</p>
        </div>
      )}
    </div>
  );
}
