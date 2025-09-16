#!/usr/bin/env python3
"""
Base Agent Class with Standardized Contract Interface

This module provides the base class that all agents should inherit from to ensure
consistent contract-based communication and robust handoffs across the system.
"""

import time
import logging
import traceback
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Type
from datetime import datetime

from agent_contract import (
    AgentRequest, AgentResponse, AgentStatus, AgentMetrics,
    AgentArtifact, AgentInsight, NextAction,
    create_agent_response, contract_manager
)

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    """
    Base class for all agents with standardized contract interface.
    
    All agents should inherit from this class to ensure consistent
    request/response handling and contract compliance.
    """
    
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.logger = logging.getLogger(f"agent.{agent_name}")
        self.metrics_tracker = AgentMetricsTracker()
        
    @abstractmethod
    def get_supported_intents(self) -> List[str]:
        """Return list of intents this agent can handle."""
        pass
    
    @abstractmethod
    def process_request(self, request: AgentRequest) -> AgentResponse:
        """
        Process an agent request and return standardized response.
        
        This method should be implemented by each agent to handle their
        specific business logic while maintaining contract compliance.
        """
        pass
    
    def handle_request(self, request: AgentRequest) -> AgentResponse:
        """
        Main entry point for handling agent requests with full contract support.
        
        This method wraps the agent's process_request with standardized
        error handling, metrics collection, and contract validation.
        """
        start_time = time.time()
        
        try:
            # Register request with contract manager
            if not contract_manager.register_request(request):
                return self._create_error_response(
                    request.request_id,
                    "Failed to register request",
                    "REGISTRATION_FAILED",
                    int((time.time() - start_time) * 1000)
                )
            
            # Validate request
            if request.is_expired:
                return self._create_error_response(
                    request.request_id,
                    f"Request expired (TTL: {request.ttl_s}s)",
                    "REQUEST_EXPIRED",
                    int((time.time() - start_time) * 1000)
                )
            
            # Check if agent supports the intent
            if request.intent not in self.get_supported_intents():
                return self._create_error_response(
                    request.request_id,
                    f"Unsupported intent: {request.intent}",
                    "UNSUPPORTED_INTENT",
                    int((time.time() - start_time) * 1000)
                )
            
            self.logger.info(f"Processing request {request.request_id} with intent '{request.intent}'")
            
            # Start metrics tracking
            self.metrics_tracker.start_request(request.request_id)
            
            # Process the request
            response = self.process_request(request)
            
            # Ensure response has correct request_id
            response.request_id = request.request_id
            
            # Calculate processing time
            processing_time = int((time.time() - start_time) * 1000)
            response.processing_time_ms = processing_time
            response.metrics.latency_ms = processing_time
            
            # Complete request with contract manager
            contract_manager.complete_request(response)
            
            self.logger.info(f"Completed request {request.request_id} with status {response.status}")
            return response
            
        except Exception as e:
            self.logger.error(f"Error processing request {request.request_id}: {str(e)}")
            self.logger.error(traceback.format_exc())
            
            processing_time = int((time.time() - start_time) * 1000)
            return self._create_error_response(
                request.request_id,
                str(e),
                "PROCESSING_ERROR",
                processing_time
            )
    
    def _create_error_response(
        self,
        request_id: str,
        error_message: str,
        error_code: str,
        latency_ms: int
    ) -> AgentResponse:
        """Create standardized error response."""
        return create_agent_response(
            request_id=request_id,
            status=AgentStatus.ERROR,
            latency_ms=latency_ms,
            error_message=error_message,
            error_code=error_code
        )
    
    def create_artifact(
        self,
        artifact_type: str,
        uri: str,
        name: str,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AgentArtifact:
        """Helper method to create standardized artifacts."""
        return AgentArtifact(
            type=artifact_type,
            uri=uri,
            name=name,
            description=description,
            metadata=metadata
        )
    
    def create_insight(
        self,
        title: str,
        body: str,
        severity: str = "info",
        confidence: Optional[float] = None,
        tags: Optional[List[str]] = None
    ) -> AgentInsight:
        """Helper method to create standardized insights."""
        return AgentInsight(
            title=title,
            body=body,
            severity=severity,
            confidence=confidence,
            tags=tags or []
        )
    
    def suggest_next_action(
        self,
        agent: str,
        intent: str,
        priority: str = "medium",
        inputs: Optional[Dict[str, Any]] = None,
        context_ref: Optional[str] = None,
        delay_seconds: int = 0
    ) -> NextAction:
        """Helper method to create next action suggestions."""
        return NextAction(
            agent=agent,
            intent=intent,
            priority=priority,
            inputs=inputs or {},
            context_ref=context_ref,
            delay_seconds=delay_seconds
        )

class AgentMetricsTracker:
    """Helper class for tracking agent metrics during request processing."""
    
    def __init__(self):
        self.active_requests: Dict[str, Dict[str, Any]] = {}
    
    def start_request(self, request_id: str):
        """Start tracking metrics for a request."""
        self.active_requests[request_id] = {
            "start_time": time.time(),
            "calls_taostats": 0,
            "calls_btcli": 0,
            "calls_database": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "errors_count": 0,
            "retries_count": 0
        }
    
    def increment_metric(self, request_id: str, metric_name: str, count: int = 1):
        """Increment a specific metric for a request."""
        if request_id in self.active_requests:
            self.active_requests[request_id][metric_name] += count
    
    def get_metrics(self, request_id: str) -> AgentMetrics:
        """Get final metrics for a request."""
        if request_id not in self.active_requests:
            return AgentMetrics(latency_ms=0)
        
        metrics_data = self.active_requests[request_id]
        latency_ms = int((time.time() - metrics_data["start_time"]) * 1000)
        
        return AgentMetrics(
            latency_ms=latency_ms,
            calls_taostats=metrics_data["calls_taostats"],
            calls_btcli=metrics_data["calls_btcli"],
            calls_database=metrics_data["calls_database"],
            cache_hits=metrics_data["cache_hits"],
            cache_misses=metrics_data["cache_misses"],
            errors_count=metrics_data["errors_count"],
            retries_count=metrics_data["retries_count"]
        )
    
    def cleanup_request(self, request_id: str):
        """Clean up metrics tracking for completed request."""
        if request_id in self.active_requests:
            del self.active_requests[request_id]

class ContractBasedAgent(BaseAgent):
    """
    Enhanced base agent with additional contract-based features.
    
    This class provides additional utilities for agents that need
    more sophisticated contract handling capabilities.
    """
    
    def __init__(self, agent_name: str):
        super().__init__(agent_name)
        self.request_history: List[AgentRequest] = []
        self.response_history: List[AgentResponse] = []
    
    def handle_request(self, request: AgentRequest) -> AgentResponse:
        """Enhanced request handling with history tracking."""
        # Store request in history
        self.request_history.append(request)
        
        # Process request using parent method
        response = super().handle_request(request)
        
        # Store response in history
        self.response_history.append(response)
        
        return response
    
    def get_request_history(self, limit: Optional[int] = None) -> List[AgentRequest]:
        """Get recent request history."""
        if limit:
            return self.request_history[-limit:]
        return self.request_history.copy()
    
    def get_response_history(self, limit: Optional[int] = None) -> List[AgentResponse]:
        """Get recent response history."""
        if limit:
            return self.response_history[-limit:]
        return self.response_history.copy()
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get agent performance metrics."""
        if not self.response_history:
            return {"total_requests": 0}
        
        total_requests = len(self.response_history)
        successful_requests = len([r for r in self.response_history if r.status == AgentStatus.OK.value])
        failed_requests = total_requests - successful_requests
        
        latencies = [r.metrics.latency_ms for r in self.response_history if r.metrics.latency_ms]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0
        
        return {
            "total_requests": total_requests,
            "successful_requests": successful_requests,
            "failed_requests": failed_requests,
            "success_rate": successful_requests / total_requests if total_requests > 0 else 0,
            "avg_latency_ms": avg_latency,
            "min_latency_ms": min(latencies) if latencies else 0,
            "max_latency_ms": max(latencies) if latencies else 0
        }

# Example implementation for testing
class ExampleAgent(BaseAgent):
    """Example agent implementation showing contract usage."""
    
    def __init__(self):
        super().__init__("example_agent")
    
    def get_supported_intents(self) -> List[str]:
        return ["analyze", "report", "test"]
    
    def process_request(self, request: AgentRequest) -> AgentResponse:
        """Example request processing."""
        artifacts = []
        insights = []
        next_actions = []
        
        if request.intent == "analyze":
            # Create example artifact
            artifacts.append(self.create_artifact(
                artifact_type="json",
                uri="file://analysis_results.json",
                name="Analysis Results",
                description="Example analysis output"
            ))
            
            # Create example insight
            insights.append(self.create_insight(
                title="Analysis Complete",
                body="Example analysis completed successfully",
                severity="info",
                confidence=0.95,
                tags=["analysis", "example"]
            ))
            
            # Suggest next action
            next_actions.append(self.suggest_next_action(
                agent="report_agent",
                intent="generate_report",
                priority="medium",
                inputs={"analysis_file": "file://analysis_results.json"}
            ))
        
        # Get metrics from tracker
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_actions
        )

if __name__ == "__main__":
    # Test the example agent
    from agent_contract import create_agent_request
    
    agent = ExampleAgent()
    
    request = create_agent_request(
        actor="example_agent",
        intent="analyze",
        inputs={"data": "test_data"}
    )
    
    response = agent.handle_request(request)
    
    print("Test Response:")
    print(f"Status: {response.status}")
    print(f"Artifacts: {len(response.artifacts)}")
    print(f"Insights: {len(response.insights)}")
    print(f"Next Actions: {len(response.next_suggested)}")
    print(f"Latency: {response.metrics.latency_ms}ms")
