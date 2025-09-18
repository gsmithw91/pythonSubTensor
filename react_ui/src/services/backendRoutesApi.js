/**
 * Backend Routes API Service
 * 
 * Comprehensive API client covering all backend routes discovered from the Flask application
 * Ensures complete coverage of all available endpoints
 */

import apiClient from './apiClient';

class BackendRoutesApiService {
  constructor() {
    this.baseEndpoint = '/api';
  }

  // ========================================
  // ORCHESTRATOR ROUTES (24 endpoints)
  // ========================================

  // Workflow Management
  async getWorkflows() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/workflows`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async createWorkflow(workflowData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/orchestrator/workflow`, workflowData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getWorkflowStatus(workflowId) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/workflow/${workflowId}/status`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async executeWorkflowStep(workflowId, stepData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/orchestrator/workflow/${workflowId}/step`, stepData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getWorkflowProgress(workflowId) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/workflow/${workflowId}/progress`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // Agent Management
  async getAgents() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/agents`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getAgentInfo(agentName) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/agent/${agentName}/info`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async executeAgent(agentData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/orchestrator/agent/execute`, agentData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // Chat System
  async startOrchestratorChat(sessionData = {}) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/orchestrator/chat/start`, sessionData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getChatSessions() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/chat/sessions`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async sendChatMessage(messageData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/orchestrator/chat/message`, messageData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getChatSession(sessionId) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/chat/session/${sessionId}`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getChatSessionHistory(sessionId, options = {}) {
    try {
      const { limit = 50, offset = 0 } = options;
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/chat/session/${sessionId}/history`, {
        limit, offset
      });
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getChatSessionMessages(sessionId, options = {}) {
    try {
      const { limit = 50, offset = 0 } = options;
      const data = await apiClient.get(`${this.baseEndpoint}/orchestrator/chat/session/${sessionId}/messages`, {
        limit, offset
      });
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // PORTFOLIO ROUTES (6 endpoints)
  // ========================================

  async getPortfolioRebalanceSuggestions() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/rebalance_suggestions`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getPortfolioSnapshots() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/snapshots`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getLatestPortfolioSnapshot() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/snapshot/latest`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getPortfolioLiveStatus(walletName = null) {
    try {
      const params = walletName ? { wallet_name: walletName } : {};
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/live-status`, params);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getPortfolioSnapshot(filename) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/snapshot/${filename}`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getPortfolioComparison() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/portfolio/comparison`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // ALERTS ROUTES (3 endpoints)
  // ========================================

  async emitAlert(alertData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/alerts/emit`, alertData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getRecentAlerts(options = {}) {
    try {
      const { limit = 50, source, severity } = options;
      const params = { limit };
      if (source) params.source = source;
      if (severity) params.severity = severity;
      
      const data = await apiClient.get(`${this.baseEndpoint}/alerts/router/recent`, params);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getAlertsConfig() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/alerts/router/config`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async updateAlertsConfig(configData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/alerts/router/config`, configData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // DATA ROUTES (10+ endpoints)
  // ========================================

  async getOHLCFolderStatus() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/data/ohlc/folder/status`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async cancelTask(taskId) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/data/tasks/cancel`, { task_id: taskId });
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async cleanupEmptyOHLCFiles(dryRun = true) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/data/ohlc/cleanup/empty`, { dry_run: dryRun });
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // STAKING ROUTES
  // ========================================

  async getStakingData(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/staking`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async executeStakingOperation(operationData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/staking/execute`, operationData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // BACKTESTS ROUTES
  // ========================================

  async getBacktests(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/backtests`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async runBacktest(backtestData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/backtests/run`, backtestData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // TRADING ADVISOR ROUTES
  // ========================================

  async getTradingAdvice(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/trading-advisor`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async generateTradingStrategy(strategyData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/trading-advisor/strategy`, strategyData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // RISK ROUTES
  // ========================================

  async getRiskAnalysis(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/risk`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async calculateRiskMetrics(riskData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/risk/calculate`, riskData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // REBALANCE ROUTES
  // ========================================

  async getRebalanceRules() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/rebalance/rules`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async updateRebalanceRules(rulesData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/rebalance/rules`, rulesData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getRebalanceTargets(snapshotId = null) {
    try {
      const params = snapshotId ? { snapshot_id: snapshotId } : {};
      const data = await apiClient.get(`${this.baseEndpoint}/rebalance/targets`, params);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async updateRebalanceTargets(targetsData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/rebalance/targets`, targetsData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // RETURNS ROUTES
  // ========================================

  async getReturns(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/returns`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getReturnsPreroute(name) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/returns/preroute/${name}`);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // KNOWLEDGE ROUTES
  // ========================================

  async getKnowledge(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/knowledge`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async addKnowledge(knowledgeData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/knowledge`, knowledgeData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // VALIDATORS ROUTES
  // ========================================

  async getValidators(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/validators`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // SUBNET ROUTES
  // ========================================

  async getSubnetData(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/subnets`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getSubnetDocs(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/subnet-docs`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // ADMIN ROUTES
  // ========================================

  async getAdminLogs(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/admin/logs`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getAlertsAdmin(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/alerts-admin`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getDbAdmin(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/db-admin`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // SERVICE MANAGEMENT ROUTES
  // ========================================

  async getServiceConfig(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/service-config`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async updateServiceConfig(configData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/service-config`, configData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  async getServiceManagement(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/service-management`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // STATIC ASSETS ROUTES
  // ========================================

  async getStaticAssets(options = {}) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/static-assets`, options);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // CHAT ROUTE (General)
  // ========================================

  async sendChatMessage(messageData) {
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/chat`, messageData);
      return { success: true, data, timestamp: new Date().toISOString() };
    } catch (error) {
      return { success: false, error: error.message, code: error.code };
    }
  }

  // ========================================
  // UTILITY METHODS
  // ========================================

  // Get all available endpoints
  getAvailableEndpoints() {
    return {
      orchestrator: [
        'workflows', 'workflow', 'workflow/{id}/status', 'workflow/{id}/step',
        'workflow/{id}/progress', 'agents', 'agent/{name}/info', 'agent/execute',
        'chat/start', 'chat/sessions', 'chat/message', 'chat/session/{id}',
        'chat/session/{id}/history', 'chat/session/{id}/messages'
      ],
      portfolio: [
        'rebalance_suggestions', 'snapshots', 'snapshot/latest', 'live-status',
        'snapshot/{filename}', 'comparison'
      ],
      alerts: ['emit', 'router/recent', 'router/config'],
      data: ['ohlc/folder/status', 'tasks/cancel', 'ohlc/cleanup/empty'],
      staking: ['', 'execute'],
      backtests: ['', 'run'],
      trading: ['', 'strategy'],
      risk: ['', 'calculate'],
      rebalance: ['rules', 'targets'],
      returns: ['', 'preroute/{name}'],
      knowledge: [''],
      validators: [''],
      subnets: ['', 'docs'],
      admin: ['logs', 'alerts-admin', 'db-admin'],
      services: ['config', 'management'],
      assets: ['static-assets'],
      general: ['chat']
    };
  }

  // Test endpoint availability
  async testEndpoint(endpoint) {
    try {
      const response = await apiClient.get(endpoint);
      return { available: true, response };
    } catch (error) {
      return { available: false, error: error.message };
    }
  }
}

// Create singleton instance
const backendRoutesApi = new BackendRoutesApiService();

export default backendRoutesApi;
