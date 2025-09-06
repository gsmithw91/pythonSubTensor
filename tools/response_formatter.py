"""
Response formatter for standardizing agent outputs to JSON format
Provides consistent structure for web UI and API integration
"""

import json
from datetime import datetime
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, asdict


@dataclass
class AgentResponse:
    """Standardized agent response structure"""
    success: bool
    agent_name: str
    operation: str
    timestamp: str
    data: Dict[str, Any]
    message: str
    warnings: List[str] = None
    errors: List[str] = None
    tool_calls: List[Dict[str, Any]] = None
    execution_time: float = None
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []
        if self.tool_calls is None:
            self.tool_calls = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=2, default=str)


class ResponseFormatter:
    """Formats agent responses into standardized JSON structure"""
    
    @staticmethod
    def format_stake_response(
        operation: str,
        success: bool,
        data: Dict[str, Any] = None,
        message: str = "",
        execution_time: float = 0.0,
        errors: List[str] = None,
        workflow_id: str = None,
        orchestrator_context: Dict[str, Any] = None
    ) -> AgentResponse:
        """Format stake agent response"""
        # Add orchestrator context to response
        response_data = data or {}
        if workflow_id:
            response_data["workflow_id"] = workflow_id
        if orchestrator_context:
            response_data["orchestrator_context"] = orchestrator_context
            
        return AgentResponse(
            success=success,
            agent_name="stake_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=response_data,
            message=message,
            warnings=[], # Fixed: was referencing undefined 'warnings'
            errors=errors or []
        )
    
    @staticmethod
    def format_strategy_response(
        operation: str,
        success: bool,
        data: Dict[str, Any],
        message: str = "",
        warnings: List[str] = None,
        errors: List[str] = None
    ) -> AgentResponse:
        """Format strategy agent response"""
        return AgentResponse(
            success=success,
            agent_name="strategy_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=data,
            message=message,
            warnings=warnings or [],
            errors=errors or []
        )
    
    @staticmethod
    def format_decision_response(
        operation: str,
        success: bool,
        data: Dict[str, Any],
        message: str = "",
        warnings: List[str] = None,
        errors: List[str] = None
    ) -> AgentResponse:
        """Format decision agent response"""
        return AgentResponse(
            success=success,
            agent_name="decision_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=data,
            message=message,
            warnings=warnings or [],
            errors=errors or []
        )
    
    @staticmethod
    def format_analysis_response(
        operation: str,
        success: bool,
        data: Dict[str, Any],
        message: str = "",
        warnings: List[str] = None,
        errors: List[str] = None
    ) -> AgentResponse:
        """Format analysis agent response"""
        return AgentResponse(
            success=success,
            agent_name="analysis_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=data,
            message=message,
            warnings=warnings or [],
            errors=errors or []
        )
    
    @staticmethod
    def format_orchestrator_response(
        operation: str,
        success: bool,
        data: Dict[str, Any],
        message: str = "",
        workflow_id: str = None,
        agent_results: Dict[str, Any] = None,
        warnings: List[str] = None,
        errors: List[str] = None
        ) -> AgentResponse:
        """Format orchestrator agent response"""
        response_data = data.copy()
        if workflow_id:
            response_data["workflow_id"] = workflow_id
        if agent_results:
            response_data["agent_results"] = agent_results
            
        return AgentResponse(
            success=success,
            agent_name="orchestrator_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=response_data,
            message=message,
            warnings=warnings or [],
            errors=errors or []
        )

    @staticmethod
    def format_database_response(
        operation: str,
        success: bool,
        data: Dict[str, Any],
        message: str = ""
    ) -> AgentResponse:
        return AgentResponse(
            success=success,
            agent_name="database_agent",
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=data,
            message=message,
        )

    @staticmethod
    def frontend_payload(output_type: str, data: Dict[str, Any], message: str = "", success: bool = True) -> Dict[str, Any]:
        return {
            "success": success,
            "output_type": output_type,
            "timestamp": datetime.now().isoformat(),
            "data": data,
            "message": message,
        }
    
    @staticmethod
    def format_error_response(
        agent_name: str,
        operation: str,
        error_message: str,
        error_details: Dict[str, Any] = None
    ) -> AgentResponse:
        """Format error response"""
        return AgentResponse(
            success=False,
            agent_name=agent_name,
            operation=operation,
            timestamp=datetime.now().isoformat(),
            data=error_details or {},
            message="",
            errors=[error_message]
        )
    
    @staticmethod
    def format_portfolio_status(portfolio_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format portfolio status data for consistent structure"""
        # Accept both flattened and nested keys (as produced by tools_stake_enhanced)
        risk = portfolio_data.get("risk_metrics", {}) if isinstance(portfolio_data.get("risk_metrics"), dict) else {}
        return {
            "portfolio_summary": {
                "total_staked": portfolio_data.get("staked_amount", 0.0),
                "available_balance": portfolio_data.get("free_balance", 0.0),
                "total_value": portfolio_data.get("total_balance", 0.0),
                "position_count": len(portfolio_data.get("positions", []))
            },
            "positions": portfolio_data.get("positions", []),
            "risk_metrics": {
                "concentration_risk": portfolio_data.get("concentration_risk", risk.get("concentration_risk", 0.0)),
                "exposure_ratio": portfolio_data.get("exposure_ratio", risk.get("exposure_ratio", 0.0)),
                "cash_reserve_ratio": portfolio_data.get("cash_reserve_ratio", risk.get("cash_reserve_ratio", 0.0)),
                "largest_position_pct": risk.get("largest_position_pct", 0.0),
                "risk_score": risk.get("risk_score", 0.0),
            },
            "allocations": portfolio_data.get("allocation", portfolio_data.get("subnet_allocations", {})),
            "last_updated": portfolio_data.get("timestamp", datetime.now().isoformat())
        }
    
    @staticmethod
    def format_strategy_data(strategy_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format strategy data for consistent structure"""
        return {
            "strategy_info": {
                "strategy_id": strategy_data.get("strategy_id", "unknown"),
                "strategy_type": strategy_data.get("strategy_type", "unknown"),
                "risk_tolerance": strategy_data.get("risk_tolerance", "moderate"),
                "investment_amount": strategy_data.get("investment_amount", 0.0)
            },
            "recommendations": strategy_data.get("recommendations", []),
            "performance_metrics": {
                "expected_return": strategy_data.get("expected_return", 0.0),
                "expected_risk": strategy_data.get("expected_risk", 0.0),
                "sharpe_ratio": strategy_data.get("sharpe_ratio", 0.0)
            },
            "backtest_results": strategy_data.get("backtest_results", {}),
            "created_at": strategy_data.get("created_at", datetime.now().isoformat())
        }
    
    @staticmethod
    def format_execution_plan(execution_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format execution plan data for consistent structure"""
        return {
            "execution_info": {
                "decision_id": execution_data.get("decision_id", "unknown"),
                "strategy_id": execution_data.get("strategy_id", "unknown"),
                "total_investment": execution_data.get("total_investment", 0.0),
                "execution_status": execution_data.get("execution_status", "pending")
            },
            "actions": execution_data.get("actions", []),
            "execution_summary": execution_data.get("execution_summary", {}),
            "risk_assessment": execution_data.get("risk_assessment", {}),
            "timing_optimization": execution_data.get("timing_optimization", {}),
            "created_at": execution_data.get("created_at", datetime.now().isoformat())
        }
    
    @staticmethod
    def format_analysis_results(analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format analysis results for consistent structure"""
        return {
            "analysis_info": {
                "analysis_id": analysis_data.get("analysis_id", "unknown"),
                "analysis_type": analysis_data.get("analysis_type", "unknown"),
                "data_sources": analysis_data.get("data_sources", []),
                "analysis_period": analysis_data.get("analysis_period", "unknown")
            },
            "summary_statistics": analysis_data.get("summary_statistics", {}),
            "correlations": analysis_data.get("correlations", {}),
            "trends": analysis_data.get("trends", {}),
            "insights": analysis_data.get("insights", []),
            "visualizations": analysis_data.get("visualizations", []),
            "created_at": analysis_data.get("created_at", datetime.now().isoformat())
        }


def wrap_agent_function(agent_name: str, operation: str):
    """Decorator to wrap agent functions with standardized JSON responses"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                
                # If result is already a dict with success field, format it
                if isinstance(result, dict) and "success" in result:
                    if result["success"]:
                        formatter_method = getattr(ResponseFormatter, f"format_{agent_name}_response", None)
                        if formatter_method:
                            return formatter_method(
                                operation=operation,
                                success=True,
                                data=result.get("data", result),
                                message=result.get("message", "Operation completed successfully"),
                                warnings=result.get("warnings", []),
                                errors=result.get("errors", [])
                            )
                    else:
                        return ResponseFormatter.format_error_response(
                            agent_name=agent_name,
                            operation=operation,
                            error_message=result.get("error", "Operation failed"),
                            error_details=result
                        )
                
                # For other return types, wrap in success response
                formatter_method = getattr(ResponseFormatter, f"format_{agent_name}_response", None)
                if formatter_method:
                    return formatter_method(
                        operation=operation,
                        success=True,
                        data={"result": result} if not isinstance(result, dict) else result,
                        message="Operation completed successfully"
                    )
                
                # Fallback to generic response
                return AgentResponse(
                    success=True,
                    agent_name=agent_name,
                    operation=operation,
                    timestamp=datetime.now().isoformat(),
                    data={"result": result} if not isinstance(result, dict) else result,
                    message="Operation completed successfully"
                )
                
            except Exception as e:
                return ResponseFormatter.format_error_response(
                    agent_name=agent_name,
                    operation=operation,
                    error_message=str(e),
                    error_details={"exception_type": type(e).__name__}
                )
        
        return wrapper
    return decorator
