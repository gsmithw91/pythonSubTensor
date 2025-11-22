/**
 * Service Provider - React Context for Service Management
 * Provides service state and management throughout the application
 */

import React, { createContext, useContext, useEffect, useState } from 'react';
import serviceManager from '../../services/core/ServiceManager';
import agentRegistry from '../../services/agents/AgentService';
import { initializeSocket } from '../../services/realTimeApi';
import useServiceHealth from '../../hooks/useServiceHealth';

const ServiceContext = createContext();

export const useServices = () => {
  const context = useContext(ServiceContext);
  if (!context) {
    throw new Error('useServices must be used within a ServiceProvider');
  }
  return context;
};

export const ServiceProvider = ({ children }) => {
  const [isInitialized, setIsInitialized] = useState(false);
  const [initializationError, setInitializationError] = useState(null);
  const [services, setServices] = useState({});
  const [agents, setAgents] = useState({});

  // Use the service health hook
  const {
    serviceHealth,
    systemMetrics,
    isConnected,
    isLoading: healthLoading,
    error: healthError,
    refreshHealth,
    getServiceStatus,
    isServiceHealthy,
    getUnhealthyServices,
    getSystemHealthSummary
  } = useServiceHealth();

  /**
   * Initialize services and agents
   */
  useEffect(() => {
    const initializeServices = async () => {
      try {
        console.log('Initializing ServiceProvider...');

        // Initialize service manager
        if (!serviceManager.isInitialized) {
          await serviceManager.initialize();
        }

        // Initialize agent registry
        if (!agentRegistry.isInitialized) {
          await agentRegistry.initialize();
        }

        // Get initial service and agent states
        const serviceList = {};
        for (const [name, service] of serviceManager.services) {
          serviceList[name] = {
            name: service.name,
            status: service.status,
            capabilities: service.capabilities,
            metrics: service.metrics,
            lastHealthCheck: service.lastHealthCheck
          };
        }

        const agentList = {};
        for (const [name, agent] of agentRegistry.agents) {
          agentList[name] = {
            name: agent.agentName,
            status: agent.status,
            capabilities: agent.capabilities,
            metrics: agent.metrics
          };
        }

        setServices(serviceList);
        setAgents(agentList);
        setIsInitialized(true);
        
        console.log('ServiceProvider initialized successfully');

      } catch (error) {
        console.error('Failed to initialize ServiceProvider:', error);
        setInitializationError(error.message);
      }
    };

    initializeServices();
  }, []);

  /**
   * Update services when service manager emits events
   */
  useEffect(() => {
    const handleServiceStatusChange = ({ serviceName, status }) => {
      setServices(prev => ({
        ...prev,
        [serviceName]: {
          ...prev[serviceName],
          status
        }
      }));
    };

    const handleServiceRegistered = ({ name, service }) => {
      setServices(prev => ({
        ...prev,
        [name]: {
          name: service.name,
          status: service.status,
          capabilities: service.capabilities,
          metrics: service.metrics
        }
      }));
    };

    // Listen to service manager events
    serviceManager.on('service_status_change', handleServiceStatusChange);
    serviceManager.on('service_registered', handleServiceRegistered);

    // Ensure socket is connected for agent updates
    const socket = initializeSocket();
    // Listen for agent status updates from socket
    const handleAgentUpdate = (evt) => {
      const name = evt?.agent_name || evt?.agent || evt?.name;
      const status = evt?.status || evt?.state || 'unknown';
      if (!name) return;
      setAgents((prev) => ({
        ...prev,
        [name]: {
          ...(prev[name] || { name }),
          name,
          status,
          capabilities: (prev[name]?.capabilities) || [],
          metrics: (prev[name]?.metrics) || {}
        }
      }));
    };
    socket.on('agent_status_update', handleAgentUpdate);

    return () => {
      serviceManager.off('service_status_change', handleServiceStatusChange);
      serviceManager.off('service_registered', handleServiceRegistered);
      try { socket.off('agent_status_update', handleAgentUpdate); } catch (_) {}
    };
  }, []);

  /**
   * Execute service command
   */
  const executeServiceCommand = async (serviceName, command, params = {}) => {
    try {
      return await serviceManager.executeServiceCommand(serviceName, command, params);
    } catch (error) {
      console.error(`Failed to execute ${command} on ${serviceName}:`, error);
      throw error;
    }
  };

  /**
   * Execute agent command
   */
  const executeAgentCommand = async (agentName, command, params = {}, workflowContext = null) => {
    try {
      const result = await agentRegistry.executeAgentCommand(agentName, command, params, workflowContext);
      
      // Update agent status after execution
      const agent = agentRegistry.getAgent(agentName);
      if (agent) {
        setAgents(prev => ({
          ...prev,
          [agentName]: {
            ...prev[agentName],
            status: agent.status,
            metrics: agent.metrics
          }
        }));
      }

      return result;
    } catch (error) {
      console.error(`Failed to execute ${command} on agent ${agentName}:`, error);
      throw error;
    }
  };

  /**
   * Get service by name
   */
  const getService = (serviceName) => {
    return serviceManager.getService(serviceName);
  };

  /**
   * Get agent by name
   */
  const getAgent = (agentName) => {
    return agentRegistry.getAgent(agentName);
  };

  /**
   * Get agents by capability
   */
  const getAgentsByCapability = (capability) => {
    return agentRegistry.getAgentsByCapability(capability);
  };

  /**
   * Get all agent status
   */
  const getAllAgentStatus = async () => {
    try {
      const statusResults = await agentRegistry.getAllAgentStatus();
      return statusResults;
    } catch (error) {
      console.error('Failed to get agent status:', error);
      return [];
    }
  };

  /**
   * Refresh all data
   */
  const refreshAll = async () => {
    try {
      await refreshHealth();
      
      // Update service states
      const updatedServices = {};
      for (const [name, service] of serviceManager.services) {
        updatedServices[name] = {
          name: service.name,
          status: service.status,
          capabilities: service.capabilities,
          metrics: service.metrics,
          lastHealthCheck: service.lastHealthCheck
        };
      }
      setServices(updatedServices);

      // Update agent states
      const agentStatuses = await getAllAgentStatus();
      const updatedAgents = {};
      agentStatuses.forEach(({ value }) => {
        if (value && value.name) {
          updatedAgents[value.name] = value.status;
        }
      });
      setAgents(prev => ({ ...prev, ...updatedAgents }));

    } catch (error) {
      console.error('Failed to refresh all data:', error);
    }
  };

  const contextValue = {
    // Initialization state
    isInitialized,
    initializationError,

    // Service data
    services,
    agents,
    serviceHealth,
    systemMetrics,

    // Connection state
    isConnected,
    healthLoading,
    healthError,

    // Service actions
    executeServiceCommand,
    getService,
    getServiceStatus,
    isServiceHealthy,

    // Agent actions
    executeAgentCommand,
    getAgent,
    getAgentsByCapability,
    getAllAgentStatus,

    // Health monitoring
    refreshHealth,
    getUnhealthyServices,
    getSystemHealthSummary,
    refreshAll,

    // Computed values
    totalServices: Object.keys(services).length,
    totalAgents: Object.keys(agents).length,
    healthySummary: getSystemHealthSummary(),
    
    // Service manager and agent registry instances (for advanced usage)
    serviceManager,
    agentRegistry
  };

  return (
    <ServiceContext.Provider value={contextValue}>
      {children}
    </ServiceContext.Provider>
  );
};

export default ServiceProvider;
