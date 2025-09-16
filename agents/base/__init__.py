"""
Agent Base Module

Provides standardized agent contract interface and base classes for
robust inter-agent communication in the Bittensor PythonSubTensor system.
"""

from .agent_contract import (
    AgentRequest,
    AgentResponse,
    AgentStatus,
    AgentMetrics,
    AgentArtifact,
    AgentInsight,
    NextAction,
    ArtifactType,
    AgentContractValidator,
    AgentContractManager,
    contract_manager,
    create_agent_request,
    create_agent_response
)

from .base_agent import (
    BaseAgent,
    ContractBasedAgent,
    AgentMetricsTracker
)

__all__ = [
    # Contract classes
    'AgentRequest',
    'AgentResponse', 
    'AgentStatus',
    'AgentMetrics',
    'AgentArtifact',
    'AgentInsight',
    'NextAction',
    'ArtifactType',
    
    # Contract management
    'AgentContractValidator',
    'AgentContractManager',
    'contract_manager',
    
    # Helper functions
    'create_agent_request',
    'create_agent_response',
    
    # Base classes
    'BaseAgent',
    'ContractBasedAgent',
    'AgentMetricsTracker'
]
