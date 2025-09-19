/**
 * Orchestrator API Service
 * Provides a centralized interface for interacting with the enhanced orchestrator backend
 */

import { io } from 'socket.io-client';
import { getBackendBase } from '../utils/backendBase';

const DISABLE_API = String(process.env.REACT_APP_DISABLE_API || '').toLowerCase() === '1' || String(process.env.REACT_APP_DISABLE_API || '').toLowerCase() === 'true';

function mockResponse(endpoint) {
  // Normalize endpoint (strip query)
  const path = endpoint.split('?')[0];
  if (path === '/api/status') {
    return { success: true, orchestrator: { status: 'offline', version: 'mock' } };
  }
  if (path === '/api/metrics/price-snapshot') {
    return { success: true, snapshot: { rows: 0, sample: [], confidence: 0, source: 'mock', timestamp: new Date().toISOString() } };
  }
  if (path === '/api/returns/summary') {
    return { success: true, result: { sections: { top_gainers: [], top_decliners: [], most_volatile: [] }, rows: [] } };
  }
  if (path === '/api/health/checklist') {
    return { success: true, health: { ok: true, summary: 'mock', checks: [], env: {} } };
  }
  if (path === '/api/risk/profiles') {
    return { success: true, profiles: { default: { max_position_size_pct: 20, max_total_exposure_pct: 80, min_cash_reserve_pct: 20, rebalance_threshold_pct: 5, stop_loss_pct: 15, max_daily_trades: 10 } }, active_profile: 'default' };
  }
  if (path === '/api/risk/profiles/activate') {
    return { success: true };
  }
  if (path === '/api/risk/profiles/save') {
    return { success: true };
  }
  if (path.startsWith('/api/alerts')) {
    return { success: true, rows: [] };
  }
  if (path.startsWith('/api/leaderboard')) {
    return { success: true, leaderboard: [] };
  }
  if (path === '/api/subnets/registry') {
    return { success: true, rows: [] };
  }
  if (path.startsWith('/api/backtests')) {
    if (path.includes('/jobs/')) {
      return { success: true, job: { status: 'queued' } };
    }
    return { success: true, rows: [] };
  }
  if (path === '/api/validators/recent') {
    return { success: true, rows: [] };
  }
  if (path === '/api/services/registry') {
    return { success: true, services: {} };
  }
  if (path.includes('/api/services/') && (path.includes('/start') || path.includes('/stop') || path.includes('/restart'))) {
    return { success: true, message: 'Service action completed' };
  }
  // Generic OK
  return { success: true };
}

class OrchestratorAPI {
  constructor(baseUrl = getBackendBase()) {
    this.baseUrl = baseUrl;
    this.socket = null;
    this._socketListenersBound = false;
  }

  // Initialize WebSocket connection for real-time updates
  initializeSocket() {
    try {
      // Reuse existing live socket
      if (this.socket && this.socket.connected) {
        if (!this._socketListenersBound) {
          this._bindSocketListeners();
        }
        return this.socket;
      }

      // Create socket if missing or not connected
      if (!this.socket) {
        console.log('[OrchestratorAPI] Initializing socket connection to:', this.baseUrl);
        this.socket = io(this.baseUrl, {
          transports: ['polling', 'websocket'], // Try polling first for better compatibility
          reconnection: true,
          reconnectionAttempts: 5,
          reconnectionDelay: 1000,
          reconnectionDelayMax: 5000,
          timeout: 60000, // Increased timeout to match backend
          randomizationFactor: 0.5,
          upgrade: true,
          rememberUpgrade: false,
          withCredentials: false,
          autoConnect: true,
        });
      } else if (!this.socket.connected) {
        try { this.socket.connect(); } catch (_) {}
      }

      if (!this._socketListenersBound) {
        this._bindSocketListeners();
      }

      console.log('[OrchestratorAPI] Socket instance ready');
      return this.socket;

    } catch (error) {
      console.error('[OrchestratorAPI] Failed to create socket:', error);
      return null;
    }
  }

  _bindSocketListeners() {
    if (!this.socket || this._socketListenersBound) return;
    this._socketListenersBound = true;
    this.socket.on('connect', () => {
      console.log('[OrchestratorAPI] WebSocket connected successfully');
    });
    this.socket.on('disconnect', (reason) => {
      console.log('[OrchestratorAPI] WebSocket disconnected. Reason:', reason);
    });
    this.socket.on('connect_error', (error) => {
      console.warn('[OrchestratorAPI] Socket connection error (non-fatal):', error?.message || error);
    });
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

    if (DISABLE_API) {
      // Return a fast mock without network for tests/e2e
      return mockResponse(endpoint);
    }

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

  // Health and Metrics (frontend can show per-service status/metrics)
  async getHealth() {
    return this.request('/api/health');
  }

  async getMetrics() {
    return this.request('/api/metrics');
  }

  async getServicesStatus() {
    return this.request('/api/services/status');
  }

  // Enhanced Service Management APIs
  async getServiceRegistry() {
    return this.request('/api/services/registry');
  }

  async getServiceCategories() {
    return this.request('/api/services/categories');
  }

  async getServiceHealthSummary() {
    return this.request('/api/services/health-summary');
  }

  async bulkServiceAction(action, services, category = null) {
    return this.request('/api/services/bulk-action', {
      method: 'POST',
      body: JSON.stringify({ action, services, category }),
    });
  }

  async initializeServices(services = [], force = false) {
    return this.request('/api/services/initialize', {
      method: 'POST',
      body: JSON.stringify({ services, force }),
    });
  }

  // Advanced Service Management
  async getServiceHealth(serviceName) {
    return this.request(`/api/services/manage/health/${serviceName}`);
  }

  async getAllServicesHealth() {
    return this.request('/api/services/manage/health');
  }

  async controlService(serviceName, action) {
    return this.request(`/api/services/manage/control/${serviceName}/${action}`, {
      method: 'POST',
    });
  }

  async getServiceDiagnostics(serviceName) {
    return this.request(`/api/services/manage/diagnostics/${serviceName}`);
  }

  async batchControlServices(services, action) {
    return this.request('/api/services/manage/batch-control', {
      method: 'POST',
      body: JSON.stringify({ services, action }),
    });
  }

  async autoHealServices(services = []) {
    return this.request('/api/services/manage/auto-heal', {
      method: 'POST',
      body: JSON.stringify({ services }),
    });
  }

  // Service Configuration Management
  async getServiceConfig(serviceName, source = 'auto', format = 'json') {
    return this.request(`/api/services/config/${serviceName}?source=${source}&format=${format}`);
  }

  async updateServiceConfig(serviceName, config, target = 'database', updatedBy = 'ui') {
    return this.request(`/api/services/config/${serviceName}`, {
      method: 'POST',
      body: JSON.stringify({ config, target, updated_by: updatedBy }),
    });
  }

  async validateServiceConfig(serviceName, config) {
    return this.request(`/api/services/config/${serviceName}/validate`, {
      method: 'POST',
      body: JSON.stringify({ config }),
    });
  }

  async getServiceConfigHistory(serviceName, limit = 10) {
    return this.request(`/api/services/config/${serviceName}/history?limit=${limit}`);
  }

  async reloadServiceConfig(serviceName) {
    return this.request(`/api/services/config/${serviceName}/reload`, {
      method: 'POST',
    });
  }

  async bulkUpdateConfigs(servicesConfig, target = 'database', updatedBy = 'ui') {
    return this.request('/api/services/config/bulk-update', {
      method: 'POST',
      body: JSON.stringify({ services: servicesConfig, target, updated_by: updatedBy }),
    });
  }

  // Advanced Service Features
  async getServiceTemplates() {
    return this.request('/api/services/advanced/templates');
  }

  async applyServiceTemplate(templateName) {
    return this.request(`/api/services/advanced/templates/${templateName}/apply`, {
      method: 'POST',
    });
  }

  async getServiceDependencyGraph() {
    return this.request('/api/services/advanced/dependencies/graph');
  }

  async getServiceDependencyImpact(serviceName) {
    return this.request(`/api/services/advanced/dependencies/${serviceName}/impact`);
  }

  async getServicePerformanceAnalytics(serviceName = null, hours = 24) {
    const params = new URLSearchParams();
    if (serviceName) params.append('service', serviceName);
    params.append('hours', hours.toString());
    return this.request(`/api/services/advanced/performance?${params}`);
  }

  async recordServicePerformanceMetric(serviceName, metric, value) {
    return this.request(`/api/services/advanced/performance/${serviceName}/record`, {
      method: 'POST',
      body: JSON.stringify({ metric, value }),
    });
  }

  async getServicePresets() {
    return this.request('/api/services/advanced/presets');
  }

  async saveServicePreset(name, description, config, createdBy = 'ui') {
    return this.request('/api/services/advanced/presets', {
      method: 'POST',
      body: JSON.stringify({ name, description, config, created_by: createdBy }),
    });
  }

  async getServiceSchedules() {
    return this.request('/api/services/advanced/automation/schedule');
  }

  async createServiceSchedule(serviceName, action, scheduleType, scheduleConfig) {
    return this.request('/api/services/advanced/automation/schedule', {
      method: 'POST',
      body: JSON.stringify({
        service_name: serviceName,
        action,
        schedule_type: scheduleType,
        schedule_config: scheduleConfig,
      }),
    });
  }

  // Service Log Streaming
  createServiceLogStream(serviceName, onMessage, onError) {
    const eventSource = new EventSource(`${this.baseUrl}/api/services/advanced/logs/${serviceName}/stream`);
    
    eventSource.onmessage = (event) => {
      try {
        const logEntry = JSON.parse(event.data);
        onMessage(logEntry);
      } catch (e) {
        console.error('Failed to parse log entry:', e);
      }
    };
    
    eventSource.onerror = (error) => {
      console.error('Log stream error:', error);
      if (onError) onError(error);
    };
    
    return eventSource;
  }

  // Admin logging controls
  async getLoggingConfig() {
    return this.request('/api/admin/logging/level');
  }

  async setLoggingLevel(level = 'INFO') {
    return this.request('/api/admin/logging/level', {
      method: 'POST',
      body: JSON.stringify({ level }),
    });
  }

  async applyLoggingPreset({ preset = 'quiet', include_discord_debug = false } = {}) {
    return this.request('/api/admin/logging/preset', {
      method: 'POST',
      body: JSON.stringify({ preset, include_discord_debug }),
    });
  }

  async setLoggingFormat(format = 'console') {
    return this.request('/api/admin/logging/format', {
      method: 'POST',
      body: JSON.stringify({ format }),
    });
  }

  async setModuleLevels(levels = {}) {
    return this.request('/api/admin/logging/modules', {
      method: 'POST',
      body: JSON.stringify({ levels }),
    });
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
    
    // Backend route is POST /api/orchestrator/workflow
    const result = await this.request('/api/orchestrator/workflow', {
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
    // Backend route is POST /api/orchestrator/workflow/<id>/step
    return this.request(`/api/orchestrator/workflow/${encodeURIComponent(workflow_id)}/step`, {
      method: 'POST',
      body: JSON.stringify({ step_number })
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

  // Leaderboard & Price Snapshots
  async getLeaderboard({ sort_by = 'sharpe_ratio', top_n = 10 } = {}) {
    const params = new URLSearchParams({ sort_by, top_n: String(top_n) }).toString();
    return this.request(`/api/leaderboard/latest?${params}`);
  }

  async getPriceSnapshot() {
    return this.request('/api/metrics/price-snapshot');
  }

  // Subnet Docs
  async getRecentSubnetDocs(limit = 50) {
    const qs = limit ? `?limit=${encodeURIComponent(limit)}` : '';
    return this.request(`/api/subnets/docs/recent${qs}`);
  }
  async getSubnetDoc(netuid) {
    return this.request(`/api/subnets/docs/${encodeURIComponent(netuid)}`);
  }
  async refreshSubnetDoc(netuid, source_url) {
    return this.request('/api/subnets/docs/refresh', {
      method: 'POST',
      body: JSON.stringify({ netuid, source_url }),
    });
  }
  async discoverSubnetDoc(netuid) {
    return this.request('/api/subnets/docs/discover', {
      method: 'POST',
      body: JSON.stringify({ netuid }),
    });
  }

  // Portfolio snapshot endpoints
  async getPortfolioSnapshots() {
    return this.request('/api/portfolio/snapshots');
  }

  async getLatestPortfolioSnapshot() {
    return this.request('/api/portfolio/snapshot/latest');
  }

  async getPortfolioSnapshotByFilename(filename) {
    return this.request(`/api/portfolio/snapshot/${encodeURIComponent(filename)}`);
  }

  async getLivePortfolioStatus() {
    return this.request('/api/portfolio/live-status');
  }

  // DB-backed portfolio helpers
  async getActivePositions({ wallet_name } = {}) {
    const qs = wallet_name ? `?wallet_name=${encodeURIComponent(wallet_name)}` : '';
    return this.request(`/api/portfolio/positions/active${qs}`);
  }

  async getRecentTrades({ wallet_name, limit } = {}) {
    const params = new URLSearchParams();
    if (wallet_name) params.set('wallet_name', wallet_name);
    if (limit) params.set('limit', String(limit));
    const qs = params.toString();
    return this.request(`/api/portfolio/trades/recent${qs ? `?${qs}` : ''}`);
  }

  async getActivePositionsFresh({ wallet_name } = {}) {
    const qs = wallet_name ? `?wallet_name=${encodeURIComponent(wallet_name)}` : '';
    return this.request(`/api/portfolio/positions/refresh${qs}`);
  }

  async checkSubnetAssets(netuids = []) {
    const params = new URLSearchParams();
    if (Array.isArray(netuids) && netuids.length) {
      params.set('netuids', netuids.join(','));
    }
    const qs = params.toString();
    return this.request(`/api/assets/subnets/check${qs ? `?${qs}` : ''}`);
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

  async getAlertsRouterConfig() {
    return this.request('/api/alerts/router/config');
  }

  async updateAlertsRouterConfig(update) {
    return this.request('/api/alerts/router/config', {
      method: 'POST',
      body: JSON.stringify(update)
    });
  }

  // Alerts Router APIs
  async getRecentAlerts({ limit = 20, source, severity } = {}) {
    const params = new URLSearchParams();
    if (limit) params.set('limit', String(limit));
    if (source) params.set('source', String(source));
    if (severity) params.set('severity', String(severity));
    const qs = params.toString();
    return this.request(`/api/alerts/router/recent${qs ? `?${qs}` : ''}`);
  }

  // Health checklist
  async getHealthChecklist() {
    return this.request('/api/health/checklist');
  }

  // Risk config helpers
  async getRiskConfig() {
    return this.request('/api/risk/config');
  }

  async updateRiskConfig(update) {
    return this.request('/api/risk/config', {
      method: 'POST',
      body: JSON.stringify(update || {}),
    });
  }

  // Rebalancing API methods
  async getRebalanceStatus() {
    return this.request('/api/rebalance/status');
  }

  async generateRebalancePlan(config) {
    return this.request('/api/rebalance/plan', {
      method: 'POST',
      body: JSON.stringify(config),
    });
  }

  async executeRebalancePlan(config) {
    return this.request('/api/rebalance/execute', {
      method: 'POST',
      body: JSON.stringify(config),
    });
  }

  async getRebalanceRules() {
    return this.request('/api/rebalance/rules');
  }

  async setRebalanceRules(rules) {
    return this.request('/api/rebalance/rules', {
      method: 'POST',
      body: JSON.stringify(rules),
    });
  }

  // Alerts CSV export URL helper
  getAlertsExportUrl({ hours = 24, source, severity } = {}) {
    const params = new URLSearchParams();
    if (hours) params.set('hours', String(hours));
    if (source) params.set('source', String(source));
    if (severity) params.set('severity', String(severity));
    const qs = params.toString();
    return `${this.baseUrl}/api/alerts/log/export${qs ? `?${qs}` : ''}`;
  }

  async emitAlert({ source, severity = 'info', message, payload, channels }) {
    return this.request('/api/alerts/emit', {
      method: 'POST',
      body: JSON.stringify({ source, severity, message, payload, channels })
    });
  }

  // -----------------------------
  // Rebalance API methods (REST)
  // -----------------------------
  async getRebalanceStatus() {
    return this.request('/api/rebalance/status');
  }

  async runRebalanceNow({ dry_run = true, snapshot_id = null } = {}) {
    const body = { dry_run };
    if (snapshot_id != null) body.snapshot_id = snapshot_id;
    return this.request('/api/rebalance/run-now', {
      method: 'POST',
      body: JSON.stringify(body)
    });
  }

  async getRebalanceRules() {
    return this.request('/api/rebalance/rules');
    }

  async setRebalanceRules({ wallet_name, snapshot_id = '', drift_threshold_pct = 5.0, min_trade_tao = 0.05, execute_auto = false, dry_run = true }) {
    return this.request('/api/rebalance/rules', {
      method: 'POST',
      body: JSON.stringify({ wallet_name, snapshot_id, drift_threshold_pct, min_trade_tao, execute_auto, dry_run })
    });
  }

  async getRebalanceTargets({ wallet_name, snapshot_id = '' }) {
    const params = new URLSearchParams();
    if (wallet_name) params.set('wallet_name', wallet_name);
    if (snapshot_id != null) params.set('snapshot_id', snapshot_id);
    return this.request(`/api/rebalance/targets?${params.toString()}`);
  }

  async setRebalanceTargets({ wallet_name, snapshot_id = '', targets }) {
    return this.request('/api/rebalance/targets', {
      method: 'POST',
      body: JSON.stringify({ wallet_name, snapshot_id, targets })
    });
  }

  async generateRebalancePlan(config) {
    return this.request('/api/rebalance/plan', {
      method: 'POST',
      body: JSON.stringify(config)
    });
  }

  async executeRebalancePlan({ wallet_name, dry_run = true, plan, performance_analysis, rebalancing_threshold, max_rebalance_amount }) {
    return this.request('/api/rebalance/execute', {
      method: 'POST',
      body: JSON.stringify({
        wallet_name,
        dry_run,
        plan,
        performance_analysis,
        rebalancing_threshold,
        max_rebalance_amount
      })
    });
  }

  async getSavedRebalancePlans({ wallet_name, plan_id, limit = 10 } = {}) {
    const params = new URLSearchParams();
    if (wallet_name) params.set('wallet_name', wallet_name);
    if (plan_id) params.set('plan_id', plan_id);
    if (limit) params.set('limit', limit.toString());
    return this.request(`/api/rebalance/plans?${params.toString()}`);
  }

  async rebalanceChat({ message, wallet_name, conversation_id = 'default' }) {
    return this.request('/api/rebalance/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        wallet_name,
        conversation_id
      })
    });
  }

  // Minute Spike Collector
  async getMinuteSpikeStatus() {
    return this.request('/api/services/minute-spike/status');
  }

  async runMinuteSpikeNow() {
    return this.request('/api/services/minute-spike/run-now', { method: 'POST' });
  }

  // Anomalies
  async getRecentAnomalies({ limit = 20 } = {}) {
    const qs = `?limit=${encodeURIComponent(String(limit))}`;
    return this.request(`/api/anomalies/recent${qs}`);
  }

  async runAnomalyNow() {
    return this.request('/api/services/anomaly/run-now', { method: 'POST' });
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

  // Convenience: Run the Stake-by-Timeframe automation workflow end-to-end
  async runStakeByTimeframe({ amount, timeframe = '24h', res = '5m', top_n = 5, netuids = '', strategy_type = 'balanced', risk_tolerance = 'moderate' } = {}) {
    try {
      // Normalize inputs
      const parseHoursFromTimeframe = (tf) => {
        const t = String(tf || '').trim().toLowerCase();
        const m = t.match(/^(\d+)\s*([hdm])?$/);
        if (!m) return 24;
        const num = parseInt(m[1], 10);
        const unit = (m[2] || 'h');
        if (unit === 'd') return num * 24;
        if (unit === 'm') return Math.max(1, Math.ceil(num / 60));
        return num;
      };
      const parseNetuids = (s) => {
        if (!s) return undefined;
        try {
          return String(s)
            .split(',')
            .map(x => parseInt(String(x).trim(), 10))
            .filter(n => !Number.isNaN(n));
        } catch (_) {
          return undefined;
        }
      };

      const investment_amount = parseFloat(String(amount ?? '0')) || 0;
      const hours_from_end = parseHoursFromTimeframe(timeframe);
      const netuids_list = parseNetuids(netuids);
      const params = {
        // Backfill controls
        hours_from_end,
        res: String(res || '5m'),
        netuids: netuids_list,
        // Strategy generation
        remaining_tao: investment_amount,
        investment_amount,
        strategy_type: String(strategy_type || 'balanced'),
        risk_tolerance: String(risk_tolerance || 'moderate'),
        timeframe: String(timeframe || '24h'),
        top_n: parseInt(String(top_n || 5), 10) || 5,
      };

      const wf = await this.executeWorkflow({
        workflow_name: 'stake_by_timeframe_returns',
        parameters: params,
        output_format: 'json',
        enable_real_time_updates: true,
      });

      if (!wf?.success) {
        return { success: false, error: wf?.error || 'workflow_failed' };
      }

      return {
        success: true,
        message: 'Stake-by-timeframe workflow completed',
        workflow: {
          id: wf.workflow_id,
          state: wf.workflow_state,
          data: wf.data,
        },
      };
    } catch (e) {
      return { success: false, error: e?.message || String(e) };
    }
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

  // -----------------------------
  // Orchestrator Chat helpers
  // -----------------------------
  async startOrchestratorChat() {
    try {
      return await this.request('/api/orchestrator/chat/start', { method: 'POST' });
    } catch (e) {
      // Fallback to GET for environments that block POST here
      try {
        return await this.request('/api/orchestrator/chat/start', { method: 'GET' });
      } catch (e2) {
        throw e2;
      }
    }
  }

  async sendOrchestratorChatMessage({ session_id, message, ...extras }) {
    return this.request('/api/orchestrator/chat/message', {
      method: 'POST',
      body: JSON.stringify({ session_id, message, ...extras })
    });
  }

  async getOrchestratorChatSession(session_id) {
    return this.request(`/api/orchestrator/chat/session/${encodeURIComponent(session_id)}`);
  }

  // Get agent capabilities and status
  async getAgentInfo({ agent_name = null }) {
    const endpoint = agent_name 
      ? `/api/orchestrator/agent/${agent_name}/info`
      : '/api/orchestrator/agents';
    return this.request(endpoint);
  }

  // -----------------------------
  // Agent-specific chat helpers
  // -----------------------------
  async startAgentChat({ agent_name, initial_state = {}, user_id = null } = {}) {
    if (!agent_name) throw new Error('agent_name is required');
    const body = { agent_name, initial_state };
    if (user_id) body.user_id = user_id;
    return this.request('/api/orchestrator/agent/chat/start', {
      method: 'POST',
      body: JSON.stringify(body)
    });
  }

  async sendAgentChatMessage({ session_id, message }) {
    return this.request('/api/orchestrator/agent/chat/message', {
      method: 'POST',
      body: JSON.stringify({ session_id, message })
    });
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

  // Risk profiles API
  async getRiskProfiles() {
    return this.request('/api/risk/profiles');
  }

  async activateRiskProfile(name) {
    return this.request('/api/risk/profiles/activate', {
      method: 'POST',
      body: JSON.stringify({ name })
    });
  }

  async saveRiskProfile({ name, config, make_active = false }) {
    return this.request('/api/risk/profiles/save', {
      method: 'POST',
      body: JSON.stringify({ name, config, make_active })
    });
  }

  async deleteRiskProfile(name) {
    return this.request(`/api/risk/profiles/${encodeURIComponent(name)}`, { method: 'DELETE' });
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
