"""
Orchestrator Agent Tools - Coordinate multi-agent workflows and state management.

These tools enable the orchestrator agent to:
1. Discover and manage available agents
2. Execute multi-step workflows across agents
3. Pass state and data between agents
4. Handle complex strategy execution
5. Manage error recovery and retry logic
"""

from __future__ import annotations

import os
import json
import subprocess
import importlib.util
from typing import Dict, List, Any, Optional, Union
from datetime import datetime
from pathlib import Path
import threading
import uuid

try:
    from langchain_core.tools import tool
    from logs.logger import logger, orchestrator_logger
except ImportError as e:
    # Graceful fallback for missing dependencies
    def tool(func):
        return func
    logger = orchestrator_logger = None

from tools.response_formatter import ResponseFormatter


# Enhanced Agent Registry with comprehensive state management
AGENT_REGISTRY = {
    "stake_agent": {
        "module": "agents.stake_agent",
        "build_function": "build_stake_agent",
        "capabilities": [
            "stake_operations",
            "portfolio_management", 
            "decision_execution",
            "wallet_balance_check",
            "stake_validation",
            "batch_operations",
            "risk_management",
            "auto_rebalancing",
            "portfolio_monitoring",
            "risk_controls"
        ],
        "input_types": ["stake_decisions", "manual_commands", "batch_operations", "rebalance_targets"],
        "output_types": ["execution_results", "portfolio_status", "risk_metrics", "batch_results"],
        "description": "Advanced staking operations with portfolio management, batch execution, risk controls, and automated rebalancing"
    },
    "subnet_data_agent": {
        "module": "agents.subnet_data_agent",
        "build_function": "build_subnet_data_agent", 
        "capabilities": [
            "subnet_data_export",
            "tao_price_data", 
            "live_snapshots",
            "historical_data",
            "ohlc_data",
            "multi_subnet_operations",
            "concurrent_data_fetching",
            "rate_limited_api_calls",
            "stake_unstake_quotes",
            "api_performance_metrics",
            "windowed_ohlc_analysis",
            "paged_history_export",
            "real_time_market_data",
            "comprehensive_csv_exports",
            "api_rate_monitoring"
        ],
        "input_types": ["data_requests", "subnet_ids", "time_ranges", "export_parameters"],
        "output_types": ["csv_files", "data_snapshots", "api_metrics", "market_data"],
        "description": "Advanced TAO stats API integration with comprehensive subnet data export, real-time market data, multi-subnet operations, rate limiting, and performance monitoring"
    },
    "data_loader_agent": {
        "capabilities": ["data_loading", "csv_processing", "file_management", "data_combination"],
        "input_types": ["csv_files", "file_paths", "data_requests"],
        "output_types": ["datasets", "csv_files", "data_summaries"],
        "description": "Loads and processes CSV data files, combines datasets"
    },
    "fast_data_tools": {
        "capabilities": ["fast_file_discovery", "directory_scanning", "file_search", "metadata_extraction"],
        "input_types": ["directory_paths", "search_patterns", "file_types"],
        "output_types": ["file_lists", "directory_structure", "file_metadata"],
        "description": "Fast file system operations using optimized system commands"
    },
    "analysis_agent": {
        "module": "agents.analysis_agent",
        "build_function": "build_analysis_agent",
        "capabilities": [
            "statistical_analysis",
            "visualization",
            "correlation_analysis",
            "time_series_analysis",
            "outlier_detection",
            "report_generation"
        ],
        "input_types": ["csv_files", "datasets"],
        "output_types": ["analysis_reports", "visualizations", "insights"],
        "description": "Performs comprehensive data analysis and visualization"
    },
    "strategy_agent": {
        "module": "agents.strategy_agent",
        "build_function": "build_strategy_agent",
        "capabilities": [
            "investment_strategy_generation",
            "risk_assessment",
            "portfolio_optimization",
            "strategy_persistence",
            "performance_evaluation",
            "backtesting",
            "performance_tracking",
            "strategy_comparison",
            "ml_integration",
            "risk_management",
            "strategy_automation",
            "conditional_execution",
            "alert_integration",
            "multi_timeframe_monitoring"
        ],
        "input_types": ["analysis_reports", "market_data", "historical_data", "portfolio_status"],
        "output_types": ["investment_strategies", "risk_assessments", "recommendations", "backtest_results", "performance_reports"],
        "description": "Advanced investment strategy generation with backtesting, performance tracking, and ML capabilities"
    },
    "taostats_agent": {
        "module": "agents.taostats_agent",
        "build_function": "build_taostats_agent",
        "capabilities": [
            "discover_subnets", "scrape_subnets", "export_csv"
        ],
        "input_types": ["subnet_ids", "crawl_all", "output_paths"],
        "output_types": ["rows", "csv_paths"],
        "description": "Scrapes taostats.io subnet sidebar metrics via Playwright (Chromium)"
    },
    "decision_agent": {
        "module": "agents.decision_agent",
        "build_function": "build_decision_agent",
        "capabilities": [
            "strategy_execution_planning",
            "portfolio_rebalancing",
            "staking_action_conversion",
            "execution_validation",
            "risk_control",
            "real_time_validation",
            "dynamic_position_sizing",
            "ml_timing_optimization",
            "advanced_risk_assessment",
            "portfolio_optimization"
        ],
        "input_types": ["investment_strategies", "portfolio_status", "market_conditions", "risk_parameters"],
        "output_types": ["execution_plans", "staking_actions", "rebalancing_instructions", "risk_assessments", "optimized_portfolios"],
        "description": "Advanced strategy-to-execution conversion with ML optimization, real-time validation, and risk management"
    },
    "database_agent": {
        "module": "agents.database_agent",
        "build_function": "build_database_agent",
        "capabilities": [
            "schema_management", "csv_import_export", "querying", "analysis", 
            "optimization", "backups", "table_creation", "data_validation",
            "statistics", "maintenance", "workflow_coordination", "file_resolution"
        ],
        "input_types": ["sql_queries", "csv_files", "database_paths", "table_schemas", "friendly_references"],
        "output_types": ["query_results", "csv_exports", "database_reports", "validation_results"],
        "description": "Database management with CSV integration and user-friendly file references"
    },
    "data_manager_agent": {
        "module": "agents.data_manager_agent",
        "build_function": "build_data_manager_agent",
        "capabilities": [
            "file_discovery", "metadata_management", "data_organization", "file_validation",
            "content_preview", "data_catalog", "cleanup_suggestions", "backup_management",
            "integrity_checking", "pattern_search", "directory_structure", "friendly_references"
        ],
        "input_types": ["file_patterns", "directory_paths", "search_queries", "file_types", "natural_language"],
        "output_types": ["file_lists", "metadata_reports", "data_catalogs", "validation_results", "cleanup_suggestions"],
        "description": "Centralized data folder management and file operations with comprehensive metadata services"
    }
    ,
    "alert_agent": {
        "module": "agents.alert_agent",
        "build_function": "build_alert_agent",
        "capabilities": [
            "alert_consumption", "alert_routing", "quick_returns", "embed_formatting"
        ],
        "input_types": ["alert_payloads", "netuids", "timeframes"],
        "output_types": ["formatted_messages", "analysis_summaries"],
        "description": "Consumes alerts, generates summaries via analysis, and formats messages for Discord"
    }
    ,
    "knowledge_agent": {
        "module": "agents.knowledge_agent",
        "build_function": "build_knowledge_agent",
        "capabilities": [
            "build_index", "search", "rag_context", "list_documents", "render_images"
        ],
        "input_types": ["queries", "document_paths", "index_paths"],
        "output_types": ["snippets", "contexts", "document_lists", "image_paths"],
        "description": "Centralized PDF-backed knowledge service providing RAG-style snippets and context"
    },
    "mcp_agent": {
        "module": "agents.mcp_ollama_agent",
        "build_function": "MCPOllamaAgent",  # class-based; we call directly via executor
        "capabilities": [
            "mcp_tool_use", "list_tools", "react_agent"
        ],
        "input_types": ["prompts", "tool_calls"],
        "output_types": ["answers", "tool_results"],
        "description": "Ollama ReAct agent with access to MCP tools via local gateway"
    }
}

# Enhanced Workflow Templates with state tracking and JSON output
WORKFLOW_TEMPLATES = {
    "complete_analysis": {
        "description": "Full data pipeline from subnet data to analysis reports",
        "steps": [
            {"agent": "subnet_data_agent", "action": "export_subnet_data"},
            {"agent": "data_loader_agent", "action": "combine_datasets"},
            {"agent": "analysis_agent", "action": "generate_analysis"}
        ],
        "dependencies": ["subnet_ids", "analysis_type"]
    },
    "investment_strategy": {
        "description": "Data-driven investment strategy execution with enhanced TAO allocation",
        "steps": [
            {"agent": "subnet_data_agent", "action": "get_live_data", "inputs": ["subnet_ids"], "outputs": ["live_data"]},
            {"agent": "data_loader_agent", "action": "combine_datasets", "inputs": ["live_data"], "outputs": ["combined_data"]},
            {"agent": "analysis_agent", "action": "generate_analysis", "inputs": ["combined_data"], "outputs": ["analysis_insights"]},
            {"agent": "strategy_agent", "action": "generate_investment_strategy", "inputs": ["analysis_insights", "investment_amount", "risk_tolerance", "target_timeframe"], "outputs": ["investment_strategy"]},
            {"agent": "decision_agent", "action": "convert_to_execution_plan", "inputs": ["investment_strategy"], "outputs": ["execution_plan"]},
            {"agent": "stake_agent", "action": "execute_staking_actions", "inputs": ["execution_plan"], "outputs": ["execution_results"]}
        ],
        "dependencies": ["investment_amount", "risk_tolerance", "target_timeframe"]
    },
    "portfolio_review": {
        "description": "Enhanced portfolio analysis with risk metrics and rebalancing recommendations",
        "steps": [
            {"agent": "stake_agent", "action": "get_portfolio_status"},
            {"agent": "subnet_data_agent", "action": "get_performance_data"},
            {"agent": "analysis_agent", "action": "analyze_performance"},
            {"agent": "stake_agent", "action": "auto_rebalance_portfolio_dry_run"}
        ],
        "dependencies": ["wallet_name"]
    },
    "strategy_with_knowledge": {
        "description": "Fetch knowledge context, then generate a returns-driven strategy with citations",
        "steps": [
            {"agent": "knowledge_agent", "action": "knowledge_context_for_agents"},
            {"agent": "strategy_agent", "action": "generate_returns_strategy", "outputs": ["investment_strategy"]}
        ],
        "dependencies": ["query", "investment_amount", "risk_tolerance", "target_timeframe", "top_n"]
    },
    "mcp_chain_with_knowledge": {
        "description": "Inject knowledge context, run a small MCP tool chain, then generate a strategy",
        "steps": [
            {"agent": "knowledge_agent", "action": "knowledge_context_for_agents"},
            {"agent": "orchestrator", "action": "execute_mcp_chain"},
            {"agent": "strategy_agent", "action": "generate_returns_strategy", "outputs": ["investment_strategy"]}
        ],
        "dependencies": ["query", "investment_amount", "risk_tolerance", "target_timeframe", "top_n", "mcp_tool_name", "mcp_arguments_json"]
    },
    "mcp_pandas_inline_demo": {
        "description": "Run a simple pandas_inline pipeline via MCP (deterministic)",
        "steps": [
            {"agent": "orchestrator", "action": "execute_mcp_chain"}
        ],
        "dependencies": ["mcp_tool_name", "mcp_arguments_json"]
    },
    "taostats_scrape_to_csv": {
        "description": "Scrape taostats.io sidebar metrics and save to CSV",
        "steps": [
            {"agent": "taostats_agent", "action": "taostats_scrape_subnets", "outputs": ["rows", "csv_path"]}
        ],
        "dependencies": ["crawl_all", "subnet_ids", "out_csv_path", "headless"]
    },
    "complete_investment_pipeline": {
        "description": "Full investment pipeline from data collection to strategy execution with enhanced TAO allocation",
        "steps": [
            {"agent": "subnet_data_agent", "action": "export_comprehensive_data", "inputs": ["subnet_ids", "target_timeframe"], "outputs": ["comprehensive_data"], "output_format": "json"},
            {"agent": "data_loader_agent", "action": "prepare_analysis_datasets", "inputs": ["comprehensive_data"], "outputs": ["analysis_datasets"], "output_format": "json"},
            {"agent": "analysis_agent", "action": "generate_investment_insights", "inputs": ["analysis_datasets", "target_timeframe"], "outputs": ["investment_insights"], "output_format": "json"},
            {"agent": "strategy_agent", "action": "generate_investment_strategy", "inputs": ["investment_insights", "investment_amount", "risk_tolerance", "target_timeframe", "netuids", "top_n"], "outputs": ["investment_strategy"], "output_format": "json"},
            {"agent": "decision_agent", "action": "create_execution_plan", "inputs": ["investment_strategy"], "outputs": ["execution_plan"], "output_format": "json"},
            {"agent": "stake_agent", "action": "execute_investment_strategy", "inputs": ["execution_plan"], "outputs": ["execution_results"], "output_format": "json"}
        ],
        "dependencies": ["investment_amount", "risk_tolerance", "target_timeframe", "netuids", "top_n"],
        "output_format": "json",
        "coordination_mode": "pipeline"
    },
    "stake_by_timeframe_returns": {
        "description": "Backfill OHLC, rank top subnets by returns, generate strategy, and produce execution plan",
        "steps": [
            {"agent": "strategy_agent", "action": "ohlc_backfill_tool", "inputs": ["hours_from_end", "res", "netuids"], "outputs": ["ohlc_status"], "output_format": "json"},
            {"agent": "strategy_agent", "action": "generate_returns_strategy", "inputs": ["remaining_tao", "investment_amount", "strategy_type", "risk_tolerance", "timeframe", "netuids", "top_n"], "outputs": ["investment_strategy"], "output_format": "json"},
            {"agent": "decision_agent", "action": "convert_strategy_to_staking_actions", "inputs": ["investment_strategy", "diversification_mode", "wallet_balance"], "outputs": ["execution_plan"], "output_format": "json"},
            {"agent": "decision_agent", "action": "validate_execution_feasibility", "inputs": ["execution_plan", "wallet_balance"], "outputs": ["validation"], "output_format": "json"}
        ],
        "dependencies": ["remaining_tao", "timeframe", "res", "netuids", "top_n"],
        "output_format": "json",
        "coordination_mode": "pipeline"
    },
    "strategy_development": {
        "description": "Advanced strategy development with backtesting, optimization, and enhanced allocation logic",
        "steps": [
            {"agent": "analysis_agent", "action": "discover_analysis_files", "inputs": ["target_timeframe"], "outputs": ["available_analyses"]},
            {"agent": "strategy_agent", "action": "load_analysis_and_generate_strategy", "inputs": ["available_analyses", "strategy_type", "investment_amount", "netuids", "top_n"], "outputs": ["strategy_with_allocations"]},
            {"agent": "decision_agent", "action": "validate_strategy_feasibility", "inputs": ["strategy_with_allocations"], "outputs": ["validated_strategy"]}
        ],
        "dependencies": ["strategy_type", "investment_amount", "target_timeframe", "netuids", "top_n"]
    },
    "automated_rebalancing": {
        "description": "Automated portfolio rebalancing with ML-driven timing optimization and enhanced TAO allocation",
        "steps": [
            {"agent": "stake_agent", "action": "get_portfolio_status", "inputs": [], "outputs": ["portfolio_status"]},
            {"agent": "subnet_data_agent", "action": "get_market_data", "inputs": ["target_timeframe"], "outputs": ["market_data"]},
            {"agent": "analysis_agent", "action": "analyze_portfolio_vs_market", "inputs": ["portfolio_status", "market_data"], "outputs": ["rebalancing_analysis"]},
            {"agent": "strategy_agent", "action": "generate_rebalancing_strategy", "inputs": ["rebalancing_analysis", "max_rebalance_amount", "risk_tolerance"], "outputs": ["rebalancing_strategy"]},
            {"agent": "decision_agent", "action": "optimize_execution_timing", "inputs": ["rebalancing_strategy"], "outputs": ["optimized_plan"]},
            {"agent": "stake_agent", "action": "execute_rebalancing", "inputs": ["optimized_plan"], "outputs": ["rebalancing_results"]}
        ],
        "dependencies": ["rebalancing_threshold", "max_rebalance_amount", "risk_tolerance", "target_timeframe"]
    },
    "complete_portfolio_analysis": {
        "description": "Comprehensive portfolio analysis with recommendations and JSON output for frontend",
        "steps": [
            {"agent": "stake_agent", "action": "get_portfolio_status", "output_format": "json"},
            {"agent": "subnet_data_agent", "action": "get_performance_data", "output_format": "json"},
            {"agent": "analysis_agent", "action": "analyze_portfolio_performance", "output_format": "json"},
            {"agent": "strategy_agent", "action": "generate_optimization_recommendations", "output_format": "json"}
        ],
        "dependencies": ["wallet_name"],
        "output_format": "json",
        "frontend_compatible": True
    },
    "investment_pipeline_with_execution": {
        "description": "Full investment pipeline from analysis to execution with real-time progress",
        "steps": [
            {"agent": "subnet_data_agent", "action": "export_comprehensive_data", "inputs": ["subnet_ids", "target_timeframe"], "outputs": ["comprehensive_data"], "output_format": "json"},
            {"agent": "data_loader_agent", "action": "prepare_analysis_datasets", "inputs": ["comprehensive_data"], "outputs": ["analysis_datasets"], "output_format": "json"},
            {"agent": "analysis_agent", "action": "generate_investment_insights", "inputs": ["analysis_datasets", "target_timeframe"], "outputs": ["investment_insights"], "output_format": "json"},
            {"agent": "strategy_agent", "action": "generate_investment_strategy", "inputs": ["investment_insights", "investment_amount", "risk_tolerance", "target_timeframe", "netuids", "top_n"], "outputs": ["investment_strategy"], "output_format": "json"},
            {"agent": "decision_agent", "action": "create_execution_plan", "inputs": ["investment_strategy"], "outputs": ["execution_plan"], "output_format": "json"},
            {"agent": "stake_agent", "action": "execute_investment_strategy", "inputs": ["execution_plan"], "outputs": ["execution_results"], "output_format": "json"}
        ],
        "dependencies": ["investment_amount", "risk_tolerance", "target_timeframe", "netuids", "top_n"],
        "output_format": "json",
        "coordination_mode": "pipeline",
        "real_time_updates": True
    },
    "risk_assessment_workflow": {
        "description": "Comprehensive portfolio risk assessment and optimization",
        "steps": [
            {"agent": "stake_agent", "action": "get_portfolio_status"},
            {"agent": "stake_agent", "action": "get_risk_config"},
            {"agent": "analysis_agent", "action": "analyze_risk_metrics"},
            {"agent": "stake_agent", "action": "generate_risk_recommendations"}
        ],
        "dependencies": ["wallet_name"]
    },
    "data_pipeline_with_storage": {
        "description": "Complete data pipeline with database storage and persistence",
        "steps": [
            {"agent": "subnet_data_agent", "action": "export_subnet_data"},
            {"agent": "database_agent", "action": "import_csv_to_database"},
            {"agent": "data_loader_agent", "action": "combine_datasets"},
            {"agent": "database_agent", "action": "store_combined_data"},
            {"agent": "analysis_agent", "action": "generate_analysis"},
            {"agent": "database_agent", "action": "store_analysis_results"}
        ],
        "dependencies": ["subnet_ids", "database_name"]
    },
    "database_management_workflow": {
        "description": "Database maintenance, optimization, and backup operations",
        "steps": [
            {"agent": "database_agent", "action": "optimize_database", "inputs": ["database_path"], "outputs": ["optimization_report"]},
            {"agent": "database_agent", "action": "backup_database", "inputs": ["database_path"], "outputs": ["backup_location"]},
            {"agent": "database_agent", "action": "validate_integrity", "inputs": ["database_path"], "outputs": ["validation_report"]}
        ],
        "dependencies": ["database_name"]
    },
    "data_management_workflow": {
        "description": "Comprehensive data folder management with discovery, validation, cleanup, and backup",
        "steps": [
            {"agent": "data_manager_agent", "action": "discover_all_files", "inputs": [], "outputs": ["file_inventory"]},
            {"agent": "data_manager_agent", "action": "validate_file_integrity", "inputs": ["file_inventory"], "outputs": ["validation_report"]},
            {"agent": "data_manager_agent", "action": "suggest_file_cleanup", "inputs": ["file_inventory"], "outputs": ["cleanup_suggestions"]},
            {"agent": "data_manager_agent", "action": "backup_important_files", "inputs": ["file_inventory"], "outputs": ["backup_report"]}
        ],
        "dependencies": []
    },
    "enhanced_data_pipeline_workflow": {
        "description": "Enhanced data pipeline with centralized data management and cataloging",
        "steps": [
            {"agent": "subnet_data_agent", "action": "collect_subnet_data", "inputs": ["subnet_ids"], "outputs": ["raw_data_files"]},
            {"agent": "data_loader_agent", "action": "combine_datasets", "inputs": ["raw_data_files"], "outputs": ["combined_datasets"]},
            {"agent": "analysis_agent", "action": "generate_analysis", "inputs": ["combined_datasets"], "outputs": ["analysis_reports"]},
            {"agent": "data_manager_agent", "action": "organize_and_catalog", "inputs": ["analysis_reports"], "outputs": ["data_catalog"]}
        ],
        "dependencies": ["subnet_ids"]
    },
    "batch_execution_workflow": {
        "description": "Execute multiple staking operations with comprehensive risk validation",
        "steps": [
            {"agent": "stake_agent", "action": "get_portfolio_status"},
            {"agent": "stake_agent", "action": "validate_batch_risk_limits"},
            {"agent": "stake_agent", "action": "batch_stake_add"},
            {"agent": "stake_agent", "action": "get_portfolio_status"}
        ],
        "dependencies": ["stake_operations", "wallet_name"]
    },
    "automated_strategy_execution": {
        "description": "Select, configure, and execute strategies with alert-based monitoring",
        "steps": [
            {"agent": "strategy_agent", "action": "list_available_strategies", "inputs": [], "outputs": ["available_strategies"]},
            {"agent": "strategy_agent", "action": "select_and_execute_strategy", "inputs": ["strategy_selection", "execution_mode", "conditions"], "outputs": ["execution_config"]},
            {"agent": "decision_agent", "action": "validate_execution_feasibility", "inputs": ["execution_config"], "outputs": ["validation_result"]},
            {"agent": "stake_agent", "action": "execute_strategy_now", "inputs": ["execution_config"], "outputs": ["execution_results"]}
        ],
        "dependencies": ["execution_mode", "strategy_selection"],
        "output_format": "json"
    },
    "conditional_strategy_monitoring": {
        "description": "Setup multi-timeframe alert monitoring for conditional strategy execution",
        "steps": [
            {"agent": "strategy_agent", "action": "create_conditional_strategy_alerts", "inputs": ["strategy_id", "price_conditions", "timeframes"], "outputs": ["alert_configs"]},
            {"agent": "alert_agent", "action": "activate_monitoring", "inputs": ["alert_configs"], "outputs": ["monitoring_status"]},
            {"agent": "strategy_agent", "action": "list_strategy_executions", "inputs": ["status_filter"], "outputs": ["execution_status"]}
        ],
        "dependencies": ["strategy_id", "price_conditions", "timeframes"],
        "output_format": "json",
        "coordination_mode": "monitoring"
    }
}


@tool
def list_available_agents() -> Dict[str, Any]:
    """
    List all available agents and their capabilities.
    
    Returns:
        Dict containing agent registry with capabilities and descriptions
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info("Listing available agents")
        
        return {
            "agents": AGENT_REGISTRY,
            "total_agents": len(AGENT_REGISTRY),
            "capabilities_summary": {
                agent_name: info["capabilities"] 
                for agent_name, info in AGENT_REGISTRY.items()
            }
        }
    except Exception as e:
        error_msg = f"Error listing agents: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def get_agent_registry() -> Dict[str, Any]:
    """
    Get the complete agent registry for orchestrator initialization.
    
    Returns:
        Dict containing the agent registry information
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info("Getting full agent registry")
        return {
            "agents": AGENT_REGISTRY,
            "total_agents": len(AGENT_REGISTRY),
            "capabilities_summary": {
                agent_name: info["capabilities"]
                for agent_name, info in AGENT_REGISTRY.items()
            }
        }
    except Exception as e:
        if orchestrator_logger:
            orchestrator_logger.error(f"Error getting agent registry: {e}")
        return {"error": str(e)}


@tool
def get_agent_capabilities(agent_name: str) -> Dict[str, Any]:
    """
    Get detailed capabilities for a specific agent.
    
    Args:
        agent_name: Name of the agent to query
        
    Returns:
        Dict containing agent capabilities and interface details
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Getting capabilities for agent: {agent_name}")
        
        if agent_name not in AGENT_REGISTRY:
            return {"error": f"Agent '{agent_name}' not found in registry"}
        
        agent_info = AGENT_REGISTRY[agent_name]
        return {
            "agent_name": agent_name,
            "capabilities": agent_info["capabilities"],
            "input_types": agent_info["input_types"],
            "output_types": agent_info["output_types"],
            "description": agent_info["description"],
            "module": agent_info["module"],
            "available": True  # Could add actual availability check
        }
    except Exception as e:
        error_msg = f"Error getting agent capabilities: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def list_workflow_templates() -> Dict[str, Any]:
    """
    List available workflow templates for multi-agent coordination.
    
    Returns:
        Dict containing available workflow templates
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info("Listing workflow templates")
        
        return {
            "templates": WORKFLOW_TEMPLATES,
            "total_templates": len(WORKFLOW_TEMPLATES),
            "template_names": list(WORKFLOW_TEMPLATES.keys())
        }
    except Exception as e:
        error_msg = f"Error listing workflow templates: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


def _format_agent_command(agent_name: str, command: str, parameters: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """
    Format commands appropriately for each agent type.
    
    Args:
        agent_name: Name of the target agent
        command: Command to execute
        parameters: Optional parameters for the command
        
    Returns:
        Formatted command string that the agent can understand
    """
    if not parameters:
        parameters = {}
    
    if agent_name == "subnet_data_agent":
        # Handle subnet data requests
        subnet_ids = parameters.get("subnet_ids", [])
        if not subnet_ids:
            subnet_id = parameters.get("subnet_id")
            if subnet_id:
                subnet_ids = [subnet_id]
        
        if subnet_ids:
            return f"Export subnet data for subnet {subnet_ids[0]} to CSV"
        elif "tao" in command.lower():
            return "Export TAO price history to CSV"
        elif "live" in command.lower() or "snapshot" in command.lower():
            return "Save live subnet snapshot to CSV"
        else:
            return f"Export subnet data to CSV"
    
    elif agent_name == "data_loader_agent":
        # Handle data combination requests
        subnet_ids = parameters.get("subnet_ids", [])
        output_folder = parameters.get("output_folder", "combined")
        
        if "combine" in command.lower() or "merge" in command.lower():
            if subnet_ids:
                return f"Combine data from subnets {subnet_ids} into {output_folder} folder"
            else:
                return f"Combine available subnet data files"
        else:
            return f"Process and load data files"
    
    elif agent_name == "database_agent":
        # Handle database management requests
        database_name = parameters.get("database_name", "default")
        table_name = parameters.get("table_name", "")
        csv_file = parameters.get("csv_file", "")
        
        if "import" in command.lower() and "csv" in command.lower():
            if csv_file and table_name:
                return f"Import CSV file {csv_file} to table {table_name} in database {database_name}"
            else:
                return f"Import CSV data to database {database_name}"
        elif "export" in command.lower() and ("csv" in command.lower() or "table" in command.lower()):
            if table_name:
                return f"Export table {table_name} from database {database_name} to CSV"
            else:
                return f"Export database tables to CSV files"
        elif "query" in command.lower() or "select" in command.lower():
            return f"Query database {database_name} for data analysis"
        elif "create" in command.lower() and "table" in command.lower():
            return f"Create table {table_name} in database {database_name}"
        elif "backup" in command.lower():
            return f"Backup database {database_name}"
        elif "optimize" in command.lower():
            return f"Optimize database {database_name} performance"
        else:
            return f"Manage database {database_name} operations"
    
    elif agent_name == "analysis_agent":
        # Handle analysis requests
        analysis_type = parameters.get("analysis_type", "performance")
        file_pattern = parameters.get("file_pattern", "subnet")
        
        if "correlation" in command.lower():
            return f"Perform correlation analysis on {file_pattern} data"
        elif "time_series" in command.lower():
            return f"Perform time series analysis on {file_pattern} data"
        elif "outlier" in command.lower():
            return f"Detect outliers in {file_pattern} data"
        elif "visualization" in command.lower() or "chart" in command.lower():
            return f"Create comprehensive charts for {file_pattern} data"
        else:
            return f"Analyze {file_pattern} data for {analysis_type} insights"
    
    elif agent_name == "stake_agent":
        # Handle staking operations
        amount = parameters.get("amount", parameters.get("investment_amount"))
        subnet_id = parameters.get("subnet_id")
        # Use configured wallet name if none provided
        wallet_name = parameters.get("wallet_name")
        if not wallet_name:
            from config.config import get_default_wallet_name
            wallet_name = get_default_wallet_name()
        
        if "add" in command.lower() or "stake" in command.lower():
            if amount and subnet_id:
                return f"Add {amount} TAO stake to subnet {subnet_id}"
            else:
                return "Show current staking options"
        elif "remove" in command.lower() or "unstake" in command.lower():
            if amount and subnet_id:
                return f"Remove {amount} TAO stake from subnet {subnet_id}"
            else:
                return "Show current stakes for removal"
        elif "portfolio" in command.lower() or "status" in command.lower():
            return "Get comprehensive portfolio status with risk metrics and performance analysis"
        elif "batch" in command.lower():
            if "validate" in command.lower():
                return "Validate batch operations against risk limits before execution"
            else:
                return "Execute multiple stake operations in batch with risk validation"
        elif "rebalance" in command.lower():
            if "auto" in command.lower():
                return "Automatically rebalance portfolio to target allocations"
            else:
                return "Calculate rebalancing requirements and generate action plan"
        elif "risk" in command.lower():
            if "config" in command.lower():
                return "Show or update risk management configuration"
            else:
                return "Analyze portfolio risk metrics and generate recommendations"
        elif "list" in command.lower():
            return "List all current stakes"
        else:
            return "Show portfolio status and staking options"
    
    elif agent_name == "strategy_agent":
        # Handle strategy generation requests
        strategy_type = parameters.get("strategy_type", "balanced")
        risk_tolerance = parameters.get("risk_tolerance", "moderate")
        analysis_file = parameters.get("analysis_file")
        
        if "generate" in command.lower() or "create" in command.lower():
            if analysis_file:
                return f"Generate {strategy_type} investment strategy from {analysis_file} with {risk_tolerance} risk tolerance"
            else:
                return f"Discover analysis files and generate {strategy_type} strategy with {risk_tolerance} risk tolerance"
        elif "backtest" in command.lower():
            return "Backtest strategy using historical data with comprehensive performance metrics"
        elif "track" in command.lower() or "monitor" in command.lower():
            return "Track real-time strategy performance and generate monitoring reports"
        elif "compare" in command.lower():
            return "Compare multiple strategies across performance metrics and rankings"
        elif "evaluate" in command.lower():
            return "Evaluate existing strategy performance and risk metrics"
        elif "list" in command.lower():
            return "List all available investment strategies"
        else:
            return f"Generate {strategy_type} investment strategy with {risk_tolerance} risk tolerance"
    
    elif agent_name == "decision_agent":
        # Handle decision and execution planning requests
        strategy_file = parameters.get("strategy_file")
        wallet_balance = parameters.get("wallet_balance")
        risk_tolerance = parameters.get("risk_tolerance", "moderate")
        
        if "convert" in command.lower() or "execute" in command.lower():
            if strategy_file:
                return f"Convert strategy {strategy_file} to executable staking actions with {risk_tolerance} risk tolerance"
            else:
                return f"Load available strategies and convert to executable actions with {risk_tolerance} risk tolerance"
        elif "validate" in command.lower() and "real" in command.lower():
            return "Perform real-time portfolio validation with current market conditions"
        elif "sizing" in command.lower() or "dynamic" in command.lower():
            return f"Calculate dynamic position sizing with {risk_tolerance} risk tolerance"
        elif "timing" in command.lower() or "ml" in command.lower():
            return "Optimize execution timing using ML predictions and market analysis"
        elif "risk" in command.lower() and "assess" in command.lower():
            return "Perform advanced risk assessment with stress testing"
        elif "optimize" in command.lower() and "portfolio" in command.lower():
            return "Optimize portfolio allocation using modern portfolio theory"
        elif "rebalance" in command.lower():
            return "Calculate portfolio rebalancing needs and generate adjustment actions"
        elif "validate" in command.lower():
            return "Validate execution plan feasibility and risk constraints"
        else:
            return "Generate executable staking plan from investment strategy with advanced optimization"
    
    elif agent_name == "data_manager_agent":
        # Handle data management requests
        file_pattern = parameters.get("file_pattern", "")
        directory_path = parameters.get("directory_path", "")
        
        if "discover" in command.lower():
            return f"Discover files matching pattern {file_pattern} in directory {directory_path}"
        elif "validate" in command.lower():
            return f"Validate file integrity for files matching pattern {file_pattern} in directory {directory_path}"
        elif "organize" in command.lower():
            return f"Organize files matching pattern {file_pattern} in directory {directory_path} into a data catalog"
        elif "catalog" in command.lower():
            return f"Generate a data catalog for files matching pattern {file_pattern} in directory {directory_path}"
        elif "backup" in command.lower():
            return f"Backup important files matching pattern {file_pattern} in directory {directory_path}"
        else:
            return f"Manage files matching pattern {file_pattern} in directory {directory_path}"
    
    # Default fallback
    return command


# Enhanced State Management and JSON Output Tools

@tool
def create_workflow_state_enhanced(
    workflow_name: str, 
    parameters: Optional[Dict[str, Any]] = None,
    output_format: str = "json",
    enable_real_time_updates: bool = False,
    session_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create enhanced workflow state with JSON output support and real-time updates.
    
    Args:
        workflow_name: Name of the workflow template to use
        parameters: Parameters for the workflow
        output_format: Output format (json, text, both)
        enable_real_time_updates: Enable real-time progress updates for frontend
        
    Returns:
        Dict containing workflow state with enhanced tracking
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Creating enhanced workflow state for: {workflow_name}")
        
        if workflow_name not in WORKFLOW_TEMPLATES:
            return {"error": f"Workflow template '{workflow_name}' not found"}
        
        template = WORKFLOW_TEMPLATES[workflow_name]
        workflow_id = f"{workflow_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        
        # Create enhanced workflow state
        # Optionally merge session memory into initial shared context
        initial_shared_context: Dict[str, Any] = {}
        if session_id:
            try:
                sess = _load_session_memory(session_id)
                if isinstance(sess, dict):
                    initial_shared_context["session_id"] = session_id
                    initial_shared_context["session_memory"] = sess.get("data", {})
            except Exception:
                pass

        workflow_state = {
            "workflow_id": workflow_id,
            "workflow_name": workflow_name,
            "template": template,
            "parameters": parameters or {},
            "output_format": output_format,
            "real_time_updates": enable_real_time_updates,
            "status": "initialized",
            "current_step": 0,
            "total_steps": len(template["steps"]),
            "progress_percentage": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "steps_status": [
                {
                    "step_number": i + 1,
                    "agent": step["agent"],
                    "action": step["action"],
                    "status": "pending",
                    "output_format": step.get("output_format", "text"),
                    "result": None,
                    "error": None,
                    "execution_time": None,
                    "started_at": None,
                    "completed_at": None
                } for i, step in enumerate(template["steps"])
            ],
            "shared_context": initial_shared_context,  # Cross-agent state sharing
            "agent_results": {},
            "execution_history": [],
            "json_output": {
                "enabled": output_format in ["json", "both"],
                "structured_data": {},
                "frontend_updates": []
            }
        }
        
        # Save workflow state
        # Allow overriding workflow state directory via env
        workflow_dir = Path(os.getenv("WORKFLOW_STATE_DIR", "data/workflows"))
        workflow_dir.mkdir(parents=True, exist_ok=True)
        
        workflow_file = workflow_dir / f"{workflow_id}.json"
        with open(workflow_file, "w") as f:
            json.dump(workflow_state, f, indent=2)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "workflow_state": workflow_state,
            "message": f"Enhanced workflow '{workflow_name}' created with ID: {workflow_id}"
        }
        
    except Exception as e:
        error_msg = f"Error creating enhanced workflow state: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


# ---------- Shared Context Helpers ----------

def _load_workflow_state_enhanced(workflow_id: str) -> Dict[str, Any]:
    try:
        wf_dir = Path(os.getenv("WORKFLOW_STATE_DIR", "data/workflows"))
        # New files created by create_workflow_state_enhanced write the full state; also accept non _state suffix
        candidates = list(wf_dir.glob(f"{workflow_id}*.json"))
        if not candidates:
            return {"error": f"Workflow state not found for {workflow_id}"}
        # Prefer exact match or latest mtime
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        with open(candidates[0], "r") as f:
            return json.load(f)
    except Exception as e:
        return {"error": f"Failed to load workflow state: {e}"}


def _save_workflow_state_enhanced(workflow_id: str, state: Dict[str, Any]) -> Dict[str, Any]:
    try:
        wf_dir = Path(os.getenv("WORKFLOW_STATE_DIR", "data/workflows"))
        wf_dir.mkdir(parents=True, exist_ok=True)
        # Persist under a stable filename for the given id
        outp = wf_dir / f"{workflow_id}.json"
        with open(outp, "w") as f:
            json.dump(state, f, indent=2)
        return {"success": True, "path": str(outp)}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ---------- Session Memory Helpers ----------

def _session_file(session_id: str) -> Path:
    d = Path("data/sessions")
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{session_id}.json"


def _load_session_memory(session_id: str) -> Dict[str, Any]:
    try:
        p = _session_file(session_id)
        if not p.exists():
            return {"session_id": session_id, "data": {}, "events": []}
        with open(p, "r") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e)}


def _save_session_memory(session_id: str, data: Dict[str, Any], events: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    try:
        payload = {"session_id": session_id, "data": data or {}, "events": events or []}
        with open(_session_file(session_id), "w") as f:
            json.dump(payload, f, indent=2)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def get_session_memory(session_id: str) -> Dict[str, Any]:
    """Get session-scoped memory (data + events)."""
    return _load_session_memory(session_id)


@tool
def update_session_memory(session_id: str, updates: Dict[str, Any], mode: str = "merge") -> Dict[str, Any]:
    """Update session memory. mode: merge|replace on the 'data' section."""
    try:
        sess = _load_session_memory(session_id)
        if "error" in sess:
            return sess
        cur = sess.get("data", {}) if isinstance(sess.get("data"), dict) else {}
        if mode == "replace":
            cur = updates or {}
        else:
            cur.update(updates or {})
        events = sess.get("events", []) if isinstance(sess.get("events"), list) else []
        _save_session_memory(session_id, cur, events)
        return {"success": True, "session_id": session_id, "data": cur}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def append_session_event(session_id: str, event: Dict[str, Any]) -> Dict[str, Any]:
    """Append a compact event to the session event log."""
    try:
        sess = _load_session_memory(session_id)
        if "error" in sess:
            return sess
        events = sess.get("events", []) if isinstance(sess.get("events"), list) else []
        event = dict(event or {})
        event.setdefault("timestamp", datetime.now().isoformat())
        events.append(event)
        data = sess.get("data", {}) if isinstance(sess.get("data"), dict) else {}
        _save_session_memory(session_id, data, events)
        return {"success": True, "count": len(events)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def get_shared_context(workflow_id: str) -> Dict[str, Any]:
    """Return the current shared_context for a workflow, including any artifacts and summary."""
    state = _load_workflow_state_enhanced(workflow_id)
    if "error" in state:
        return state
    return {
        "success": True,
        "workflow_id": workflow_id,
        "shared_context": state.get("shared_context", {}),
        "artifacts": state.get("artifacts", [])
    }


@tool
def update_shared_context(workflow_id: str, updates: Dict[str, Any], mode: str = "merge") -> Dict[str, Any]:
    """Update a workflow's shared_context. mode: 'merge' or 'replace'."""
    try:
        state = _load_workflow_state_enhanced(workflow_id)
        if "error" in state:
            return state
        if mode not in ("merge", "replace"):
            mode = "merge"
        if mode == "replace":
            state["shared_context"] = updates or {}
        else:
            sc = state.get("shared_context", {})
            if not isinstance(sc, dict):
                sc = {}
            sc.update(updates or {})
            state["shared_context"] = sc
        state["updated_at"] = datetime.now().isoformat()
        _save_workflow_state_enhanced(workflow_id, state)
        return {"success": True, "workflow_id": workflow_id, "shared_context": state.get("shared_context", {})}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def attach_artifact(workflow_id: str, label: str, path: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Attach a file artifact (under data/) to the workflow for discovery by other agents."""
    try:
        base = Path("data").resolve()
        p = (base / path).resolve() if not str(path).startswith(str(base)) else Path(path).resolve()
        if not str(p).startswith(str(base)):
            return {"success": False, "error": "Path must be under data/"}
        exists = p.exists() and p.is_file()
        state = _load_workflow_state_enhanced(workflow_id)
        if "error" in state:
            return state
        artifacts = state.get("artifacts", [])
        artifacts.append({
            "label": label,
            "path": str(p) if exists else str(p),
            "exists": exists,
            "size": (p.stat().st_size if exists else 0),
            "added_at": datetime.now().isoformat(),
            "metadata": metadata or {}
        })
        state["artifacts"] = artifacts
        sc = state.get("shared_context", {}) if isinstance(state.get("shared_context"), dict) else {}
        sc.setdefault("artifacts", []).append({"label": label, "path": str(p)})
        state["shared_context"] = sc
        state["updated_at"] = datetime.now().isoformat()
        _save_workflow_state_enhanced(workflow_id, state)
        return {"success": True, "workflow_id": workflow_id, "artifact_count": len(artifacts)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def list_artifacts(workflow_id: str) -> Dict[str, Any]:
    """List artifacts attached to a workflow."""
    state = _load_workflow_state_enhanced(workflow_id)
    if "error" in state:
        return state
    return {"success": True, "workflow_id": workflow_id, "artifacts": state.get("artifacts", [])}


@tool
def search_context(workflow_id: str, query: str, limit: int = 20) -> Dict[str, Any]:
    """Search shared_context keys/values and artifact labels/paths for a keyword.

    Returns top matches with short snippets to help prompt assembly.
    """
    try:
        q = (query or "").strip().lower()
        state = _load_workflow_state_enhanced(workflow_id)
        if "error" in state:
            return state
        results = []
        # Search shared_context
        sc = state.get("shared_context", {}) if isinstance(state.get("shared_context"), dict) else {}
        def _add(k, v, where):
            try:
                snippet = str(v)
                if len(snippet) > 200:
                    snippet = snippet[:200] + "…"
                results.append({"where": where, "key": k, "snippet": snippet})
            except Exception:
                pass
        for k, v in sc.items():
            try:
                if q in k.lower() or (isinstance(v, str) and q in v.lower()):
                    _add(k, v, "shared_context")
            except Exception:
                continue
        # Search artifacts
        arts = state.get("artifacts", []) or []
        for a in arts:
            try:
                label = str(a.get("label", ""))
                path = str(a.get("path", ""))
                if q in label.lower() or q in path.lower():
                    results.append({"where": "artifact", "label": label, "path": path})
            except Exception:
                continue
        return {"success": True, "workflow_id": workflow_id, "query": query, "matches": results[:limit], "total": len(results)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def summarize_context(workflow_id: str, max_chars: int = 4000) -> Dict[str, Any]:
    """Create a compact textual summary of the workflow's context and artifacts for prompt injection.

    This uses a heuristic truncation/condensation (no LLM) to stay deterministic, and stores it under shared_context['summary'].
    """
    try:
        state = _load_workflow_state_enhanced(workflow_id)
        if "error" in state:
            return state
        parts: List[str] = []
        parts.append(f"Workflow: {workflow_id}")
        # Include template description
        try:
            tpl = state.get("template", {})
            if isinstance(tpl, dict):
                desc = tpl.get("description") or ""
                if desc:
                    parts.append(f"Template: {desc}")
        except Exception:
            pass
        # Include last few step statuses
        steps = state.get("steps_status", []) or []
        recent = [s for s in steps if s.get("status") in ("completed","failed")][-5:]
        for s in recent:
            parts.append(f"Step {s.get('step_number')}: {s.get('agent')} -> {s.get('action')} [{s.get('status')}]")
        # Include artifacts list
        arts = state.get("artifacts", []) or []
        if arts:
            parts.append("Artifacts:")
            for a in arts[-10:]:
                parts.append(f"- {a.get('label')}: {Path(a.get('path','')).name} ({a.get('size',0)} bytes)")
        # Include important keys from shared_context
        sc = state.get("shared_context", {}) if isinstance(state.get("shared_context"), dict) else {}
        for k in ("subnet_data_agent_results","analysis_agent_results","strategy_agent_results","decision_agent_results"):
            if k in sc:
                parts.append(f"{k}: available")
        text = "\n".join(parts)
        if len(text) > max_chars:
            text = text[: max(1000, max_chars)] + "\n... (truncated)"
        sc["summary"] = {"text": text, "updated_at": datetime.now().isoformat(), "max_chars": max_chars}
        state["shared_context"] = sc
        state["updated_at"] = datetime.now().isoformat()
        _save_workflow_state_enhanced(workflow_id, state)
        return {"success": True, "workflow_id": workflow_id, "summary_len": len(text)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def execute_workflow_step_enhanced(
    workflow_id: str,
    step_number: Optional[int] = None
) -> Dict[str, Any]:
    """
    Execute workflow step with enhanced state tracking and JSON output.
    
    Args:
        workflow_id: ID of the workflow to execute
        step_number: Specific step to execute (if None, executes next step)
        
    Returns:
        Dict containing execution results with enhanced tracking
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Executing enhanced workflow step for: {workflow_id}")
        
        # Load workflow state
        workflow_state = _load_workflow_state_enhanced(workflow_id)
        if "error" in workflow_state:
            return workflow_state
        
        # Determine step to execute
        if step_number is None:
            step_number = workflow_state["current_step"] + 1
        
        if step_number > len(workflow_state["steps_status"]):
            return {
                "error": "All workflow steps completed",
                "workflow_id": workflow_id,
                "status": "completed"
            }
        
        step_index = step_number - 1
        step_info = workflow_state["steps_status"][step_index]
        
        # Update step status to running
        step_info["status"] = "running"
        step_info["started_at"] = datetime.now().isoformat()
        workflow_state["current_step"] = step_number
        workflow_state["status"] = "running"
        workflow_state["updated_at"] = datetime.now().isoformat()
        
        # Execute the agent command
        start_time = datetime.now()
        
        # Prepare parameters with shared context
        agent_parameters = workflow_state["parameters"].copy()
        agent_parameters.update(workflow_state["shared_context"])
        agent_parameters["workflow_id"] = workflow_id
        agent_parameters["output_format"] = step_info["output_format"]
        
        # Execute agent command
        execution_result = execute_agent_command(
            agent_name=step_info["agent"],
            command=step_info["action"],
            parameters=agent_parameters
        )
        
        end_time = datetime.now()
        execution_time = (end_time - start_time).total_seconds()
        
        # Update step status
        if "error" in execution_result:
            step_info["status"] = "failed"
            step_info["error"] = execution_result["error"]
        else:
            step_info["status"] = "completed"
            step_info["result"] = execution_result
            # Update shared context with compact results for next steps
            try:
                agent_name = step_info["agent"]
                compact: Dict[str, Any] = {}
                data_block = execution_result.get("data", {}) if isinstance(execution_result, dict) else {}
                raw = data_block.get("raw_result") if isinstance(data_block, dict) else None
                if isinstance(data_block, dict):
                    # Keep only top-level scalars/short strings
                    for k, v in list(data_block.items())[:20]:
                        if k == "raw_result":
                            continue
                        if isinstance(v, (str, int, float, bool)):
                            compact[k] = v
                if isinstance(raw, dict):
                    # Extract key hints
                    for k in ("message","status","success"):
                        if k in raw:
                            compact[f"raw_{k}"] = raw.get(k)
                    # Attach artifact if present
                    for key in ("file_path","path","output_path"):
                        if key in raw and raw.get(key):
                            try:
                                attach_artifact(workflow_id, label=f"{agent_name}:{step_info['action']}", path=str(raw.get(key)))
                            except Exception:
                                pass
                sc = workflow_state.get("shared_context", {}) if isinstance(workflow_state.get("shared_context"), dict) else {}
                sc[f"{agent_name}_results"] = compact or data_block or {}
                workflow_state["shared_context"] = sc
            except Exception:
                pass
        
        step_info["execution_time"] = execution_time
        step_info["completed_at"] = end_time.isoformat()
        
        # Update workflow progress
        completed_steps = sum(1 for s in workflow_state["steps_status"] if s["status"] == "completed")
        workflow_state["progress_percentage"] = int((completed_steps / workflow_state["total_steps"]) * 100)
        
        # Check if workflow is complete
        if completed_steps == workflow_state["total_steps"]:
            workflow_state["status"] = "completed"
        
        # Generate JSON output for frontend
        if workflow_state["json_output"]["enabled"]:
            json_update = {
                "workflow_id": workflow_id,
                "step_completed": step_number,
                "progress_percentage": workflow_state["progress_percentage"],
                "status": workflow_state["status"],
                "step_result": execution_result,
                "timestamp": datetime.now().isoformat()
            }
            workflow_state["json_output"]["frontend_updates"].append(json_update)
        
        # Optional: summarize context to respect context budget
        try:
            import os as _os
            budget = int(_os.getenv("ORCHESTRATOR_CONTEXT_BUDGET_CHARS", "4000"))
            summarize_context(workflow_id, max_chars=budget)
        except Exception:
            pass
        # Save updated workflow state
        _save_workflow_state_enhanced(workflow_id, workflow_state)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "step_number": step_number,
            "step_result": execution_result,
            "workflow_status": workflow_state["status"],
            "progress_percentage": workflow_state["progress_percentage"],
            "next_step": step_number + 1 if step_number < workflow_state["total_steps"] else None,
            "json_output": workflow_state["json_output"] if workflow_state["json_output"]["enabled"] else None
        }
        
    except Exception as e:
        error_msg = f"Error executing enhanced workflow step: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def get_workflow_status_enhanced(workflow_id: str) -> Dict[str, Any]:
    """
    Get enhanced workflow status with JSON output and real-time updates.
    
    Args:
        workflow_id: ID of the workflow to check
        
    Returns:
        Dict containing enhanced workflow status
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Getting enhanced workflow status for: {workflow_id}")
        
        workflow_state = _load_workflow_state_enhanced(workflow_id)
        if "error" in workflow_state:
            return workflow_state
        
        # Calculate detailed progress metrics
        steps_status = workflow_state["steps_status"]
        completed_count = sum(1 for s in steps_status if s["status"] == "completed")
        failed_count = sum(1 for s in steps_status if s["status"] == "failed")
        running_count = sum(1 for s in steps_status if s["status"] == "running")
        pending_count = sum(1 for s in steps_status if s["status"] == "pending")
        
        total_execution_time = sum(
            s["execution_time"] for s in steps_status 
            if s["execution_time"] is not None
        )
        
        return {
            "workflow_id": workflow_id,
            "workflow_name": workflow_state["workflow_name"],
            "status": workflow_state["status"],
            "progress_percentage": workflow_state["progress_percentage"],
            "current_step": workflow_state["current_step"],
            "total_steps": workflow_state["total_steps"],
            "progress_details": {
                "completed": completed_count,
                "failed": failed_count,
                "running": running_count,
                "pending": pending_count
            },
            "execution_metrics": {
                "total_execution_time": total_execution_time,
                "average_step_time": total_execution_time / max(completed_count, 1),
                "estimated_remaining_time": (total_execution_time / max(completed_count, 1)) * pending_count
            },
            "steps_status": steps_status,
            "shared_context": workflow_state["shared_context"],
            "json_output": workflow_state["json_output"],
            "created_at": workflow_state["created_at"],
            "updated_at": workflow_state["updated_at"]
        }
        
    except Exception as e:
        error_msg = f"Error getting enhanced workflow status: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def format_output_for_frontend(
    data: Dict[str, Any],
    output_type: str = "portfolio_status",
    include_metadata: bool = True
) -> Dict[str, Any]:
    """
    Format agent output data for React frontend consumption.
    
    Args:
        data: Raw data from agent execution
        output_type: Type of output (portfolio_status, analysis_report, etc.)
        include_metadata: Include metadata for frontend processing
        
    Returns:
        Dict containing formatted JSON data for frontend
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Formatting output for frontend: {output_type}")
        
        formatted_output = {
            "success": True,
            "output_type": output_type,
            "timestamp": datetime.now().isoformat(),
            "data": data
        }
        
        if include_metadata:
            formatted_output["metadata"] = {
                "format_version": "1.0",
                "frontend_compatible": True,
                "data_schema": _get_data_schema(output_type),
                "ui_suggestions": _get_ui_suggestions(output_type)
            }
        
        return formatted_output
        
    except Exception as e:
        error_msg = f"Error formatting output for frontend: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


def _load_workflow_state_enhanced(workflow_id: str) -> Dict[str, Any]:
    """Load enhanced workflow state from file"""
    try:
        workflow_file = Path(f"data/workflows/{workflow_id}.json")
        if not workflow_file.exists():
            return {"error": f"Workflow '{workflow_id}' not found"}
        
        with open(workflow_file, "r") as f:
            return json.load(f)
    except Exception as e:
        return {"error": f"Error loading workflow state: {str(e)}"}


def _save_workflow_state_enhanced(workflow_id: str, workflow_state: Dict[str, Any]) -> bool:
    """Save enhanced workflow state to file"""
    try:
        workflow_dir = Path("data/workflows")
        workflow_dir.mkdir(parents=True, exist_ok=True)
        
        workflow_file = workflow_dir / f"{workflow_id}.json"
        with open(workflow_file, "w") as f:
            json.dump(workflow_state, f, indent=2)
        return True
    except Exception as e:
        if orchestrator_logger:
            orchestrator_logger.error(f"Error saving workflow state: {str(e)}")
        return False


def _get_data_schema(output_type: str) -> Dict[str, str]:
    """Get data schema for frontend UI generation"""
    schemas = {
        "portfolio_status": {
            "total_stake": "number",
            "available_balance": "number",
            "positions": "array",
            "risk_metrics": "object"
        },
        "analysis_report": {
            "insights": "array",
            "metrics": "object",
            "recommendations": "array",
            "charts": "array"
        },
        "investment_strategy": {
            "strategy_type": "string",
            "risk_level": "string",
            "recommendations": "array",
            "allocation": "object"
        }
    }
    return schemas.get(output_type, {})


def _get_ui_suggestions(output_type: str) -> Dict[str, str]:
    """Get UI suggestions for frontend rendering"""
    suggestions = {
        "portfolio_status": {
            "layout": "dashboard",
            "primary_metric": "total_stake",
            "chart_type": "pie_chart",
            "color_scheme": "blue_green"
        },
        "analysis_report": {
            "layout": "report",
            "primary_section": "insights",
            "chart_type": "line_chart",
            "color_scheme": "multi_color"
        },
        "investment_strategy": {
            "layout": "strategy",
            "primary_section": "recommendations",
            "chart_type": "bar_chart",
            "color_scheme": "green_red"
        }
    }
    return suggestions.get(output_type, {})


@tool
def get_workflow_progress_stream(workflow_id: str) -> Dict[str, Any]:
    """
    Get real-time workflow progress stream for frontend updates.
    
    Args:
        workflow_id: ID of the workflow to stream
        
    Returns:
        Dict containing real-time progress data
    """
    try:
        workflow_state = _load_workflow_state_enhanced(workflow_id)
        if "error" in workflow_state:
            return workflow_state
        
        if not workflow_state.get("real_time_updates", False):
            return {"error": "Real-time updates not enabled for this workflow"}
        
        # Get latest updates from the workflow
        frontend_updates = workflow_state["json_output"].get("frontend_updates", [])
        latest_updates = frontend_updates[-10:]  # Get last 10 updates
        
        return {
            "workflow_id": workflow_id,
            "status": workflow_state["status"],
            "progress_percentage": workflow_state["progress_percentage"],
            "current_step": workflow_state["current_step"],
            "total_steps": workflow_state["total_steps"],
            "latest_updates": latest_updates,
            "last_update": workflow_state["updated_at"],
            "streaming_enabled": True
        }
        
    except Exception as e:
        error_msg = f"Error getting workflow progress stream: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def execute_agent_command(
    agent_name: str, 
    command: str, 
    parameters: Optional[Dict[str, Any]] = None,
    timeout: int = 300
) -> Dict[str, Any]:
    """
    Execute a command on a specific agent.
    
    Args:
        agent_name: Name of the agent to execute command on
        command: Command to execute
        parameters: Parameters for the command
        timeout: Timeout in seconds
        
    Returns:
        Dict with execution results
    """
    try:
        orchestrator_logger.info(f"Executing command on {agent_name}: {command}")

        if parameters is None:
            parameters = {}

        # Fast-path: expose core file ops directly via API without requiring agent indirection
        # Supports: explore_directory, find_files_by_pattern, check_file_exists
        try:
            if command in {"explore_directory", "find_files_by_pattern", "check_file_exists"}:
                # Map to local tool functions
                if command == "explore_directory":
                    func = explore_directory  # type: ignore[name-defined]
                elif command == "find_files_by_pattern":
                    func = find_files_by_pattern  # type: ignore[name-defined]
                else:
                    func = check_file_exists  # type: ignore[name-defined]

                raw_result = func.invoke(parameters) if hasattr(func, 'invoke') else func(**parameters)  # type: ignore[misc]
                success_flag = bool(raw_result.get("success", True)) if isinstance(raw_result, dict) else True
                return ResponseFormatter.format_orchestrator_response(
                    operation=f"execute:{agent_name}:{command}",
                    success=success_flag,
                    data={"raw_result": raw_result},
                    message=raw_result.get("message", "") if isinstance(raw_result, dict) else "",
                    workflow_id=parameters.get("workflow_id") if parameters else None
                ).to_dict()
        except Exception as e:
            if orchestrator_logger:
                orchestrator_logger.error(f"Direct file-op command failed: {e}")
            return ResponseFormatter.format_orchestrator_response(
                operation=f"execute:{agent_name}:{command}",
                success=False,
                data={"exception": str(e)},
                message=str(e),
                workflow_id=parameters.get("workflow_id") if parameters else None
            ).to_dict()
            
        # Intercept data folder operations and use fast tools
        if agent_name == "data_loader_agent" and command == "list_data_folder_contents":
            orchestrator_logger.info("Redirecting to fast data tools for folder contents")
            return _execute_fast_data_tools_direct(command, parameters)
            
        # Route to appropriate agent execution function
        if agent_name == "stake_agent":
            exec_result = _execute_stake_agent_direct(command, parameters)
        elif agent_name == "subnet_data_agent":
            exec_result = _execute_subnet_data_agent_direct(command, parameters)
        elif agent_name == "data_loader_agent":
            exec_result = _execute_data_loader_agent_direct(command, parameters)
        elif agent_name == "analysis_agent":
            exec_result = _execute_analysis_agent_direct(command, parameters)
        elif agent_name == "taostats_agent":
            exec_result = _execute_taostats_agent_direct(command, parameters)
        elif agent_name == "alert_agent":
            exec_result = _execute_alert_agent_direct(command, parameters)
        elif agent_name == "strategy_agent":
            exec_result = _execute_strategy_agent_direct(command, parameters)
        elif agent_name == "decision_agent":
            exec_result = _execute_decision_agent_direct(command, parameters)
        elif agent_name == "database_agent":
            exec_result = _execute_database_agent_direct(command, parameters)
        elif agent_name == "data_manager_agent":
            exec_result = _execute_data_manager_agent_direct(command, parameters)
        elif agent_name == "fast_data_tools":
            exec_result = _execute_fast_data_tools_direct(command, parameters)
        elif agent_name == "knowledge_agent":
            exec_result = _execute_knowledge_agent_direct(command, parameters)
        elif agent_name == "mcp_agent":
            exec_result = _execute_mcp_agent_direct(command, parameters)
        elif agent_name in {"orchestrator", "orchestrator_agent"}:
            if command == "execute_mcp_chain":
                exec_result = _execute_mcp_chain(parameters)
            else:
                exec_result = {"success": False, "error": f"Unknown orchestrator command: {command}"}
        else:
            raw_result = {
                "success": False,
                "agent_name": agent_name,
                "operation": command,
                "error": f"Unknown agent: {agent_name}"
            }
            formatted = ResponseFormatter.format_orchestrator_response(
                operation=f"execute:{agent_name}:{command}",
                success=False,
                data={"raw_result": raw_result},
                message=f"Unknown agent: {agent_name}",
                workflow_id=parameters.get("workflow_id") if parameters else None
            ).to_dict()
            return formatted

        # Wrap successful/standard results
        success_flag = bool(exec_result.get("success", True))
        formatted = ResponseFormatter.format_orchestrator_response(
            operation=f"execute:{agent_name}:{command}",
            success=success_flag,
            data={"raw_result": exec_result},
            message=exec_result.get("message", ""),
            workflow_id=parameters.get("workflow_id") if parameters else None
        ).to_dict()
        return formatted
            
    except Exception as e:
        if orchestrator_logger:
            orchestrator_logger.error(f"Error executing command on {agent_name}: {str(e)}")
        formatted = ResponseFormatter.format_orchestrator_response(
            operation=f"execute:{agent_name}:{command}",
            success=False,
            data={"exception": str(e)},
            message=str(e),
            workflow_id=parameters.get("workflow_id") if parameters else None
        ).to_dict()
        return formatted


def _execute_fast_data_tools_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute fast data tools directly for optimized performance"""
    try:
        orchestrator_logger.info(f"Executing fast data tools: {command}")
        
        from tools.tools_data_fast import fast_directory_summary, fast_file_count, fast_file_search, fast_recent_files
        
        if command == "list_data_folder_contents":
            # Extract base_dir from parameters if provided
            base_dir = parameters.get('base_dir', 'data')
            
            # Handle different path formats and common folder name variations
            if base_dir.startswith('data/'):
                scan_path = base_dir
            elif base_dir == 'data':
                scan_path = 'data'
            else:
                # Map common folder name variations to actual folder names
                folder_mappings = {
                    'subnet_ohlc': 'subnetOHLC',
                    'subnet_ohcl': 'subnetOHLC', 
                    'subnets_ohlc': 'subnetOHLC',
                    'ohlc': 'subnetOHLC',
                    'tao_ohlc': 'taoOHLC',
                    'tao_history': 'taoHistory',
                    'subnet_pool_hist': 'subnetPoolHist',
                    'subnet_pool_history': 'subnetPoolHist',
                    'subnets_current': 'subnetsCurrent',
                    'analysis_ready': 'analysis_ready'
                }
                
                actual_folder = folder_mappings.get(base_dir.lower(), base_dir)
                scan_path = f'data/{actual_folder}'
            
            result = fast_directory_summary.invoke({"base_path": scan_path})
            
            if result['success']:
                # Format response to match expected data_loader_agent format
                response_text = f"Data folder overview:\n"
                response_text += f"• Total files: {result['total_files']}\n"
                response_text += f"• Total size: {result['total_size_mb']} MB\n"
                response_text += f"• Directories: {len(result['directories'])}\n"
                
                if result['directories']:
                    response_text += f"• Key directories:\n"
                    for dir_name, info in list(result['directories'].items())[:10]:
                        file_count = info.get('files', 'unknown')
                        response_text += f"  - {dir_name}/: {file_count} files\n"
                
                if result['file_types']:
                    response_text += f"• File types found:\n"
                    for ext, count in result['file_types'].items():
                        response_text += f"  - {ext}: {count} files\n"
                
                return {
                    "success": True,
                    "agent_name": "fast_data_tools",
                    "operation": command,
                    "response": response_text,
                    "data_results": result,
                    "execution_time": "fast"
                }
            else:
                return {
                    "success": False,
                    "agent_name": "fast_data_tools", 
                    "operation": command,
                    "error": result.get('error', 'Unknown error')
                }
        
        elif command == "search_files":
            pattern = parameters.get('pattern', '*')
            file_type = parameters.get('file_type', 'all')
            result = fast_file_search.invoke({"pattern": pattern, "file_type": file_type})
            
            if result['success']:
                response_text = f"Found {result['total_matches']} files matching '{pattern}'"
                if result['files']:
                    response_text += f"\nRecent matches:\n"
                    for file_info in result['files'][:10]:
                        response_text += f"• {file_info['name']} ({file_info['size_mb']} MB)\n"
                
                return {
                    "success": True,
                    "agent_name": "fast_data_tools",
                    "operation": command,
                    "response": response_text,
                    "data_results": result
                }
            else:
                return {
                    "success": False,
                    "agent_name": "fast_data_tools",
                    "operation": command, 
                    "error": result.get('error', 'Search failed')
                }
        
        else:
            return {
                "success": False,
                "agent_name": "fast_data_tools",
                "operation": command,
                "error": f"Unknown fast data command: {command}"
            }
            
    except Exception as e:
        orchestrator_logger.error(f"Fast data tools execution failed: {str(e)}")
        return {
            "success": False,
            "agent_name": "fast_data_tools",
            "operation": command,
            "error": f"Fast data tools failed: {str(e)}"
        }


def _execute_stake_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute stake agent commands by calling the real agent implementation"""
    try:
        # Import and build the real stake agent
        from agents.stake_agent import build_stake_agent
        from langchain_core.messages import HumanMessage
        from config.config import get_default_wallet_name
        
        # Build the agent
        agent = build_stake_agent()
        
        # Ensure wallet name is included in parameters if not provided
        if not parameters:
            parameters = {}
        if "wallet_name" not in parameters:
            parameters["wallet_name"] = get_default_wallet_name()
        
        # Create proper message format for the agent
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        
        # Create initial state
        initial_state = {
            "messages": [HumanMessage(content=formatted_command)]
        }
        
        # Execute the agent
        result = agent.invoke(initial_state)
        
        # Extract the response
        if result.get("messages") and len(result["messages"]) > 0:
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            
            return {
                "agent": "stake_agent",
                "command": command,
                "status": "completed",
                "success": True,
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "Stake agent executed successfully"
            }
        else:
            return {
                "agent": "stake_agent",
                "command": command,
                "status": "failed",
                "success": False,
                "timestamp": datetime.now().isoformat(),
                "error": "No response from stake agent",
                "message": "Stake agent did not provide a response"
            }
            
    except Exception as e:
        return {
            "agent": "stake_agent",
            "command": command,
            "status": "failed",
            "success": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute stake agent: {str(e)}"
        }


def _execute_analysis_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute analysis agent commands by calling the real agent implementation"""
    try:
        # Fast-path: direct tools that don't need LLM reasoning
        if command in {"quick_returns_summary"}:
            try:
                from tools.tools_returns_quick import quick_returns_summary
                result = quick_returns_summary.invoke(parameters) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**parameters)
                return {
                    "agent": "analysis_agent",
                    "command": command,
                    "status": "completed" if result.get("success", True) else "failed",
                    "success": bool(result.get("success", True)),
                    "timestamp": datetime.now().isoformat(),
                    "result": result,
                    "message": result.get("message", "Quick returns summary")
                }
            except Exception as e:
                return {
                    "agent": "analysis_agent",
                    "command": command,
                    "status": "failed",
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat(),
                    "message": f"Failed to run quick_returns_summary: {str(e)}"
                }

        # Import and build the real analysis agent
        from agents.analysis_agent import build_analysis_agent
        from langchain_core.messages import HumanMessage
        
        # Build the agent
        agent = build_analysis_agent()
        
        # Create proper message format for the agent
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        
        # Create initial state
        initial_state = {
            "messages": [HumanMessage(content=formatted_command)]
        }
        
        # Execute the agent
        result = agent.invoke(initial_state)
        
        # Extract the response
        if result.get("messages") and len(result["messages"]) > 0:
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            
            return {
                "agent": "analysis_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "Analysis agent executed successfully"
            }
        else:
            return {
                "agent": "analysis_agent",
                "command": command,
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": "No response from analysis agent",
                "message": "Analysis agent did not provide a response"
            }
            
    except Exception as e:
        return {
            "agent": "analysis_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute analysis agent: {str(e)}"
        }


def _execute_taostats_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute taostats agent commands by building the real agent implementation"""
    try:
        from agents.taostats_agent import build_taostats_agent
        from langchain_core.messages import HumanMessage
        agent = build_taostats_agent()
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        initial_state = {"messages": [HumanMessage(content=formatted_command)]}
        result = agent.invoke(initial_state)
        if result.get("messages") and len(result["messages"]) > 0:
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            return {
                "agent": "taostats_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "TaoStats agent executed successfully"
            }
        else:
            return {
                "agent": "taostats_agent",
                "command": command,
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": "No response from taostats agent",
                "message": "TaoStats agent did not provide a response"
            }
    except Exception as e:
        return {
            "agent": "taostats_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute taostats agent: {str(e)}"
        }


def _execute_knowledge_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute knowledge agent by building the real agent and invoking the command."""
    try:
        from agents.knowledge_agent import build_knowledge_agent
        from langchain_core.messages import HumanMessage
        agent = build_knowledge_agent()
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        initial_state = {"messages": [HumanMessage(content=formatted_command)]}
        result = agent.invoke(initial_state)
        if result.get("messages") and len(result["messages"]) > 0:
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            return {
                "agent": "knowledge_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "Knowledge agent executed successfully"
            }
        else:
            return {
                "agent": "knowledge_agent",
                "command": command,
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": "No response from knowledge agent",
                "message": "Knowledge agent did not provide a response"
            }
    except Exception as e:
        return {
            "agent": "knowledge_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute knowledge agent: {str(e)}"
        }


def _execute_mcp_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute MCP Ollama Agent commands.

    Supported commands:
    - list_tools
    - run (parameters: prompt)
    - use_tool (parameters: tool_name, arguments: dict)
    Optional parameters: model_name, gateway_url
    """
    try:
        try:
            from agents.mcp_ollama_agent import MCPOllamaAgent
        except Exception as e:
            return {
                "agent": "mcp_agent",
                "command": command,
                "status": "failed",
                "error": f"Import failed (ensure 'mcp' and dependencies installed): {e}",
                "timestamp": datetime.now().isoformat(),
            }

        model_name = parameters.get("model_name") or os.getenv("MCP_AGENT_MODEL", "llama3.2")
        gateway_url = parameters.get("gateway_url") or os.getenv("MCP_GATEWAY_URL", "http://127.0.0.1:8010/sse")
        agent = MCPOllamaAgent(model_name=model_name, gateway_url=gateway_url)

        # list_tools
        if command in {"list_tools", "mcp_list_tools"}:
            import asyncio
            tools = asyncio.run(agent.discover_tools())
            return {
                "success": True,
                "agent": "mcp_agent",
                "command": command,
                "tools": [t.name for t in tools],
                "count": len(tools),
                "message": f"Discovered {len(tools)} MCP tools"
            }

        # list_tools_full (include schemas)
        if command in {"list_tools_full", "mcp_list_tools_full"}:
            import asyncio
            tools = asyncio.run(agent.discover_tools())
            tools_full = [
                {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters or {},
                    "required": getattr(t, 'required', []) or []
                }
                for t in tools
            ]
            return {
                "success": True,
                "agent": "mcp_agent",
                "command": command,
                "tools": tools_full,
                "count": len(tools_full),
                "message": f"Discovered {len(tools_full)} MCP tools (with schemas)"
            }

        # run free-form prompt
        if command in {"run", "chat", "ask"}:
            prompt = parameters.get("prompt") or parameters.get("input") or "Describe available tools"
            import asyncio
            out = asyncio.run(agent.run(prompt))
            return {
                "success": True,
                "agent": "mcp_agent",
                "command": command,
                "response": out,
                "message": "Agent executed"
            }

        # use_tool via ReAct hint
        if command in {"use_tool", "call_tool"}:
            tool_name = parameters.get("tool_name")
            arguments = parameters.get("arguments") or {}
            if not tool_name:
                return {"success": False, "error": "tool_name required"}
            import json as _json
            prompt = (
                f"Use tool '{tool_name}' to accomplish the task. "
                f"Action: {tool_name}\nAction Input: {_json.dumps(arguments)}"
            )
            import asyncio
            out = asyncio.run(agent.run(prompt))
            return {
                "success": True,
                "agent": "mcp_agent",
                "command": command,
                "response": out,
                "message": f"Invoked MCP tool {tool_name} via ReAct prompt"
            }

        return {
            "success": False,
            "agent": "mcp_agent",
            "command": command,
            "error": f"Unsupported MCP command: {command}"
        }
    except Exception as e:
        return {
            "success": False,
            "agent": "mcp_agent",
            "command": command,
            "error": str(e)
        }


def _execute_mcp_chain(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a small MCP tool chain deterministically (no LLM).

    parameters:
      steps: optional list of {tool_name, arguments}
      mcp_tool_name: single tool name (used if steps missing)
      mcp_arguments_json: JSON string for arguments
      gateway_url, model_name: forwarded to mcp agent
      knowledge_agent_results.context is injected into each step's arguments as 'context' if not provided
    """
    try:
        steps = parameters.get("steps")
        if not steps:
            tname = parameters.get("mcp_tool_name")
            arg_json = parameters.get("mcp_arguments_json") or "{}"
            try:
                args = json.loads(arg_json)
            except Exception:
                args = {}
            if not tname:
                return {"success": False, "error": "Provide steps or mcp_tool_name/mcp_arguments_json"}
            steps = [{"tool_name": tname, "arguments": args}]
        context = None
        try:
            kg = parameters.get("knowledge_agent_results") or {}
            context = kg.get("context")
        except Exception:
            context = None
        results = []
        for i, st in enumerate(steps, 1):
            tool_name = st.get("tool_name")
            arguments = dict(st.get("arguments") or {})
            if context and "context" not in arguments:
                arguments["context"] = context
            call_params = {
                "tool_name": tool_name,
                "arguments": arguments,
                "model_name": parameters.get("model_name"),
                "gateway_url": parameters.get("gateway_url"),
            }
            res = _execute_mcp_agent_direct("use_tool", call_params)
            results.append({"tool_name": tool_name, "result": res.get("response") or res})
        return {"success": True, "chain_results": results, "count": len(results)}
    except Exception as e:
        return {"success": False, "error": str(e)}

def _execute_strategy_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute strategy generation with sensible defaults and data awareness.

    If the command resembles strategy generation (e.g., 'generate_strategy', 'generate'),
    automatically discover or create an analysis summary from available datasets and
    produce a strategy. Otherwise, fall back to invoking the LLM agent.
    """
    try:
        cmd = (command or "").strip().lower()
        is_generate = cmd in {"generate_strategy", "generate_investment_strategy", "generate"}

        if is_generate:
            return _pipeline_generate_strategy(parameters or {})

        # Strategy automation commands
        if cmd in {"select_strategy", "execute_strategy", "select_and_execute_strategy"}:
            try:
                from tools.tools_strategy_automation import select_and_execute_strategy
                
                strategy_id = parameters.get("strategy_id")
                strategy_file = parameters.get("strategy_file")
                execution_mode = parameters.get("execution_mode", "immediate")
                conditions = parameters.get("conditions", {})
                auto_create_alerts = parameters.get("auto_create_alerts", True)
                
                result = select_and_execute_strategy.invoke({
                    "strategy_id": strategy_id,
                    "strategy_file": strategy_file,
                    "execution_mode": execution_mode,
                    "conditions": conditions,
                    "auto_create_alerts": auto_create_alerts
                })
                
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "completed" if result.get("success") else "failed",
                    "timestamp": datetime.now().isoformat(),
                    "result": result,
                    "message": "Strategy execution configured"
                }
            except Exception as e:
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "failed",
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e)
                }
        
        # Conditional monitoring commands
        if cmd in {"create_conditional_alerts", "setup_monitoring", "create_strategy_alerts"}:
            try:
                from tools.tools_strategy_automation import create_conditional_strategy_alerts
                
                strategy_id = parameters.get("strategy_id")
                price_conditions = parameters.get("price_conditions", {})
                timeframes = parameters.get("timeframes", ["15m", "5m", "1m"])
                execution_params = parameters.get("execution_params", {})
                
                result = create_conditional_strategy_alerts.invoke({
                    "strategy_id": strategy_id,
                    "price_conditions": price_conditions,
                    "timeframes": timeframes,
                    "execution_params": execution_params
                })
                
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "completed" if result.get("success") else "failed",
                    "timestamp": datetime.now().isoformat(),
                    "result": result,
                    "message": "Conditional monitoring configured"
                }
            except Exception as e:
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "failed",
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e)
                }
        
        # List execution status
        if cmd in {"list_executions", "execution_status", "list_strategy_executions"}:
            try:
                from tools.tools_strategy_automation import list_strategy_executions
                
                status_filter = parameters.get("status_filter")
                result = list_strategy_executions.invoke({"status_filter": status_filter})
                
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "completed" if result.get("success") else "failed",
                    "timestamp": datetime.now().isoformat(),
                    "result": result,
                    "message": f"Listed {result.get('count', 0)} executions"
                }
            except Exception as e:
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "failed",
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e)
                }
        
        # Returns-driven strategy generation (bypass analysis pipeline)
        if cmd in {"generate_returns_strategy", "generate_returns_based_strategy", "generate_quick_strategy"}:
            try:
                from tools.tools_strategy import generate_investment_strategy
                # Normalize inputs
                strategy_type = (parameters.get("strategy_type") or parameters.get("strategy") or "balanced")
                if str(strategy_type).lower() in {"allocation", "alloc", "recommendation"}:
                    strategy_type = "balanced"
                investment_amount = float(parameters.get("investment_amount", parameters.get("remaining_tao", parameters.get("amount", 100.0))))
                risk_tolerance = parameters.get("risk_tolerance") or "moderate"
                target_timeframe = parameters.get("timeframe") or parameters.get("window") or parameters.get("period") or "24h"
                netuids = parameters.get("netuids")
                top_n = int(parameters.get("top_n", 5))
                # Carry forward knowledge context if present (from knowledge_agent step)
                analysis_insights = parameters.get("analysis_insights") or {}
                if isinstance(parameters.get("knowledge_agent_results"), dict):
                    kc = parameters["knowledge_agent_results"].get("context")
                    if kc:
                        analysis_insights = dict(analysis_insights)
                        analysis_insights["knowledge_context"] = kc

                gen_res = generate_investment_strategy.invoke({
                    "analysis_insights": analysis_insights,  # Provide context; still uses returns-based path
                    "strategy_type": strategy_type,
                    "risk_tolerance": risk_tolerance,
                    "investment_amount": investment_amount,
                    "target_timeframe": target_timeframe,
                    "netuids": netuids,
                    "top_n": top_n,
                    "use_ml": bool(parameters.get("use_ml", False)),
                })
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "completed" if gen_res.get("success") else "failed",
                    "timestamp": datetime.now().isoformat(),
                    "result": gen_res,
                    "message": "Generated returns-driven strategy"
                }
            except Exception as e:
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "failed",
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e),
                }

        # Direct list/load strategy helper commands
        if cmd == "list_available_strategies":
            from tools.tools_strategy import list_available_strategies
            result = list_available_strategies.invoke({})
            return {
                "agent": "strategy_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "message": f"Found {result.get('count', 0)} strategies"
            }

        if cmd == "load_strategy":
            from tools.tools_strategy import load_strategy
            path = parameters.get("strategy_file_path") or parameters.get("file_path")
            # Support friendly references like 'latest strategy'
            if not path and parameters.get("strategy_ref"):
                try:
                    from tools.tools_file_resolver import resolve_file_reference as _resolve
                    ref = _resolve.invoke({"file_ref": parameters.get("strategy_ref"), "file_type": "strategies"})
                    if ref.get("success"):
                        path = ref.get("file_path")
                except Exception:
                    path = None
            if not path:
                return {
                    "agent": "strategy_agent",
                    "command": command,
                    "status": "failed",
                    "error": "strategy_file_path is required"
                }
            result = load_strategy.invoke({"strategy_file_path": path})
            return {
                "agent": "strategy_agent",
                "command": command,
                "status": "completed" if result.get("success") else "failed",
                "timestamp": datetime.now().isoformat(),
                "result": result
            }

        # Fallback: build the agent and pass the textual instruction
        from agents.strategy_agent import build_strategy_agent
        from langchain_core.messages import HumanMessage

        agent = build_strategy_agent()
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        result = agent.invoke({"messages": [HumanMessage(content=formatted_command)]})
        if result.get("messages"):
            last_message = result["messages"][-1]
            return {
                "agent": "strategy_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": getattr(last_message, 'content', str(last_message)),
                "message": "Strategy agent executed successfully"
            }
        return {
            "agent": "strategy_agent",
            "command": command,
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": "No response from strategy agent",
            "message": "Strategy agent did not provide a response"
        }

    except Exception as e:
        return {
            "agent": "strategy_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute strategy agent: {str(e)}"
        }


def _pipeline_generate_strategy(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Data-aware strategy generation pipeline.

    Steps:
    1) Find latest analysis summary (markdown) in data/analysis.
    2) If missing, create one from an available dataset (analysis_ready or combined CSV).
    3) Load insights and generate a strategy with provided tuning.
    4) Save strategy to data/strategies.
    """
    from pathlib import Path
    from tools.tools_strategy import load_analysis_summary, generate_investment_strategy, save_strategy
    from tools.tools_analysis import discover_available_files, create_comprehensive_charts

    base_dir = Path("data")
    analysis_dir = base_dir / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)

    # 1) Find latest analysis summary markdown
    summaries = sorted(analysis_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    summary_path = summaries[0] if summaries else None

    # 2) If none, try to create from an available dataset
    if summary_path is None:
        # Prefer explicitly provided file_path
        csv_candidate = parameters.get("file_path")
        if csv_candidate and not str(csv_candidate).startswith("data/"):
            csv_candidate = str(base_dir / csv_candidate)

        if not csv_candidate:
            # Discover CSV files under data; prefer analysis_ready, then combined
            disc = discover_available_files.invoke({"base_dir": str(base_dir), "file_extensions": [".csv"], "include_subdirs": True})
            csv_rel_paths = []
            if disc.get("success"):
                for loc, files in disc.get("discovered_files", {}).items():
                    for f in files:
                        path = f.get("relative_path") or f.get("full_path")
                        if path and ("analysis_ready" in path or "combined" in path or path.endswith(".csv")):
                            csv_rel_paths.append(path)
            # Pick most recent by filesystem if possible
            csv_full_paths = []
            for p in csv_rel_paths:
                pth = Path(p)
                if not pth.is_absolute():
                    pth = (Path.cwd() / p)
                if pth.exists():
                    csv_full_paths.append(pth)
            csv_full_paths.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            if csv_full_paths:
                csv_candidate = str(csv_full_paths[0])

        if not csv_candidate or not Path(csv_candidate).exists():
            return {
                "agent": "strategy_agent",
                "command": "generate_strategy",
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": "No dataset available to create analysis summary",
                "message": "Provide a CSV file_path or generate analysis first."
            }

        # Create charts and a summary from candidate dataset
        charts = create_comprehensive_charts.invoke({
            "file_path": csv_candidate,
            "save_summary": True,
            "output_dir": str(analysis_dir)
        })
        summary_path = charts.get("summary_path")
        if not charts.get("success") or not summary_path:
            return {
                "agent": "strategy_agent",
                "command": "generate_strategy",
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": charts.get("error", "Failed to create analysis summary"),
                "message": "Could not generate analysis summary from dataset"
            }
        summary_path = Path(summary_path)

    # 3) Load insights and generate strategy
    insights_res = load_analysis_summary.invoke({"summary_file_path": str(summary_path)})
    if not insights_res.get("success"):
        return {
            "agent": "strategy_agent",
            "command": "generate_strategy",
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": insights_res.get("error", "Failed to load analysis summary"),
        }

    # Normalize inputs
    strategy_type = (parameters.get("strategy_type") or parameters.get("strategy") or parameters.get("risk_profile") or "balanced")
    if str(strategy_type).lower() in {"allocation", "alloc", "recommendation"}:
        strategy_type = "balanced"
    risk_tolerance = parameters.get("risk_tolerance") or parameters.get("risk_profile") or "moderate"
    investment_amount = float(parameters.get("investment_amount", parameters.get("remaining_tao", parameters.get("amount", 100.0))))
    target_timeframe = parameters.get("timeframe") or parameters.get("window") or parameters.get("period")
    netuids = parameters.get("netuids")
    top_n = parameters.get("top_n", 5)

    gen_res = generate_investment_strategy.invoke({
        "analysis_insights": insights_res.get("insights", {}),
        "strategy_type": strategy_type,
        "risk_tolerance": risk_tolerance,
        "investment_amount": investment_amount,
        "target_timeframe": target_timeframe,
        "netuids": netuids,
        "top_n": top_n,
    })
    if not gen_res.get("success"):
        return {
            "agent": "strategy_agent",
            "command": "generate_strategy",
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": gen_res.get("error", "Strategy generation failed")
        }

    # 4) Save strategy
    strategy = gen_res.get("strategy", {})
    save_res = save_strategy.invoke({
        "strategy": strategy,
        "filename": f"{strategy.get('strategy_id', 'strategy')}_{strategy_type}.json"
    })

    return {
        "agent": "strategy_agent",
        "command": "generate_strategy",
        "status": "completed",
        "timestamp": datetime.now().isoformat(),
        "result": {
            "strategy": strategy,
            "saved": save_res.get("success", False),
            "strategy_file": save_res.get("file_path")
        },
        "message": f"Generated {strategy_type} strategy using {summary_path.name}"
    }


def _execute_decision_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute decision agent commands by calling the real agent implementation"""
    try:
        # Import and build the real decision agent
        from agents.decision_agent import build_decision_agent
        from langchain_core.messages import HumanMessage
        
        # Build the agent
        agent = build_decision_agent()
        
        # Create proper message format for the agent
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        
        # Create initial state
        initial_state = {
            "messages": [HumanMessage(content=formatted_command)]
        }
        
        # Execute the agent
        result = agent.invoke(initial_state)
        
        # Extract the response
        if result.get("messages") and len(result["messages"]) > 0:
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            
            return {
                "agent": "decision_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "Decision agent executed successfully"
            }
        else:
            return {
                "agent": "decision_agent",
                "command": command,
                "status": "failed",
                "timestamp": datetime.now().isoformat(),
                "error": "No response from decision agent",
                "message": "Decision agent did not provide a response"
            }
            
    except Exception as e:
        return {
            "agent": "decision_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute decision agent: {str(e)}"
        }


def _execute_subnet_data_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute subnet data agent commands.

    Prefer direct tool invocation for known commands (metrics/limits), otherwise
    fallback to building the LLM agent and passing a textual instruction.
    """
    try:
        # Normalize command
        cmd = (command or "").strip().lower()

        # Direct tools for rate limiting and metrics
        from tools.tools_subnet import (
            probe_api_limits as t_probe_api_limits,
            get_api_rate_metrics as t_get_api_rate_metrics,
            configure_api_rate_limits as t_configure_api_rate_limits,
        )

        if cmd in {"probe_api_limits", "probe api limits", "probe_api", "probe"}:
            args = {
                "sample_n": int(parameters.get("sample_n", 10)),
                "probe": str(parameters.get("probe", "subnets_live")),
            }
            result = t_probe_api_limits.invoke(args) if hasattr(t_probe_api_limits, "invoke") else t_probe_api_limits(**args)  # type: ignore
            return {
                "agent": "subnet_data_agent",
                "command": "probe_api_limits",
                "status": "completed" if result.get("success", False) else "failed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
            }

        if cmd in {"get_api_rate_metrics", "get api rate metrics", "api_metrics", "metrics"}:
            args = {"reset": bool(parameters.get("reset", False))}
            result = t_get_api_rate_metrics.invoke(args) if hasattr(t_get_api_rate_metrics, "invoke") else t_get_api_rate_metrics(**args)  # type: ignore
            return {
                "agent": "subnet_data_agent",
                "command": "get_api_rate_metrics",
                "status": "completed" if result.get("success", False) else "failed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
            }

        if cmd in {"configure_api_rate_limits", "configure api rate limits", "set_rate_limits", "rate_limits"}:
            args = {
                "max_qps": float(parameters.get("max_qps", 2.0)),
                "burst": int(parameters.get("burst", 5)),
            }
            result = t_configure_api_rate_limits.invoke(args) if hasattr(t_configure_api_rate_limits, "invoke") else t_configure_api_rate_limits(**args)  # type: ignore
            return {
                "agent": "subnet_data_agent",
                "command": "configure_api_rate_limits",
                "status": "completed" if result.get("success", False) else "failed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
            }

        # Fallback: LLM agent path for other subnet_data_agent commands
        from agents.subnet_data_agent import build_subnet_data_agent
        from langchain_core.messages import HumanMessage

        agent = build_subnet_data_agent()
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        initial_state = {"messages": [HumanMessage(content=formatted_command)]}
        result = agent.invoke(initial_state)
        if result.get("messages"):
            last_message = result["messages"][-1]
            response_content = getattr(last_message, 'content', str(last_message))
            return {
                "agent": "subnet_data_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": response_content,
                "message": "Subnet data agent executed successfully",
            }
        return {
            "agent": "subnet_data_agent",
            "command": command,
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": "No response from subnet data agent",
            "message": "Subnet data agent did not provide a response",
        }

    except Exception as e:
        return {
            "agent": "subnet_data_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute subnet data agent: {str(e)}",
        }


def _execute_data_manager_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute data manager agent directly for orchestrator coordination"""
    try:
        from agents.data_manager_agent import build_data_manager_agent
        agent, config = build_data_manager_agent()
        
        state = {
            "messages": [{"role": "user", "content": command}],
            "workflow_context": parameters.get("workflow_context", {}),
            "data_results": {},
            "execution_history": [],
            "active_workflow_id": parameters.get("workflow_id")
        }
        
        result_state = agent.invoke(state, config)
        
        if result_state.get("messages"):
            response = result_state["messages"][-1].content
            return {
                "success": True,
                "agent_name": "data_manager_agent",
                "operation": command,
                "response": response,
                "data_results": result_state.get("data_results", {}),
                "execution_history": result_state.get("execution_history", [])
            }
        else:
            return {
                "success": False,
                "agent_name": "data_manager_agent",
                "operation": command,
                "error": "No response from data manager agent"
            }
    except Exception as e:
        return {
            "success": False,
            "agent_name": "data_manager_agent",
            "operation": command,
            "error": f"Data manager agent execution failed: {str(e)}"
        }

def _execute_database_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute database agent commands by calling the real agent implementation"""
    try:
        # Import and build the real database agent
        from agents.database_agent import build_database_agent
        
        agent, config = build_database_agent()
        
        # Create initial state with orchestrator compatibility
        state = {
            "messages": [{"role": "user", "content": command}],
            "workflow_context": parameters.get("workflow_context", {}),
            "database_results": {},
            "execution_history": [],
            "active_workflow_id": parameters.get("workflow_id")
        }
        
        # Execute the agent
        result_state = agent.invoke(state, config)
        
        # Extract response
        if result_state.get("messages"):
            response = result_state["messages"][-1].content
            return {
                "success": True,
                "agent_name": "database_agent",
                "operation": command,
                "response": response,
                "database_results": result_state.get("database_results", {}),
                "execution_history": result_state.get("execution_history", [])
            }
        else:
            return {
                "success": False,
                "agent_name": "database_agent", 
                "operation": command,
                "error": "No response from database agent"
            }
            
    except Exception as e:
        return {
            "success": False,
            "agent_name": "database_agent",
            "operation": command,
            "error": f"Database agent execution failed: {str(e)}"
        }


def _execute_data_loader_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute data loader agent commands by calling the tools directly.

    Accepts a few natural-language aliases for convenience:
    - list files / list / show files → list_data_folder_contents
    - file info / load file → load_file_data (requires file_path)
    """
    try:
        # Import the data loader tools directly
        from tools.tools_dataloader import list_data_folder_contents, load_file_data
        
        # Normalize command and route to appropriate tool
        cmd = (command or "").strip().lower()
        is_list_alias = cmd in {
            "list_data_folder_contents", "list files", "list", "files", "show files", "list_data", "list data"
        }
        is_fileinfo_alias = (
            cmd == "load_file_data" or "file info" in cmd or "file-info" in cmd or "load file" in cmd
        )

        if cmd == "list_data_folder_contents" or is_list_alias:
            # Set default parameters if not provided
            tool_params = {
                "base_dir": parameters.get("base_dir", "data"),
                "include_subdirs": parameters.get("include_subdirs", True),
                "file_types": parameters.get("file_types", ["csv", "json", "md"])
            }
            
            # Call the tool directly
            result = list_data_folder_contents.invoke(tool_params)
            
            return {
                "agent": "data_loader_agent",
                "command": "list_data_folder_contents",
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "message": f"Found {result.get('total_files', 0)} files across {len(result.get('folder_structure', {}))} folders"
            }
            
        elif cmd == "load_file_data" or is_fileinfo_alias:
            # Set default parameters if not provided
            tool_params = {
                "file_path": parameters.get("file_path"),
                "base_dir": parameters.get("base_dir", "data"),
                "file_type": parameters.get("file_type")
            }
            
            # Call the tool directly
            result = load_file_data.invoke(tool_params)
            
            return {
                "agent": "data_loader_agent",
                "command": "load_file_data",
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "message": f"Loaded file data for {tool_params['file_path']}"
            }
            
        else:
            # For other commands, try to use the agent approach
            from agents.data_loader_agent import build_data_loader_agent
            from langchain_core.messages import HumanMessage
            
            # Build the agent (returns tuple of agent and config)
            agent_result = build_data_loader_agent()
            if isinstance(agent_result, tuple):
                agent, config = agent_result
            else:
                agent = agent_result
                config = {}
            
            # Create proper message format for the agent
            formatted_command = f"{command}"
            if parameters:
                formatted_command += f" with parameters: {parameters}"
            
            # Create initial state
            initial_state = {
                "messages": [HumanMessage(content=formatted_command)]
            }
            
            # Execute the agent
            result = agent.invoke(initial_state, config=config)
            
            # Extract the response
            if result.get("messages") and len(result["messages"]) > 0:
                last_message = result["messages"][-1]
                response_content = getattr(last_message, 'content', str(last_message))
                
                return {
                    "agent": "data_loader_agent",
                    "command": command,
                    "status": "completed",
                    "timestamp": datetime.now().isoformat(),
                    "result": response_content,
                    "message": "Data loader agent executed successfully"
                }
            else:
                return {
                    "agent": "data_loader_agent",
                    "command": command,
                    "status": "failed",
                    "timestamp": datetime.now().isoformat(),
                    "error": "No response from data loader agent",
                    "message": "Data loader agent did not provide a response"
                }
            
    except Exception as e:
        return {
            "agent": "data_loader_agent",
            "command": command,
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "message": f"Failed to execute data loader agent: {str(e)}"
        }


def _execute_agent_subprocess(agent_name: str, command: str, parameters: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    """Fallback subprocess execution for agents"""
    try:
        import subprocess
        
        script_path = f"scripts/run_{agent_name}.py"
        cmd = ["python3", script_path]
        agent_command = _format_agent_command(agent_name, command, parameters)
        
        if agent_command:
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd="."
            )
            
            stdout, stderr = process.communicate(input=agent_command + "\nexit\n", timeout=timeout)
            
            if process.returncode == 0:
                return {
                    "agent": agent_name,
                    "command": command,
                    "parameters": parameters or {},
                    "status": "executed",
                    "timestamp": datetime.now().isoformat(),
                    "result": {"success": True, "output": stdout},
                    "message": f"Successfully executed {command} on {agent_name}"
                }
            else:
                return {
                    "agent": agent_name,
                    "command": command,
                    "error": f"Agent execution failed: {stderr}",
                    "status": "failed"
                }
    except subprocess.TimeoutExpired:
        return {
            "agent": agent_name,
            "command": command,
            "error": f"Agent execution timed out after {timeout} seconds",
            "status": "timeout"
        }
    except Exception as e:
        return {
            "agent": agent_name,
            "command": command,
            "error": f"Subprocess execution failed: {str(e)}",
            "status": "failed"
        }


@tool
def create_workflow_state(
    workflow_name: str,
    parameters: Dict[str, Any],
    workflow_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create and initialize state for a multi-agent workflow.
    
    Args:
        workflow_name: Name of the workflow template to use
        parameters: Parameters required for the workflow
        workflow_id: Optional custom workflow ID
        
    Returns:
        Dict containing workflow state and execution plan
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Creating workflow state for: {workflow_name}")
        # Deprecated path: forward to enhanced state creator
        # Forward using tool invocation semantics
        result = create_workflow_state_enhanced.invoke({
            "workflow_name": workflow_name,
            "parameters": parameters,
            "output_format": "json"
        })
        result["deprecated"] = True
        return result
        
    except Exception as e:
        error_msg = f"Error creating workflow state: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


def _execute_alert_agent_direct(command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute alert agent commands (fast path for common operations)."""
    try:
        cmd = (command or "").strip().lower()
        if cmd in {"quick_returns_summary", "returns_summary"}:
            from tools.tools_returns_quick import quick_returns_summary
            res = quick_returns_summary.invoke(parameters) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**parameters)
            return {
                "agent": "alert_agent",
                "command": command,
                "status": "completed" if res.get("success", True) else "failed",
                "success": bool(res.get("success", True)),
                "timestamp": datetime.now().isoformat(),
                "result": res
            }
        if cmd in {"alert_format_embed", "format_alert_embed"}:
            from tools.tools_alert_bridge import alert_format_embed
            res = alert_format_embed.invoke(parameters) if hasattr(alert_format_embed, 'invoke') else alert_format_embed(**parameters)
            return {
                "agent": "alert_agent",
                "command": command,
                "status": "completed",
                "success": True,
                "timestamp": datetime.now().isoformat(),
                "result": res
            }
        # Fallback to LLM agent
        from agents.alert_agent import build_alert_agent
        from langchain_core.messages import HumanMessage
        agent = build_alert_agent()
        formatted_command = f"{command}"
        if parameters:
            formatted_command += f" with parameters: {parameters}"
        result = agent.invoke({"messages": [HumanMessage(content=formatted_command)]})
        if result.get("messages"):
            last_message = result["messages"][-1]
            return {
                "agent": "alert_agent",
                "command": command,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "result": getattr(last_message, 'content', str(last_message)),
                "message": "Alert agent executed successfully"
            }
        return {
            "agent": "alert_agent",
            "command": command,
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": "No response from alert agent"
        }
    except Exception as e:
        return {
            "agent": "alert_agent",
            "command": command,
            "status": "failed",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }


@tool
def load_workflow_state(workflow_id: str) -> Dict[str, Any]:
    """
    Load existing workflow state from file.
    
    Args:
        workflow_id: ID of the workflow to load
        
    Returns:
        Dict containing workflow state
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Loading workflow state: {workflow_id}")
        
        state_file = Path(f"data/workflows/{workflow_id}_state.json")
        
        if not state_file.exists():
            return {"error": f"Workflow state file not found: {state_file}"}
        
        with open(state_file, 'r') as f:
            workflow_state = json.load(f)
        
        return {
            "workflow_id": workflow_id,
            "workflow_state": workflow_state,
            "current_step": workflow_state.get("current_step", 0),
            "status": workflow_state.get("status", "unknown")
        }
        
    except Exception as e:
        error_msg = f"Error loading workflow state: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def update_workflow_state(
    workflow_id: str,
    updates: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Update workflow state with new information.
    
    Args:
        workflow_id: ID of the workflow to update
        updates: Dictionary of updates to apply
        
    Returns:
        Dict containing updated workflow state
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Updating workflow state: {workflow_id}")
        
        # Load current state
        state_result = load_workflow_state(workflow_id)
        if "error" in state_result:
            return state_result
        
        workflow_state = state_result["workflow_state"]
        
        # Apply updates
        for key, value in updates.items():
            if key == "results":
                # Merge results
                workflow_state.setdefault("results", {}).update(value)
            elif key == "errors":
                # Append errors
                workflow_state.setdefault("errors", []).extend(value)
            else:
                workflow_state[key] = value
        
        # Update timestamp
        workflow_state["updated_at"] = datetime.now().isoformat()
        
        # Save updated state
        state_file = Path(f"data/workflows/{workflow_id}_state.json")
        with open(state_file, 'w') as f:
            json.dump(workflow_state, f, indent=2)
        
        return {
            "workflow_id": workflow_id,
            "updated": True,
            "workflow_state": workflow_state
        }
        
    except Exception as e:
        error_msg = f"Error updating workflow state: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


def _load_workflow_state_direct(workflow_id: str) -> Dict[str, Any]:
    """Helper function to load workflow state directly without LangChain tool wrapper"""
    try:
        workflow_path = os.path.join("data", "workflows", f"{workflow_id}.json")
        
        if not os.path.exists(workflow_path):
            return {"error": f"Workflow {workflow_id} not found"}
        
        with open(workflow_path, 'r') as f:
            workflow_state = json.load(f)
        
        return {"workflow_state": workflow_state}
    except Exception as e:
        return {"error": f"Failed to load workflow state: {str(e)}"}


@tool
def execute_workflow_step(
    workflow_id: str,
    step_index: Optional[int] = None
) -> Dict[str, Any]:
    """
    Execute the next step in a workflow or a specific step.
    
    Args:
        workflow_id: ID of the workflow
        step_index: Optional specific step index to execute
        
    Returns:
        Dict containing step execution results
    """
    try:
        # Deprecated path: forward to enhanced executor
        payload = {"workflow_id": workflow_id}
        if step_index is not None:
            payload["step_number"] = step_index + 1
        result = execute_workflow_step_enhanced.invoke(payload)
        result["deprecated"] = True
        return result
        
    except Exception as e:
        error_msg = f"Error executing workflow step: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def get_workflow_status(workflow_id: str) -> Dict[str, Any]:
    """
    Get current status and progress of a workflow.
    
    Args:
        workflow_id: ID of the workflow to check
        
    Returns:
        Dict containing workflow status and progress
    """
    try:
        # Deprecated path: forward to enhanced status
        result = get_workflow_status_enhanced.invoke({"workflow_id": workflow_id})
        result["deprecated"] = True
        return result
        
    except Exception as e:
        error_msg = f"Error getting workflow status: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def explore_directory(
    directory_path: str,
    include_files: bool = True,
    include_dirs: bool = True,
    max_depth: int = 2
) -> Dict[str, Any]:
    """
    Explore directory structure to help orchestrator understand file layout.
    
    Args:
        directory_path: Path to explore
        include_files: Whether to include files in results
        include_dirs: Whether to include directories in results
        max_depth: Maximum depth to traverse
        
    Returns:
        Dict containing directory structure
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Exploring directory: {directory_path}")
        
        if not os.path.exists(directory_path):
            return {"error": f"Directory not found: {directory_path}"}
        
        structure = {"path": directory_path, "contents": []}
        
        def scan_directory(path: str, current_depth: int = 0):
            if current_depth >= max_depth:
                return []
            
            items = []
            try:
                for item in sorted(os.listdir(path)):
                    if item.startswith('.'):  # Skip hidden files
                        continue
                    
                    item_path = os.path.join(path, item)
                    is_dir = os.path.isdir(item_path)
                    
                    if is_dir and include_dirs:
                        dir_info = {
                            "name": item,
                            "type": "directory",
                            "path": item_path,
                            "contents": scan_directory(item_path, current_depth + 1)
                        }
                        items.append(dir_info)
                    elif not is_dir and include_files:
                        file_size = os.path.getsize(item_path)
                        file_info = {
                            "name": item,
                            "type": "file",
                            "path": item_path,
                            "size": file_size,
                            "extension": os.path.splitext(item)[1]
                        }
                        items.append(file_info)
            except PermissionError:
                pass
            
            return items
        
        structure["contents"] = scan_directory(directory_path)
        
        return {
            "directory": directory_path,
            "structure": structure,
            "total_items": len(structure["contents"])
        }
        
    except Exception as e:
        error_msg = f"Error exploring directory: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def find_files_by_pattern(
    search_path: str,
    pattern: str,
    file_extension: Optional[str] = None,
    max_results: int = 50
) -> Dict[str, Any]:
    """
    Find files matching a pattern in the specified path.
    
    Args:
        search_path: Path to search in
        pattern: Pattern to match (supports wildcards)
        file_extension: Optional file extension filter
        max_results: Maximum number of results to return
        
    Returns:
        Dict containing matching files
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Searching for pattern '{pattern}' in {search_path}")
        
        import glob
        
        if not os.path.exists(search_path):
            return {"error": f"Search path not found: {search_path}"}
        
        # Build search pattern
        if file_extension:
            search_pattern = os.path.join(search_path, f"**/*{pattern}*{file_extension}")
        else:
            search_pattern = os.path.join(search_path, f"**/*{pattern}*")
        
        matches = glob.glob(search_pattern, recursive=True)
        matches = matches[:max_results]  # Limit results
        
        files = []
        for match in matches:
            if os.path.isfile(match):
                files.append({
                    "name": os.path.basename(match),
                    "path": match,
                    "size": os.path.getsize(match),
                    "directory": os.path.dirname(match),
                    "extension": os.path.splitext(match)[1]
                })
        
        return {
            "search_path": search_path,
            "pattern": pattern,
            "matches_found": len(files),
            "files": files
        }
        
    except Exception as e:
        error_msg = f"Error searching for files: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def check_file_exists(file_path: str) -> Dict[str, Any]:
    """
    Check if a file exists and get basic information about it.
    
    Args:
        file_path: Path to the file to check
        
    Returns:
        Dict containing file information
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info(f"Checking file existence: {file_path}")
        
        if os.path.exists(file_path):
            is_file = os.path.isfile(file_path)
            is_dir = os.path.isdir(file_path)
            
            info = {
                "exists": True,
                "path": file_path,
                "type": "file" if is_file else "directory" if is_dir else "other",
                "name": os.path.basename(file_path),
                "directory": os.path.dirname(file_path)
            }
            
            if is_file:
                info.update({
                    "size": os.path.getsize(file_path),
                    "extension": os.path.splitext(file_path)[1],
                    "modified": datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()
                })
            
            return info
        else:
            return {
                "exists": False,
                "path": file_path,
                "error": "File or directory not found"
            }
            
    except Exception as e:
        error_msg = f"Error checking file: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}


@tool
def list_active_workflows() -> Dict[str, Any]:
    """
    List all active workflows and their current status.
    
    Returns:
        Dict containing list of active workflows
    """
    try:
        if orchestrator_logger:
            orchestrator_logger.info("Listing active workflows")
        
        workflows_dir = Path("data/workflows")
        if not workflows_dir.exists():
            return {"workflows": [], "total_workflows": 0}
        
        workflows = []
        for state_file in workflows_dir.glob("*_state.json"):
            try:
                with open(state_file, 'r') as f:
                    workflow_state = json.load(f)
                
                workflow_id = workflow_state.get("workflow_id", state_file.stem.replace("_state", ""))
                workflows.append({
                    "workflow_id": workflow_id,
                    "workflow_name": workflow_state.get("workflow_name"),
                    "status": workflow_state.get("status"),
                    "current_step": workflow_state.get("current_step", 0),
                    "total_steps": len(workflow_state.get("steps", [])),
                    "created_at": workflow_state.get("created_at"),
                    "updated_at": workflow_state.get("updated_at")
                })
            except Exception as e:
                if orchestrator_logger:
                    orchestrator_logger.warning(f"Error reading workflow file {state_file}: {e}")
        
        return {
            "workflows": workflows,
            "total_workflows": len(workflows),
            "active_count": len([w for w in workflows if w["status"] in ["initialized", "in_progress"]])
        }
        
    except Exception as e:
        error_msg = f"Error listing active workflows: {str(e)}"
        if orchestrator_logger:
            orchestrator_logger.error(error_msg)
        return {"error": error_msg}
