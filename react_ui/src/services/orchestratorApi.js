/**
 * Orchestrator API Service
 * Provides a centralized interface for interacting with the enhanced orchestrator backend
 */

import { io } from 'socket.io-client';
import { getBackendBase } from '../utils/backendBase';

class OrchestratorAPI {
  constructor(baseUrl = getBackendBase()) {
    this.baseUrl = baseUrl;
    this.socket = null;
  }

  // Initialize WebSocket connection for real-time updates
  initializeSocket() {
    try {
      console.log('[OrchestratorAPI] Initializing socket connection to:', this.baseUrl);
      
      this.socket = io(this.baseUrl, {
        transports: ['websocket', 'polling'],
        reconnection: true,
        reconnectionAttempts: 5,
        reconnectionDelay: 1000,
        timeout: 20000,
      });
      
      this.socket.on('connect', () => {
        console.log('[OrchestratorAPI] WebSocket connected successfully');
      });
      
      this.socket.on('disconnect', (reason) => {
        console.log('[OrchestratorAPI] WebSocket disconnected. Reason:', reason);
      });
      
      this.socket.on('connect_error', (error) => {
        console.error('[OrchestratorAPI] Socket connection error:', error);
      });
      
      console.log('[OrchestratorAPI] Socket instance created successfully');
      return this.socket;
      
    } catch (error) {
      console.error('[OrchestratorAPI] Failed to create socket:', error);
      return null;
    }
  }

  // Generic API request handler
  async request(endpoint, options = {}) {
    const requestId = `req_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const url = `${this.baseUrl}${endpoint}`;
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers
      },
      ...options
    };

    console.log(`[OrchestratorAPI] [${requestId}] Starting request:`, {
      endpoint,
      url,
      method: config.method || 'GET',
      hasBody: !!config.body,
      bodyLength: config.body ? config.body.length : 0,
      headers: config.headers
    });

    const startTime = performance.now();

    try {
      console.log(`[OrchestratorAPI] [${requestId}] Sending fetch request to:`, url);
      const response = await fetch(url, config);
      
      const duration = performance.now() - startTime;
      console.log(`[OrchestratorAPI] [${requestId}] Received response:`, {
        status: response.status,
        statusText: response.statusText,
        ok: response.ok,
        duration: `${duration.toFixed(2)}ms`,
        headers: Object.fromEntries(response.headers.entries())
      });
      
      if (!response.ok) {
        const errorText = await response.text();
        console.error(`[OrchestratorAPI] [${requestId}] HTTP Error:`, {
          status: response.status,
          statusText: response.statusText,
          body: errorText
        });
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      console.log(`[OrchestratorAPI] [${requestId}] Parsing JSON response...`);
      const data = await response.json();
      
      console.log(`[OrchestratorAPI] [${requestId}] Request successful:`, {
        success: true,
        dataKeys: Object.keys(data),
        dataSize: JSON.stringify(data).length
      });
      
      return { success: true, ...data };
    } catch (error) {
      const duration = performance.now() - startTime;
      console.error(`[OrchestratorAPI] [${requestId}] Request failed:`, {
        endpoint,
        error: error.message,
        duration: `${duration.toFixed(2)}ms`,
        stack: error.stack
      });
      return { success: false, error: error.message };
    }
  }

  // Enhanced Orchestrator API Methods

  // Get system status and available agents
  async getSystemStatus() {
    console.log('[OrchestratorAPI] getSystemStatus - Requesting system status...');
    const result = await this.request('/api/status');
    console.log('[OrchestratorAPI] getSystemStatus - Result:', result);
    return result;
  }

  // List available workflow templates
  async getWorkflowTemplates() {
    return this.request('/api/orchestrator/templates');
  }

  // Create enhanced workflow with JSON output
  async createWorkflow({ workflow_name, parameters = {}, output_format = 'json', enable_real_time_updates = true }) {
    console.log('[OrchestratorAPI] createWorkflow - Creating workflow:', {
      workflow_name,
      parameters,
      output_format,
      enable_real_time_updates
    });
    
    const result = await this.request('/api/orchestrator/workflow/create', {
      method: 'POST',
      body: JSON.stringify({
        workflow_name,
        parameters,
        output_format,
        enable_real_time_updates
      })
    });
    
    console.log('[OrchestratorAPI] createWorkflow - Result:', result);
    return result;
  }

  // Execute a workflow step
  async executeWorkflowStep({ workflow_id, step_number = null }) {
    return this.request('/api/orchestrator/workflow/execute-step', {
      method: 'POST',
      body: JSON.stringify({
        workflow_id,
        step_number
      })
    });
  }

  // Get workflow status and progress
  async getWorkflowStatus({ workflow_id }) {
    return this.request(`/api/orchestrator/workflow/${workflow_id}/status`);
  }

  // Get active workflows
  async getActiveWorkflows() {
    return this.request('/api/orchestrator/workflows/active');
  }

  // Alerts / Tiers APIs
  async getAlertTiersSnapshot() {
    return this.request('/api/services/alerts/tiers/snapshot');
  }

  async promoteAlertTier({ netuid, tier }) {
    return this.request('/api/services/alerts/tiers/promote', {
      method: 'POST',
      body: JSON.stringify({ netuid, tier })
    });
  }

  async demoteAlertTier({ netuid }) {
    return this.request('/api/services/alerts/tiers/demote', {
      method: 'POST',
      body: JSON.stringify({ netuid })
    });
  }

  async removeAlertTier({ netuid }) {
    return this.request('/api/services/alerts/tiers/remove', {
      method: 'POST',
      body: JSON.stringify({ netuid })
    });
  }

  async getAlertsConfig() {
    return this.request('/api/services/alerts/config');
  }

  async updateAlertsConfig(update) {
    return this.request('/api/services/alerts/config', {
      method: 'POST',
      body: JSON.stringify(update)
    });
  }

  // Minute Spike Collector
  async getMinuteSpikeStatus() {
    return this.request('/api/services/minute-spike/status');
  }

  async runMinuteSpikeNow() {
    return this.request('/api/services/minute-spike/run-now', { method: 'POST' });
  }

  // Stop a running workflow
  async stopWorkflow({ workflow_id }) {
    return this.request('/api/orchestrator/workflow/stop', {
      method: 'POST',
      body: JSON.stringify({ workflow_id })
    });
  }

  // Execute complete workflow (all steps)
  async executeWorkflow({ workflow_name, parameters = {}, output_format = 'json', enable_real_time_updates = true }) {
    console.log('[OrchestratorAPI] executeWorkflow - Starting complete workflow execution:', {
      workflow_name,
      parameters,
      output_format,
      enable_real_time_updates
    });
    
    // First create the workflow
    console.log('[OrchestratorAPI] executeWorkflow - Step 1: Creating workflow...');
    const createResponse = await this.createWorkflow({
      workflow_name,
      parameters,
      output_format,
      enable_real_time_updates
    });

    if (!createResponse.success) {
      console.error('[OrchestratorAPI] executeWorkflow - Workflow creation failed:', createResponse);
      return createResponse;
    }

    console.log('[OrchestratorAPI] executeWorkflow - Workflow created successfully:', createResponse.workflow_id);

    // Execute all steps
    const workflowId = createResponse.workflow_id;
    const template = createResponse.template;
    
    console.log('[OrchestratorAPI] executeWorkflow - Step 2: Executing workflow steps:', {
      workflowId,
      totalSteps: template.steps.length
    });
    
    let currentStep = 1;
    while (currentStep <= template.steps.length) {
      console.log(`[OrchestratorAPI] executeWorkflow - Executing step ${currentStep}/${template.steps.length}`);
      
      const stepResponse = await this.executeWorkflowStep({
        workflow_id: workflowId,
        step_number: currentStep
      });

      console.log(`[OrchestratorAPI] executeWorkflow - Step ${currentStep} result:`, stepResponse);

      if (!stepResponse.success) {
        console.error(`[OrchestratorAPI] executeWorkflow - Step ${currentStep} failed:`, stepResponse);
        return {
          success: false,
          error: `Failed at step ${currentStep}: ${stepResponse.error}`,
          workflow_id: workflowId,
          partial_results: stepResponse.workflow_state
        };
      }

      // Check if workflow completed
      if (stepResponse.workflow_state?.status === 'completed') {
        console.log('[OrchestratorAPI] executeWorkflow - Workflow completed at step:', currentStep);
        return {
          success: true,
          workflow_id: workflowId,
          data: stepResponse.workflow_state.json_output,
          workflow_state: stepResponse.workflow_state
        };
      }

      currentStep++;
    }

    // Get final status
    console.log('[OrchestratorAPI] executeWorkflow - Getting final workflow status...');
    const finalResult = await this.getWorkflowStatus({ workflow_id: workflowId });
    console.log('[OrchestratorAPI] executeWorkflow - Final result:', finalResult);
    return finalResult;
  }

  // Stream workflow progress (WebSocket-based)
  streamWorkflowProgress({ workflow_id, include_logs = true, include_metrics = true }) {
    if (!this.socket) {
      throw new Error('WebSocket not initialized. Call initializeSocket() first.');
    }

    // Create a progress stream handler
    const progressStream = {
      listeners: {},
      
      on(event, callback) {
        if (!this.listeners[event]) {
          this.listeners[event] = [];
        }
        this.listeners[event].push(callback);
      },
      
      emit(event, data) {
        if (this.listeners[event]) {
          this.listeners[event].forEach(callback => callback(data));
        }
      }
    };

    // Request progress streaming
    this.socket.emit('stream_workflow_progress', {
      workflow_id,
      include_logs,
      include_metrics
    });

    // Handle progress updates
    this.socket.on('workflow_progress', (data) => {
      if (data.workflow_id === workflow_id) {
        progressStream.emit('progress', data);
      }
    });

    // Handle errors
    this.socket.on('workflow_error', (error) => {
      if (error.workflow_id === workflow_id) {
        progressStream.emit('error', error);
      }
    });

    return progressStream;
  }

  // Direct agent communication
  async executeAgentCommand({ agent_name, command, parameters = {} }) {
    return this.request('/api/orchestrator/agent/execute', {
      method: 'POST',
      body: JSON.stringify({
        agent_name,
        command,
        parameters
      })
    });
  }

  // Get agent capabilities and status
  async getAgentInfo({ agent_name = null }) {
    const endpoint = agent_name 
      ? `/api/orchestrator/agent/${agent_name}/info`
      : '/api/orchestrator/agents';
    return this.request(endpoint);
  }

  // Format data for frontend consumption
  async formatForFrontend({ data, output_type, include_metadata = true }) {
    return this.request('/api/orchestrator/format', {
      method: 'POST',
      body: JSON.stringify({
        data,
        output_type,
        include_metadata
      })
    });
  }

  // Portfolio-specific API methods

  // Get comprehensive portfolio status
  async getPortfolioStatus({ wallet_name = 'STSCryptoVid' }) {
    return this.executeAgentCommand({
      agent_name: 'stake_agent',
      command: 'get_portfolio_status',
      parameters: { wallet_name }
    });
  }

  // Execute investment strategy
  async executeInvestmentStrategy({ strategy_name, parameters = {} }) {
    return this.executeWorkflow({
      workflow_name: 'investment_pipeline_with_execution',
      parameters: {
        strategy_name,
        ...parameters
      }
    });
  }

  // Returns summary API (REST)
  async getReturnsSummary({ scope = 'staked', timeframe = '1h', res_hint = '1m', top_n = 10, mode = 'gainers', netuids = [], include_series = false, series_points = 20 } = {}) {
    const params = new URLSearchParams();
    if (scope) params.set('scope', scope);
    if (timeframe) params.set('timeframe', timeframe);
    if (res_hint) params.set('res_hint', res_hint);
    if (mode) params.set('mode', mode);
    if (top_n != null) params.set('top_n', String(top_n));
    if (netuids && netuids.length) params.set('netuids', netuids.join(','));
    if (include_series) params.set('include_series', '1');
    if (series_points != null) params.set('series_points', String(series_points));
    return this.request(`/api/returns/summary?${params.toString()}`);
  }

  // Get subnet performance data
  async getSubnetData({ subnet_ids = [], include_tao_data = true }) {
    return this.executeAgentCommand({
      agent_name: 'subnet_data_agent',
      command: 'export_subnet_data',
      parameters: {
        subnet_ids,
        include_tao_data
      }
    });
  }

  // Run portfolio analysis
  async runPortfolioAnalysis({ wallet_name = 'STSCryptoVid', analysis_type = 'comprehensive' }) {
    return this.executeWorkflow({
      workflow_name: 'complete_portfolio_analysis',
      parameters: {
        wallet_name,
        analysis_type
      }
    });
  }

  // Data folder management methods
  async getDataFolderContents() {
    try {
      const response = await fetch(`${this.baseUrl}/api/data/folder-contents`);
      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.error || 'Failed to fetch data folder contents');
      }
      
      return data;
    } catch (error) {
      console.error('Error fetching data folder contents:', error);
      throw error;
    }
  }

  async getFileInfo(filePath) {
    try {
      const encodedPath = encodeURIComponent(filePath);
      const response = await fetch(`${this.baseUrl}/api/data/file-info/${encodedPath}`);
      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.error || 'Failed to fetch file information');
      }
      
      return data;
    } catch (error) {
      console.error('Error fetching file info:', error);
      throw error;
    }
  }

  // Generate charts and a summary from the latest dataset (analysis_ready or combined)
  async generateLatestSummary() {
    try {
      // 1) Get folder contents
      const folder = await this.getDataFolderContents();
      const structure = folder?.data?.folder_structure || {};

      // 2) Collect CSV files with modified timestamps
      const candidates = [];
      Object.entries(structure).forEach(([folderPath, files]) => {
        files.forEach((f) => {
          if (f.extension === 'csv' && (folderPath.includes('analysis_ready') || folderPath.includes('combined') || f.path.startsWith('analysis_ready') || f.path.startsWith('combined'))) {
            candidates.push({ ...f, fullRelPath: f.path });
          }
        });
      });

      if (candidates.length === 0) {
        return { success: false, error: 'No CSV datasets found in analysis_ready or combined' };
      }

      // 3) Choose most recent by modified
      candidates.sort((a, b) => new Date(b.modified) - new Date(a.modified));
      const latest = candidates[0];
      const datasetPath = `data/${latest.fullRelPath}`;

      // 4) Ask analysis_agent to generate comprehensive charts with summary
      const execRes = await this.executeAgentCommand({
        agent_name: 'analysis_agent',
        command: 'create_comprehensive_charts',
        parameters: {
          file_path: datasetPath,
          save_summary: true,
          output_dir: 'data/analysis'
        }
      });

      return execRes;
    } catch (error) {
      console.error('generateLatestSummary failed:', error);
      return { success: false, error: error.message };
    }
  }

  // Load file data using data loader agent
  async loadFileData({ file_path, file_type = null, base_dir = 'data' }) {
    return this.executeAgentCommand({
      agent_name: 'data_loader_agent',
      command: 'load_file_data',
      parameters: {
        file_path,
        file_type,
        base_dir
      }
    });
  }

  // Strategy helpers
  async listStrategies() {
    return this.executeAgentCommand({
      agent_name: 'strategy_agent',
      command: 'list_available_strategies',
      parameters: {}
    });
  }

  async generateStrategy({ strategy_type = 'balanced', investment_amount = 100.0, file_path = null }) {
    const parameters = { strategy_type, investment_amount };
    if (file_path) parameters.file_path = file_path;
    return this.executeAgentCommand({
      agent_name: 'strategy_agent',
      command: 'generate_strategy',
      parameters
    });
  }

  async loadStrategy({ file_path }) {
    return this.executeAgentCommand({
      agent_name: 'strategy_agent',
      command: 'load_strategy',
      parameters: { strategy_file_path: file_path }
    });
  }

  // Cleanup WebSocket connection
  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
  }
}

// Create singleton instance
const orchestratorApi = new OrchestratorAPI(getBackendBase());

export default orchestratorApi;
