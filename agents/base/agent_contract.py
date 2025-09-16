#!/usr/bin/env python3
"""
Standardized Agent Contract Interface for Robust Inter-Agent Communication

This module defines the standardized request/response envelope format for all agents
in the Bittensor PythonSubTensor system, ensuring robust handoffs and consistent
communication patterns across the 21+ agent ecosystem.
"""

import uuid
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Literal, Union
from dataclasses import dataclass, asdict
from enum import Enum
import json
import logging

logger = logging.getLogger(__name__)

class AgentStatus(Enum):
    """Standard agent response status codes."""
    OK = "ok"
    ERROR = "error"
    PARTIAL = "partial"
    TIMEOUT = "timeout"
    RETRY = "retry"

class ArtifactType(Enum):
    """Standard artifact types for agent outputs."""
    CSV = "csv"
    JSON = "json"
    IMAGE = "image"
    TEXT = "text"
    DATAFRAME = "dataframe"
    CHART = "chart"
    REPORT = "report"
    STRATEGY = "strategy"
    ALLOCATION = "allocation"

@dataclass
class AgentArtifact:
    """Standardized artifact structure for agent outputs."""
    type: str  # ArtifactType
    uri: str
    name: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    size_bytes: Optional[int] = None
    created_at: Optional[str] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()

@dataclass
class AgentInsight:
    """Standardized insight structure for agent analysis."""
    title: str
    body: str
    severity: Literal["info", "warning", "critical"] = "info"
    confidence: Optional[float] = None  # 0.0 to 1.0
    tags: Optional[List[str]] = None
    timestamp: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()
        if self.tags is None:
            self.tags = []

@dataclass
class AgentMetrics:
    """Standardized metrics structure for agent performance tracking."""
    latency_ms: int
    calls_taostats: int = 0
    calls_btcli: int = 0
    calls_database: int = 0
    memory_mb: Optional[float] = None
    cpu_percent: Optional[float] = None
    cache_hits: int = 0
    cache_misses: int = 0
    errors_count: int = 0
    retries_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary for JSON serialization."""
        return asdict(self)

@dataclass
class NextAction:
    """Suggested next action for agent handoffs."""
    agent: str
    intent: str
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    inputs: Optional[Dict[str, Any]] = None
    context_ref: Optional[str] = None
    delay_seconds: int = 0
    
    def __post_init__(self):
        if self.inputs is None:
            self.inputs = {}

@dataclass
class AgentRequest:
    """Standardized agent request envelope."""
    request_id: str
    actor: str
    intent: str
    inputs: Dict[str, Any]
    context_ref: Optional[str] = None
    ttl_s: int = 600
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    created_at: Optional[str] = None
    parent_request_id: Optional[str] = None
    workflow_id: Optional[str] = None
    
    def __post_init__(self):
        if not self.request_id:
            self.request_id = str(uuid.uuid4())
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
    
    @property
    def is_expired(self) -> bool:
        """Check if request has exceeded TTL."""
        if not self.created_at:
            return False
        
        created = datetime.fromisoformat(self.created_at)
        expiry = created + timedelta(seconds=self.ttl_s)
        return datetime.now() > expiry
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert request to dictionary for JSON serialization."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AgentRequest':
        """Create request from dictionary."""
        return cls(**data)

@dataclass
class AgentResponse:
    """Standardized agent response envelope."""
    request_id: str
    status: str  # AgentStatus
    artifacts: List[AgentArtifact]
    insights: List[AgentInsight]
    metrics: AgentMetrics
    next_suggested: List[NextAction]
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    completed_at: Optional[str] = None
    processing_time_ms: Optional[int] = None
    
    def __post_init__(self):
        if self.completed_at is None:
            self.completed_at = datetime.now().isoformat()
        
        # Ensure lists are initialized
        if not isinstance(self.artifacts, list):
            self.artifacts = []
        if not isinstance(self.insights, list):
            self.insights = []
        if not isinstance(self.next_suggested, list):
            self.next_suggested = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary for JSON serialization."""
        return {
            "request_id": self.request_id,
            "status": self.status,
            "artifacts": [asdict(artifact) for artifact in self.artifacts],
            "insights": [asdict(insight) for insight in self.insights],
            "metrics": self.metrics.to_dict(),
            "next_suggested": [asdict(action) for action in self.next_suggested],
            "error_message": self.error_message,
            "error_code": self.error_code,
            "completed_at": self.completed_at,
            "processing_time_ms": self.processing_time_ms
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AgentResponse':
        """Create response from dictionary."""
        # Convert nested structures
        artifacts = [AgentArtifact(**artifact) for artifact in data.get('artifacts', [])]
        insights = [AgentInsight(**insight) for insight in data.get('insights', [])]
        metrics = AgentMetrics(**data.get('metrics', {}))
        next_suggested = [NextAction(**action) for action in data.get('next_suggested', [])]
        
        return cls(
            request_id=data['request_id'],
            status=data['status'],
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_suggested,
            error_message=data.get('error_message'),
            error_code=data.get('error_code'),
            completed_at=data.get('completed_at'),
            processing_time_ms=data.get('processing_time_ms')
        )

class AgentContractValidator:
    """Validator for agent contract compliance."""
    
    @staticmethod
    def validate_request(request: AgentRequest) -> tuple[bool, Optional[str]]:
        """Validate agent request format and content."""
        try:
            # Required fields
            if not request.request_id:
                return False, "Missing request_id"
            if not request.actor:
                return False, "Missing actor"
            if not request.intent:
                return False, "Missing intent"
            if not isinstance(request.inputs, dict):
                return False, "inputs must be a dictionary"
            
            # TTL validation
            if request.ttl_s <= 0:
                return False, "ttl_s must be positive"
            
            # Check expiry
            if request.is_expired:
                return False, f"Request expired (TTL: {request.ttl_s}s)"
            
            return True, None
            
        except Exception as e:
            return False, f"Validation error: {str(e)}"
    
    @staticmethod
    def validate_response(response: AgentResponse) -> tuple[bool, Optional[str]]:
        """Validate agent response format and content."""
        try:
            # Required fields
            if not response.request_id:
                return False, "Missing request_id"
            if response.status not in [s.value for s in AgentStatus]:
                return False, f"Invalid status: {response.status}"
            
            # Validate artifacts
            for artifact in response.artifacts:
                if not artifact.type or not artifact.uri:
                    return False, "Artifact missing type or uri"
            
            # Validate insights
            for insight in response.insights:
                if not insight.title or not insight.body:
                    return False, "Insight missing title or body"
            
            # Validate metrics
            if not isinstance(response.metrics.latency_ms, int) or response.metrics.latency_ms < 0:
                return False, "Invalid latency_ms in metrics"
            
            return True, None
            
        except Exception as e:
            return False, f"Validation error: {str(e)}"

class AgentContractManager:
    """Manager for agent contract operations and tracking."""
    
    def __init__(self):
        self.active_requests: Dict[str, AgentRequest] = {}
        self.completed_responses: Dict[str, AgentResponse] = {}
        self.handoff_metrics: Dict[str, Dict[str, Any]] = {}
    
    def register_request(self, request: AgentRequest) -> bool:
        """Register a new agent request."""
        is_valid, error = AgentContractValidator.validate_request(request)
        if not is_valid:
            logger.error(f"Invalid request {request.request_id}: {error}")
            return False
        
        self.active_requests[request.request_id] = request
        logger.info(f"Registered request {request.request_id} for {request.actor}")
        return True
    
    def complete_request(self, response: AgentResponse) -> bool:
        """Complete an agent request with response."""
        is_valid, error = AgentContractValidator.validate_response(response)
        if not is_valid:
            logger.error(f"Invalid response {response.request_id}: {error}")
            return False
        
        # Move from active to completed
        if response.request_id in self.active_requests:
            del self.active_requests[response.request_id]
        
        self.completed_responses[response.request_id] = response
        
        # Track handoff metrics
        self._update_handoff_metrics(response)
        
        logger.info(f"Completed request {response.request_id} with status {response.status}")
        return True
    
    def get_active_requests(self, actor: Optional[str] = None) -> List[AgentRequest]:
        """Get active requests, optionally filtered by actor."""
        requests = list(self.active_requests.values())
        if actor:
            requests = [r for r in requests if r.actor == actor]
        return requests
    
    def get_expired_requests(self) -> List[AgentRequest]:
        """Get all expired requests."""
        return [r for r in self.active_requests.values() if r.is_expired]
    
    def cleanup_expired_requests(self) -> int:
        """Remove expired requests and return count."""
        expired = self.get_expired_requests()
        for request in expired:
            del self.active_requests[request.request_id]
            logger.warning(f"Cleaned up expired request {request.request_id}")
        return len(expired)
    
    def _update_handoff_metrics(self, response: AgentResponse):
        """Update handoff metrics for tracking."""
        request = self.active_requests.get(response.request_id)
        if not request:
            return
        
        actor = request.actor
        if actor not in self.handoff_metrics:
            self.handoff_metrics[actor] = {
                "total_requests": 0,
                "successful_requests": 0,
                "failed_requests": 0,
                "avg_latency_ms": 0,
                "total_latency_ms": 0
            }
        
        metrics = self.handoff_metrics[actor]
        metrics["total_requests"] += 1
        
        if response.status == AgentStatus.OK.value:
            metrics["successful_requests"] += 1
        else:
            metrics["failed_requests"] += 1
        
        # Update latency tracking
        metrics["total_latency_ms"] += response.metrics.latency_ms
        metrics["avg_latency_ms"] = metrics["total_latency_ms"] / metrics["total_requests"]
    
    def get_handoff_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get handoff metrics for all actors."""
        return self.handoff_metrics.copy()

# Global contract manager instance
contract_manager = AgentContractManager()

def create_agent_request(
    actor: str,
    intent: str,
    inputs: Dict[str, Any],
    context_ref: Optional[str] = None,
    ttl_s: int = 600,
    priority: Literal["low", "medium", "high", "critical"] = "medium",
    parent_request_id: Optional[str] = None,
    workflow_id: Optional[str] = None
) -> AgentRequest:
    """Helper function to create standardized agent requests."""
    return AgentRequest(
        request_id=str(uuid.uuid4()),
        actor=actor,
        intent=intent,
        inputs=inputs,
        context_ref=context_ref,
        ttl_s=ttl_s,
        priority=priority,
        parent_request_id=parent_request_id,
        workflow_id=workflow_id
    )

def create_agent_response(
    request_id: str,
    status: AgentStatus,
    latency_ms: int,
    artifacts: Optional[List[AgentArtifact]] = None,
    insights: Optional[List[AgentInsight]] = None,
    next_suggested: Optional[List[NextAction]] = None,
    error_message: Optional[str] = None,
    error_code: Optional[str] = None,
    **metric_kwargs
) -> AgentResponse:
    """Helper function to create standardized agent responses."""
    return AgentResponse(
        request_id=request_id,
        status=status.value,
        artifacts=artifacts or [],
        insights=insights or [],
        metrics=AgentMetrics(latency_ms=latency_ms, **metric_kwargs),
        next_suggested=next_suggested or [],
        error_message=error_message,
        error_code=error_code
    )

# Example usage and testing
if __name__ == "__main__":
    # Example request
    request = create_agent_request(
        actor="strategy_agent",
        intent="propose_allocations",
        inputs={"subnets": [1, 11, 18], "risk_level": "medium"},
        context_ref="state://run/abc123",
        ttl_s=600
    )
    
    print("Example Request:")
    print(json.dumps(request.to_dict(), indent=2))
    
    # Example response
    artifacts = [
        AgentArtifact(
            type=ArtifactType.CSV.value,
            uri="file://data/allocations_2024.csv",
            name="Proposed Allocations",
            description="Optimized subnet allocations based on momentum analysis"
        )
    ]
    
    insights = [
        AgentInsight(
            title="Momentum Spike Detected",
            body="Subnet 83 showing +63%/h momentum - consider increased allocation",
            severity="warning",
            confidence=0.87,
            tags=["momentum", "subnet_83", "allocation"]
        )
    ]
    
    next_actions = [
        NextAction(
            agent="decision_agent",
            intent="simulate",
            priority="high",
            inputs={"allocation_file": "file://data/allocations_2024.csv"}
        )
    ]
    
    response = create_agent_response(
        request_id=request.request_id,
        status=AgentStatus.OK,
        latency_ms=532,
        artifacts=artifacts,
        insights=insights,
        next_suggested=next_actions,
        calls_taostats=5,
        calls_btcli=2,
        cache_hits=3
    )
    
    print("\nExample Response:")
    print(json.dumps(response.to_dict(), indent=2))
    
    # Test validation
    is_valid, error = AgentContractValidator.validate_request(request)
    print(f"\nRequest validation: {is_valid}, Error: {error}")
    
    is_valid, error = AgentContractValidator.validate_response(response)
    print(f"Response validation: {is_valid}, Error: {error}")
