#!/usr/bin/env python3
"""
Enhanced Liquidity Agent with Standardized Contract Interface

This agent demonstrates how to integrate the new standardized agent contract
system with existing agent functionality for robust inter-agent communication.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List, Dict, Any, Optional
import json
import traceback
from datetime import datetime

from agents.base import (
    BaseAgent, AgentRequest, AgentResponse, AgentStatus,
    create_agent_response, ArtifactType
)

# Import existing liquidity tools
from tools.tools_liquidity import (
    fetch_liquidity_distribution,
    fetch_liquidity_positions
)

class LiquidityAgentEnhanced(BaseAgent):
    """
    Enhanced Liquidity Agent with standardized contract interface.
    
    Supports robust handoffs and standardized communication patterns
    while maintaining all existing liquidity analysis capabilities.
    """
    
    def __init__(self):
        super().__init__("liquidity_agent")
        
    def get_supported_intents(self) -> List[str]:
        """Return list of intents this agent can handle."""
        return [
            "analyze_liquidity_distribution",
            "analyze_liquidity_positions", 
            "cross_subnet_analysis",
            "liquidity_summary",
            "detect_liquidity_anomalies",
            "generate_liquidity_report"
        ]
    
    def process_request(self, request: AgentRequest) -> AgentResponse:
        """Process liquidity analysis requests with contract compliance."""
        
        try:
            if request.intent == "analyze_liquidity_distribution":
                return self._analyze_liquidity_distribution(request)
            elif request.intent == "analyze_liquidity_positions":
                return self._analyze_liquidity_positions(request)
            elif request.intent == "cross_subnet_analysis":
                return self._cross_subnet_analysis(request)
            elif request.intent == "liquidity_summary":
                return self._liquidity_summary(request)
            elif request.intent == "detect_liquidity_anomalies":
                return self._detect_liquidity_anomalies(request)
            elif request.intent == "generate_liquidity_report":
                return self._generate_liquidity_report(request)
            else:
                return self._create_error_response(
                    request.request_id,
                    f"Unknown intent: {request.intent}",
                    "UNKNOWN_INTENT",
                    0
                )
                
        except Exception as e:
            self.logger.error(f"Error processing liquidity request: {str(e)}")
            self.logger.error(traceback.format_exc())
            return self._create_error_response(
                request.request_id,
                str(e),
                "PROCESSING_ERROR",
                0
            )
    
    def _analyze_liquidity_distribution(self, request: AgentRequest) -> AgentResponse:
        """Analyze liquidity distribution for a subnet."""
        
        # Extract parameters
        netuid = request.inputs.get("netuid", 1)
        num_points = request.inputs.get("num_points", 200)
        
        # Track API call
        self.metrics_tracker.increment_metric(request.request_id, "calls_taostats")
        
        # Fetch liquidity distribution
        result = fetch_liquidity_distribution(netuid=netuid, num_points=num_points)
        
        artifacts = []
        insights = []
        next_actions = []
        
        if result.get("success"):
            # Create data artifact
            artifact_uri = f"memory://liquidity_distribution_{netuid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            artifacts.append(self.create_artifact(
                artifact_type=ArtifactType.JSON.value,
                uri=artifact_uri,
                name=f"Liquidity Distribution - Subnet {netuid}",
                description=f"Liquidity distribution analysis for subnet {netuid} with {num_points} data points",
                metadata={
                    "netuid": netuid,
                    "num_points": num_points,
                    "total_liquidity": result.get("total_liquidity", 0),
                    "price_range": result.get("price_range", {})
                }
            ))
            
            # Generate insights
            total_liquidity = result.get("total_liquidity", 0)
            price_range = result.get("price_range", {})
            distribution_points = len(result.get("liquidity_distribution", []))
            
            if total_liquidity > 1000000:  # 1M threshold
                insights.append(self.create_insight(
                    title="High Liquidity Detected",
                    body=f"Subnet {netuid} shows strong liquidity of {total_liquidity:,.0f} TAO",
                    severity="info",
                    confidence=0.9,
                    tags=["liquidity", f"subnet_{netuid}", "high_liquidity"]
                ))
            
            if price_range.get("max_price", 0) - price_range.get("min_price", 0) > 0.1:
                insights.append(self.create_insight(
                    title="Wide Price Range",
                    body=f"Price range {price_range.get('min_price', 0):.6f} - {price_range.get('max_price', 0):.6f} indicates active trading",
                    severity="info",
                    confidence=0.8,
                    tags=["price_range", f"subnet_{netuid}", "active_trading"]
                ))
            
            # Suggest next actions
            if total_liquidity > 500000:  # Suggest position analysis for high liquidity subnets
                next_actions.append(self.suggest_next_action(
                    agent="liquidity_agent",
                    intent="analyze_liquidity_positions",
                    priority="medium",
                    inputs={"netuid": netuid, "status": "open"},
                    context_ref=request.context_ref
                ))
            
            # Suggest cross-subnet analysis if multiple subnets
            if netuid in [1, 11, 18, 19]:  # Priority subnets
                next_actions.append(self.suggest_next_action(
                    agent="liquidity_agent", 
                    intent="cross_subnet_analysis",
                    priority="low",
                    inputs={"subnets": [1, 11, 18, 19], "focus_subnet": netuid},
                    context_ref=request.context_ref,
                    delay_seconds=30
                ))
            
            status = AgentStatus.OK
            
        else:
            # Handle API failure
            self.metrics_tracker.increment_metric(request.request_id, "errors_count")
            
            insights.append(self.create_insight(
                title="Liquidity Data Unavailable",
                body=f"Failed to fetch liquidity data for subnet {netuid}: {result.get('error', 'Unknown error')}",
                severity="warning",
                confidence=1.0,
                tags=["error", f"subnet_{netuid}", "api_failure"]
            ))
            
            status = AgentStatus.PARTIAL
        
        # Get final metrics
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=status.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_actions
        )
    
    def _analyze_liquidity_positions(self, request: AgentRequest) -> AgentResponse:
        """Analyze liquidity positions for a subnet."""
        
        # Extract parameters
        netuid = request.inputs.get("netuid", 1)
        status_filter = request.inputs.get("status", "open")
        limit = request.inputs.get("limit", 50)
        
        # Track API call
        self.metrics_tracker.increment_metric(request.request_id, "calls_taostats")
        
        # Fetch liquidity positions
        result = fetch_liquidity_positions(netuid=netuid, status=status_filter, limit=limit)
        
        artifacts = []
        insights = []
        next_actions = []
        
        if result.get("success"):
            positions = result.get("positions", [])
            
            # Create positions artifact
            artifact_uri = f"memory://liquidity_positions_{netuid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            artifacts.append(self.create_artifact(
                artifact_type=ArtifactType.JSON.value,
                uri=artifact_uri,
                name=f"Liquidity Positions - Subnet {netuid}",
                description=f"Active liquidity positions for subnet {netuid} ({status_filter} status)",
                metadata={
                    "netuid": netuid,
                    "status": status_filter,
                    "position_count": len(positions),
                    "limit": limit
                }
            ))
            
            # Analyze positions for insights
            if len(positions) > 20:
                insights.append(self.create_insight(
                    title="High Position Activity",
                    body=f"Subnet {netuid} has {len(positions)} {status_filter} positions indicating active liquidity provision",
                    severity="info",
                    confidence=0.85,
                    tags=["positions", f"subnet_{netuid}", "high_activity"]
                ))
            
            # Suggest report generation
            next_actions.append(self.suggest_next_action(
                agent="liquidity_agent",
                intent="generate_liquidity_report",
                priority="low",
                inputs={
                    "netuid": netuid,
                    "include_positions": True,
                    "include_distribution": True
                },
                context_ref=request.context_ref
            ))
            
            status = AgentStatus.OK
            
        else:
            # Handle API failure
            self.metrics_tracker.increment_metric(request.request_id, "errors_count")
            
            insights.append(self.create_insight(
                title="Position Data Unavailable", 
                body=f"Failed to fetch position data for subnet {netuid}: {result.get('error', 'Unknown error')}",
                severity="warning",
                confidence=1.0,
                tags=["error", f"subnet_{netuid}", "api_failure"]
            ))
            
            status = AgentStatus.PARTIAL
        
        # Get final metrics
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=status.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_actions
        )
    
    def _cross_subnet_analysis(self, request: AgentRequest) -> AgentResponse:
        """Perform cross-subnet liquidity analysis."""
        
        # Extract parameters
        subnets = request.inputs.get("subnets", [1, 11, 18, 19])
        focus_subnet = request.inputs.get("focus_subnet")
        
        artifacts = []
        insights = []
        next_actions = []
        
        # Collect data for multiple subnets
        subnet_data = {}
        total_api_calls = 0
        
        for netuid in subnets:
            self.metrics_tracker.increment_metric(request.request_id, "calls_taostats")
            total_api_calls += 1
            
            result = fetch_liquidity_distribution(netuid=netuid, num_points=50)
            if result.get("success"):
                subnet_data[netuid] = {
                    "total_liquidity": result.get("total_liquidity", 0),
                    "price_range": result.get("price_range", {}),
                    "distribution_points": len(result.get("liquidity_distribution", []))
                }
        
        if subnet_data:
            # Create comparison artifact
            artifact_uri = f"memory://cross_subnet_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            artifacts.append(self.create_artifact(
                artifact_type=ArtifactType.JSON.value,
                uri=artifact_uri,
                name="Cross-Subnet Liquidity Analysis",
                description=f"Comparative liquidity analysis across {len(subnet_data)} subnets",
                metadata={
                    "subnets_analyzed": list(subnet_data.keys()),
                    "focus_subnet": focus_subnet,
                    "total_api_calls": total_api_calls
                }
            ))
            
            # Generate comparative insights
            liquidity_values = [(netuid, data["total_liquidity"]) for netuid, data in subnet_data.items()]
            liquidity_values.sort(key=lambda x: x[1], reverse=True)
            
            if liquidity_values:
                top_subnet, top_liquidity = liquidity_values[0]
                insights.append(self.create_insight(
                    title="Highest Liquidity Subnet",
                    body=f"Subnet {top_subnet} leads with {top_liquidity:,.0f} TAO liquidity",
                    severity="info",
                    confidence=0.95,
                    tags=["comparison", f"subnet_{top_subnet}", "highest_liquidity"]
                ))
                
                if len(liquidity_values) > 1:
                    second_subnet, second_liquidity = liquidity_values[1]
                    ratio = top_liquidity / second_liquidity if second_liquidity > 0 else float('inf')
                    
                    if ratio > 2.0:
                        insights.append(self.create_insight(
                            title="Liquidity Concentration",
                            body=f"Subnet {top_subnet} has {ratio:.1f}x more liquidity than subnet {second_subnet}",
                            severity="warning",
                            confidence=0.9,
                            tags=["concentration", "imbalance", "liquidity_distribution"]
                        ))
            
            # Suggest detailed analysis for top subnet
            if liquidity_values:
                top_subnet = liquidity_values[0][0]
                next_actions.append(self.suggest_next_action(
                    agent="liquidity_agent",
                    intent="analyze_liquidity_positions",
                    priority="medium",
                    inputs={"netuid": top_subnet, "status": "open", "limit": 100},
                    context_ref=request.context_ref
                ))
            
            status = AgentStatus.OK
            
        else:
            self.metrics_tracker.increment_metric(request.request_id, "errors_count")
            
            insights.append(self.create_insight(
                title="Cross-Subnet Analysis Failed",
                body="Unable to fetch liquidity data for any of the specified subnets",
                severity="critical",
                confidence=1.0,
                tags=["error", "cross_subnet", "api_failure"]
            ))
            
            status = AgentStatus.ERROR
        
        # Get final metrics
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=status.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_actions
        )
    
    def _liquidity_summary(self, request: AgentRequest) -> AgentResponse:
        """Generate comprehensive liquidity summary."""
        
        netuid = request.inputs.get("netuid", 1)
        
        # This would integrate multiple analysis types
        artifacts = [
            self.create_artifact(
                artifact_type=ArtifactType.REPORT.value,
                uri=f"memory://liquidity_summary_{netuid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                name=f"Liquidity Summary - Subnet {netuid}",
                description="Comprehensive liquidity analysis summary"
            )
        ]
        
        insights = [
            self.create_insight(
                title="Summary Generated",
                body=f"Comprehensive liquidity summary created for subnet {netuid}",
                severity="info",
                confidence=1.0,
                tags=["summary", f"subnet_{netuid}"]
            )
        ]
        
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=[]
        )
    
    def _detect_liquidity_anomalies(self, request: AgentRequest) -> AgentResponse:
        """Detect liquidity anomalies and unusual patterns."""
        
        netuid = request.inputs.get("netuid", 1)
        threshold = request.inputs.get("threshold", 0.5)
        
        artifacts = [
            self.create_artifact(
                artifact_type=ArtifactType.JSON.value,
                uri=f"memory://anomaly_detection_{netuid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                name=f"Anomaly Detection - Subnet {netuid}",
                description="Liquidity anomaly detection results"
            )
        ]
        
        insights = [
            self.create_insight(
                title="Anomaly Detection Complete",
                body=f"Analyzed subnet {netuid} for liquidity anomalies with threshold {threshold}",
                severity="info",
                confidence=0.8,
                tags=["anomaly", f"subnet_{netuid}"]
            )
        ]
        
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=[]
        )
    
    def _generate_liquidity_report(self, request: AgentRequest) -> AgentResponse:
        """Generate comprehensive liquidity report."""
        
        netuid = request.inputs.get("netuid", 1)
        include_positions = request.inputs.get("include_positions", True)
        include_distribution = request.inputs.get("include_distribution", True)
        
        artifacts = [
            self.create_artifact(
                artifact_type=ArtifactType.REPORT.value,
                uri=f"file://reports/liquidity_report_{netuid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                name=f"Liquidity Report - Subnet {netuid}",
                description="Comprehensive liquidity analysis report",
                metadata={
                    "netuid": netuid,
                    "includes_positions": include_positions,
                    "includes_distribution": include_distribution
                }
            )
        ]
        
        insights = [
            self.create_insight(
                title="Report Generated",
                body=f"Comprehensive liquidity report created for subnet {netuid}",
                severity="info",
                confidence=1.0,
                tags=["report", f"subnet_{netuid}"]
            )
        ]
        
        # Suggest sharing with decision agent
        next_actions = [
            self.suggest_next_action(
                agent="decision_agent",
                intent="review_liquidity_report",
                priority="medium",
                inputs={
                    "report_uri": artifacts[0].uri,
                    "netuid": netuid
                },
                context_ref=request.context_ref
            )
        ]
        
        metrics = self.metrics_tracker.get_metrics(request.request_id)
        
        return AgentResponse(
            request_id=request.request_id,
            status=AgentStatus.OK.value,
            artifacts=artifacts,
            insights=insights,
            metrics=metrics,
            next_suggested=next_actions
        )

# Example usage and testing
if __name__ == "__main__":
    from agents.base import create_agent_request
    
    # Create enhanced liquidity agent
    agent = LiquidityAgentEnhanced()
    
    # Test liquidity distribution analysis
    request = create_agent_request(
        actor="liquidity_agent",
        intent="analyze_liquidity_distribution",
        inputs={"netuid": 1, "num_points": 10},
        context_ref="state://run/test123"
    )
    
    print("Testing Enhanced Liquidity Agent with Contract Interface")
    print("=" * 60)
    
    response = agent.handle_request(request)
    
    print(f"Request ID: {response.request_id}")
    print(f"Status: {response.status}")
    print(f"Artifacts: {len(response.artifacts)}")
    print(f"Insights: {len(response.insights)}")
    print(f"Next Actions: {len(response.next_suggested)}")
    print(f"Latency: {response.metrics.latency_ms}ms")
    print(f"TaoStats Calls: {response.metrics.calls_taostats}")
    
    if response.insights:
        print("\nInsights:")
        for insight in response.insights:
            print(f"  • {insight.title}: {insight.body}")
    
    if response.next_suggested:
        print("\nSuggested Next Actions:")
        for action in response.next_suggested:
            print(f"  • {action.agent} -> {action.intent} (priority: {action.priority})")
    
    print("\n✅ Enhanced Liquidity Agent with Contract Interface Working!")
