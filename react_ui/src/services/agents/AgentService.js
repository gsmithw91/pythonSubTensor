/**
 * Agent Service - Frontend Agent Integration
 * Mirrors the backend agent architecture for unified agent management
 */

import { getBackendBase } from '../../utils/backendBase';
import orchestratorApi from '../orchestratorApi';

class AgentService {
  constructor(agentName, capabilities = []) {
    this.agentName = agentName;
    this.capabilities = capabilities;
    this.baseUrl = `/api/agents/${agentName}`;
    this.orchestratorUrl = '/api/orchestrator';
    this.status = 'unknown';
    this.lastExecution = null;
    this.executionHistory = [];
    this.metrics = {
      totalExecutions: 0,
      successfulExecutions: 0,
      failedExecutions: 0,
      avgExecutionTime: 0
    };
  }

  /**
   * Execute a command on this agent
   */
  async executeCommand(command, params = {}, workflowContext = null) {
    const startTime = Date.now();
    
    try {
      const requestData = {
        agent_name: this.agentName,
        command,
        params,
        workflow_context: workflowContext || this.getWorkflowContext()
      };

      const response = await this.makeRequest('POST', `${this.orchestratorUrl}/execute`, requestData);
      const executionTime = Date.now() - startTime;

      // Update metrics
      this.metrics.totalExecutions++;
      this.metrics.successfulExecutions++;
      this.updateAvgExecutionTime(executionTime);

      // Store execution record
      const execution = {
        command,
        params,
        timestamp: Date.now(),
        executionTime,
        success: true,
        result: response.data
      };

      this.executionHistory.push(execution);
      this.lastExecution = execution;
      this.status = 'active';

      return {
        success: true,
        agent: this.agentName,
        command,
        executionTime,
        data: response.data
      };

    } catch (error) {
      const executionTime = Date.now() - startTime;
      
      // Update metrics
      this.metrics.totalExecutions++;
      this.metrics.failedExecutions++;
      this.updateAvgExecutionTime(executionTime);

      // Store execution record
      const execution = {
        command,
        params,
        timestamp: Date.now(),
        executionTime,
        success: false,
        error: error.message
      };

      this.executionHistory.push(execution);
      this.lastExecution = execution;
      this.status = 'error';

      console.error(`Agent ${this.agentName} command ${command} failed:`, error);
      
      return {
        success: false,
        agent: this.agentName,
        command,
        executionTime,
        error: error.message
      };
    }
  }

  /**
   * Get agent capabilities
   */
  async getCapabilities() {
    try {
      const response = await this.makeRequest('GET', `${this.orchestratorUrl}/agents/${this.agentName}/capabilities`);
      return {
        success: true,
        capabilities: response.data?.capabilities || this.capabilities
      };
    } catch (error) {
      console.warn(`Failed to fetch capabilities for ${this.agentName}, using cached:`, error);
      return {
        success: false,
        capabilities: this.capabilities,
        error: error.message
      };
    }
  }

  /**
   * Check agent health
   */
  async healthCheck() {
    try {
      const response = await this.makeRequest('GET', `${this.orchestratorUrl}/agents/${this.agentName}/health`);
      
      this.status = response.data?.status || 'unknown';
      
      return {
        success: true,
        status: this.status,
        details: response.data?.details || {}
      };
    } catch (error) {
      this.status = 'error';
      return {
        success: false,
        status: this.status,
        error: error.message
      };
    }
  }

  /**
   * Get agent status and metrics
   */
  getStatus() {
    return {
      agentName: this.agentName,
      status: this.status,
      capabilities: this.capabilities,
      lastExecution: this.lastExecution,
      metrics: { ...this.metrics },
      executionHistory: this.executionHistory.slice(-10) // Last 10 executions
    };
  }

  /**
   * Get workflow context for agent execution
   */
  getWorkflowContext() {
    return {
      agent_name: this.agentName,
      timestamp: Date.now(),
      session_id: this.generateSessionId(),
      capabilities: this.capabilities
    };
  }

  /**
   * Execute workflow step
   */
  async executeWorkflowStep(workflowId, stepName, stepParams = {}) {
    const workflowContext = {
      workflow_id: workflowId,
      step_name: stepName,
      agent_name: this.agentName,
      timestamp: Date.now()
    };

    return await this.executeCommand(stepName, stepParams, workflowContext);
  }

  /**
   * Get execution history with filtering
   */
  getExecutionHistory(limit = 50, filter = {}) {
    let history = [...this.executionHistory];

    // Apply filters
    if (filter.command) {
      history = history.filter(exec => exec.command === filter.command);
    }
    if (filter.success !== undefined) {
      history = history.filter(exec => exec.success === filter.success);
    }
    if (filter.since) {
      history = history.filter(exec => exec.timestamp >= filter.since);
    }

    // Sort by timestamp (newest first) and limit
    return history
      .sort((a, b) => b.timestamp - a.timestamp)
      .slice(0, limit);
  }

  /**
   * Clear execution history
   */
  clearHistory() {
    this.executionHistory = [];
    this.lastExecution = null;
  }

  /**
   * Update average execution time
   */
  updateAvgExecutionTime(newTime) {
    const total = this.metrics.totalExecutions;
    if (total === 1) {
      this.metrics.avgExecutionTime = newTime;
    } else {
      this.metrics.avgExecutionTime = (
        (this.metrics.avgExecutionTime * (total - 1) + newTime) / total
      );
    }
  }

  /**
   * Generate session ID for tracking
   */
  generateSessionId() {
    return `${this.agentName}_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  /**
   * Make HTTP request with error handling
   */
  async makeRequest(method, endpoint, data = null) {
    const url = `${getBackendBase()}${endpoint}`;
    
    const options = {
      method,
      headers: {
        'Content-Type': 'application/json',
      }
    };

    if (data && method !== 'GET') {
      options.body = JSON.stringify(data);
    }

    const response = await fetch(url, options);
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    const result = await response.json();
    return { success: true, data: result };
  }

  /**
   * Reset agent metrics
   */
  resetMetrics() {
    this.metrics = {
      totalExecutions: 0,
      successfulExecutions: 0,
      failedExecutions: 0,
      avgExecutionTime: 0
    };
  }
}

/**
 * Agent Registry - Manages all available agents
 */
class AgentRegistry {
  constructor() {
    this.agents = new Map();
    this.isInitialized = false;
  }

  /**
   * Initialize the agent registry with all available agents
   */
  async initialize() {
    if (this.isInitialized) {
      console.warn('AgentRegistry already initialized');
      return;
    }

    try {
      // Try dynamic discovery from backend
      try {
        const info = await orchestratorApi.getAgentInfo({});
        const agents = info?.agents || info?.data?.agents || info?.registry || info;
        if (agents && typeof agents === 'object') {
          // Support array or object maps
          if (Array.isArray(agents)) {
            agents.forEach((a) => {
              const name = a?.name || a?.agent_name || a?.id;
              if (!name) return;
              const caps = a?.capabilities || a?.tags || [];
              this.registerAgent(name, caps);
            });
          } else {
            Object.entries(agents).forEach(([name, meta]) => {
              const caps = (meta && (meta.capabilities || meta.tags)) || [];
              this.registerAgent(name, caps);
            });
          }
        }
      } catch (e) {
        console.warn('Agent discovery failed, falling back to static registration:', e?.message || e);
      }

      // Ensure core orchestrator is present at minimum
      if (!this.agents.has('orchestrator_agent')) {
        this.registerAgent('orchestrator_agent', [
          'multi_agent_coordination', 'workflow_management', 'state_management'
        ]);
      }

      this.isInitialized = true;
      console.log(`AgentRegistry initialized with ${this.agents.size} agents`);

    } catch (error) {
      console.error('Failed to initialize AgentRegistry:', error);
      throw error;
    }
  }

  /**
   * Register an agent
   */
  registerAgent(agentName, capabilities = []) {
    const agent = new AgentService(agentName, capabilities);
    this.agents.set(agentName, agent);
    console.log(`Registered agent: ${agentName}`);
    return agent;
  }

  /**
   * Get an agent by name
   */
  getAgent(agentName) {
    return this.agents.get(agentName);
  }

  /**
   * Get all agents
   */
  getAllAgents() {
    return Array.from(this.agents.values());
  }

  /**
   * Get agents by capability
   */
  getAgentsByCapability(capability) {
    return Array.from(this.agents.values()).filter(agent =>
      agent.capabilities.includes(capability)
    );
  }

  /**
   * Execute command on specific agent
   */
  async executeAgentCommand(agentName, command, params = {}, workflowContext = null) {
    const agent = this.getAgent(agentName);
    if (!agent) {
      throw new Error(`Agent ${agentName} not found`);
    }

    return await agent.executeCommand(command, params, workflowContext);
  }

  /**
   * Get status of all agents
   */
  async getAllAgentStatus() {
    const statusPromises = Array.from(this.agents.entries()).map(async ([name, agent]) => {
      const health = await agent.healthCheck();
      return {
        name,
        status: agent.getStatus(),
        health
      };
    });

    return await Promise.allSettled(statusPromises);
  }

  /**
   * Get agent registry summary
   */
  getSummary() {
    const agents = Array.from(this.agents.values());
    
    return {
      totalAgents: agents.length,
      agentsByStatus: agents.reduce((acc, agent) => {
        acc[agent.status] = (acc[agent.status] || 0) + 1;
        return acc;
      }, {}),
      totalExecutions: agents.reduce((sum, agent) => sum + agent.metrics.totalExecutions, 0),
      successRate: this.calculateSuccessRate(agents),
      agents: agents.map(agent => ({
        name: agent.agentName,
        status: agent.status,
        capabilities: agent.capabilities,
        metrics: agent.metrics
      }))
    };
  }

  /**
   * Calculate overall success rate
   */
  calculateSuccessRate(agents) {
    const totalExecutions = agents.reduce((sum, agent) => sum + agent.metrics.totalExecutions, 0);
    const successfulExecutions = agents.reduce((sum, agent) => sum + agent.metrics.successfulExecutions, 0);
    
    return totalExecutions > 0 ? (successfulExecutions / totalExecutions) * 100 : 0;
  }
}

// Create singleton instance
const agentRegistry = new AgentRegistry();

export default agentRegistry;
export { AgentService, AgentRegistry };
