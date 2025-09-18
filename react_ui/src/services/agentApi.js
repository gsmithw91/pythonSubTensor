/**
 * Agent Contract API Service
 * 
 * Handles agent contract-based communication with the enhanced backend
 * Provides interface for standardized agent request/response patterns
 */

import apiClient from './apiClient';

class AgentApiService {
  constructor() {
    this.baseEndpoint = '/api/agents';
    this.orchestratorEndpoint = '/api/orchestrator';
  }

  // Agent Contract Communication
  async sendAgentRequest(agentName, intent, inputs, options = {}) {
    const {
      contextRef,
      ttlSeconds = 600,
      priority = 'medium',
      parentRequestId,
      workflowId
    } = options;

    try {
      const requestPayload = {
        actor: agentName,
        intent,
        inputs,
        context_ref: contextRef,
        ttl_s: ttlSeconds,
        priority,
        parent_request_id: parentRequestId,
        workflow_id: workflowId
      };

      const data = await apiClient.post(`${this.baseEndpoint}/request`, requestPayload);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Get agent response by request ID
  async getAgentResponse(requestId) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/response/${requestId}`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Liquidity Agent Specific Methods
  async analyzeLiquidityDistribution(netuid, options = {}) {
    const { numPoints = 200, contextRef } = options;
    
    return this.sendAgentRequest(
      'liquidity_agent',
      'analyze_liquidity_distribution',
      { netuid, num_points: numPoints },
      { contextRef }
    );
  }

  async analyzeLiquidityPositions(netuid, options = {}) {
    const { status = 'open', limit = 50, contextRef } = options;
    
    return this.sendAgentRequest(
      'liquidity_agent',
      'analyze_liquidity_positions',
      { netuid, status, limit },
      { contextRef }
    );
  }

  async performCrossSubnetAnalysis(subnets, options = {}) {
    const { focusSubnet, contextRef } = options;
    
    return this.sendAgentRequest(
      'liquidity_agent',
      'cross_subnet_analysis',
      { subnets, focus_subnet: focusSubnet },
      { contextRef }
    );
  }

  async generateLiquidityReport(netuid, options = {}) {
    const { 
      includePositions = true, 
      includeDistribution = true, 
      contextRef 
    } = options;
    
    return this.sendAgentRequest(
      'liquidity_agent',
      'generate_liquidity_report',
      { 
        netuid, 
        include_positions: includePositions,
        include_distribution: includeDistribution 
      },
      { contextRef }
    );
  }

  // Strategy Agent Methods
  async generateStrategy(inputs, options = {}) {
    const { contextRef, priority = 'high' } = options;
    
    return this.sendAgentRequest(
      'strategy_agent',
      'generate_strategy',
      inputs,
      { contextRef, priority }
    );
  }

  async analyzeRisk(inputs, options = {}) {
    const { contextRef } = options;
    
    return this.sendAgentRequest(
      'risk_agent',
      'analyze_risk',
      inputs,
      { contextRef }
    );
  }

  // Analysis Agent Methods
  async performAnalysis(analysisType, inputs, options = {}) {
    const { contextRef } = options;
    
    return this.sendAgentRequest(
      'analysis_agent',
      'perform_analysis',
      { analysis_type: analysisType, ...inputs },
      { contextRef }
    );
  }

  // Orchestrator Methods
  async startWorkflow(workflowType, inputs, options = {}) {
    const { priority = 'medium' } = options;
    
    try {
      const data = await apiClient.post(`${this.orchestratorEndpoint}/workflow/start`, {
        workflow_type: workflowType,
        inputs,
        priority
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async getWorkflowStatus(workflowId) {
    try {
      const data = await apiClient.get(`${this.orchestratorEndpoint}/workflow/${workflowId}/status`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async getWorkflowResults(workflowId) {
    try {
      const data = await apiClient.get(`${this.orchestratorEndpoint}/workflow/${workflowId}/results`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async cancelWorkflow(workflowId) {
    try {
      const data = await apiClient.post(`${this.orchestratorEndpoint}/workflow/${workflowId}/cancel`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Agent Directory and Status
  async getAvailableAgents() {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/directory`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async getAgentStatus(agentName) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/${agentName}/status`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  async getAgentMetrics(agentName, options = {}) {
    const { timeRange = '1h' } = options;
    
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/${agentName}/metrics`, {
        time_range: timeRange
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Agent Request History
  async getAgentRequestHistory(agentName, options = {}) {
    const { limit = 50, offset = 0, status } = options;
    
    try {
      const params = { limit, offset };
      if (status) params.status = status;
      
      const data = await apiClient.get(`${this.baseEndpoint}/${agentName}/requests`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Handoff Metrics
  async getHandoffMetrics(options = {}) {
    const { timeRange = '1h', agentName } = options;
    
    try {
      const params = { time_range: timeRange };
      if (agentName) params.agent = agentName;
      
      const data = await apiClient.get(`${this.baseEndpoint}/handoff-metrics`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Utility Methods
  formatAgentResponse(response) {
    if (!response || !response.data) return null;
    
    const { data } = response;
    
    return {
      requestId: data.request_id,
      status: data.status,
      artifacts: data.artifacts || [],
      insights: data.insights || [],
      metrics: data.metrics || {},
      nextSuggested: data.next_suggested || [],
      completedAt: data.completed_at,
      processingTime: data.processing_time_ms,
      error: data.error_message,
    };
  }

  createWorkflowContext(workflowId, stepId) {
    return `state://workflow/${workflowId}/step/${stepId}`;
  }

  // Real-time agent updates (placeholder for WebSocket integration)
  subscribeToAgentUpdates(agentName, callback) {
    console.log(`Subscribing to updates for agent: ${agentName}`);
    // Return unsubscribe function
    return () => {
      console.log(`Unsubscribed from updates for agent: ${agentName}`);
    };
  }

  subscribeToWorkflowUpdates(workflowId, callback) {
    console.log(`Subscribing to workflow updates: ${workflowId}`);
    // Return unsubscribe function
    return () => {
      console.log(`Unsubscribed from workflow updates: ${workflowId}`);
    };
  }
}

// Create singleton instance
const agentApi = new AgentApiService();

export default agentApi;
