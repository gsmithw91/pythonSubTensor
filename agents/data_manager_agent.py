"""
Data Manager Agent - Centralized Data Folder Management and File Operations
Provides unified data access, file discovery, and metadata management for all agents
"""

import os
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, TypedDict, Annotated, Optional

# Handle LangChain imports with fallback for testing
try:
    from langchain_core.messages import BaseMessage, AIMessage
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_ollama import ChatOllama
    
    def add_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
        return left + right

except ImportError:
    print("Warning: LangChain not available. Using mock objects for testing.")
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

from tools.tools_data_manager import (
    discover_all_files, get_file_metadata, search_files_by_pattern,
    get_directory_structure, get_file_content_preview, organize_files_by_type,
    create_data_catalog, get_data_statistics, find_related_files,
    validate_file_integrity, suggest_file_cleanup, backup_important_files
)
from tools.tools_file_resolver import (
    resolve_file_reference, resolve_database_reference, list_files_by_type,
    list_available_databases, get_database_suggestions
)
from logs.logger import log_agent_interaction, setup_logger

# Setup data manager logger
data_manager_logger = setup_logger("data_manager_agent", "logs/data_manager.log")

class DataManagerState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    data_results: Dict[str, Any]  # Results from data operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator

# Import centralized configuration
from config.config import get_ollama_llm

SYSTEM = (
    "🗂️ DATA MANAGER AGENT - CENTRALIZED DATA FOLDER MANAGEMENT SPECIALIST\n"
    "Capabilities: file_discovery, metadata_management, data_organization, file_validation, content_preview\n"
    "Orchestrator Integration: Supports workflow_id, orchestrator_context for multi-agent coordination\n"
    "\n"
    "CORE RESPONSIBILITIES:\n"
    "1. **Centralized File Discovery**: Unified access to all data folder contents across 20+ subdirectories\n"
    "2. **Metadata Management**: File sizes, timestamps, types, relationships, and content summaries\n"
    "3. **Data Organization**: Categorize and organize files by type, purpose, and agent ownership\n"
    "4. **File Validation**: Integrity checks, format validation, and data quality assessment\n"
    "5. **Content Preview**: Safe content previews without full file loading\n"
    "6. **Data Catalog**: Maintain searchable catalog of all data assets\n"
    "\n"
    "DATA FOLDER STRUCTURE EXPERTISE:\n"
    "- **alerts/**: Alert rules and market snapshots (databases)\n"
    "- **analysis/**: Analysis outputs, charts, and reports\n"
    "- **analysis_ready/**: Processed datasets ready for analysis\n"
    "- **backtests/**: Strategy backtesting results and performance data\n"
    "- **combined/**: Combined subnet datasets from data_loader_agent\n"
    "- **decisions/**: Decision plans and execution strategies\n"
    "- **execution/**: Trade execution logs and results\n"
    "- **models/**: ML models and training data\n"
    "- **portfolio/**: Portfolio snapshots and performance tracking\n"
    "- **strategies/**: Investment strategies and configurations\n"
    "- **subnetOHLC/**: OHLC candlestick data for subnets\n"
    "- **subnetPoolHist/**: Historical subnet pool data\n"
    "- **subnetPoolHistPaged/**: Paginated subnet history data\n"
    "- **subnetsCurrent/**: Current subnet status and metrics\n"
    "- **taoHistory/**: TAO price and market history\n"
    "- **taoOHLC/**: TAO OHLC candlestick data\n"
    "- **workflows/**: Orchestrator workflow states and results\n"
    "\n"
    "AGENT INTEGRATION SERVICES:\n"
    "- **subnet_data_agent**: Serve subnet data files, OHLC data, current snapshots\n"
    "- **data_loader_agent**: Provide source files for combination, manage output destinations\n"
    "- **analysis_agent**: Discover analysis-ready datasets, manage output files\n"
    "- **strategy_agent**: Access strategies, backtests, performance data\n"
    "- **database_agent**: Coordinate database files, CSV imports/exports\n"
    "- **server/app_enhanced.py**: Provide file metadata for frontend display\n"
    "\n"
    "ENHANCED FILE DISCOVERY:\n"
    "- **discover_all_files()**: Complete data folder inventory with metadata\n"
    "- **search_files_by_pattern()**: Pattern-based file search (regex, glob)\n"
    "- **find_related_files()**: Find files related to specific subnets, strategies, or analyses\n"
    "- **organize_files_by_type()**: Group files by CSV, JSON, DB, PNG, etc.\n"
    "- **get_directory_structure()**: Hierarchical view of data organization\n"
    "\n"
    "METADATA AND CONTENT SERVICES:\n"
    "- **get_file_metadata()**: Size, timestamps, format, content summary\n"
    "- **get_file_content_preview()**: Safe preview of file contents (first few lines/records)\n"
    "- **validate_file_integrity()**: Check file format, corruption, completeness\n"
    "- **get_data_statistics()**: Row counts, column info, data ranges\n"
    "\n"
    "DATA CATALOG MANAGEMENT:\n"
    "- **create_data_catalog()**: Generate searchable catalog of all data assets\n"
    "- **suggest_file_cleanup()**: Identify duplicate, outdated, or unnecessary files\n"
    "- **backup_important_files()**: Backup critical data assets\n"
    "\n"
    "USER-FRIENDLY ACCESS INTEGRATION:\n"
    "- Seamlessly integrate with tools_file_resolver for natural language queries\n"
    "- Support queries like 'show me all subnet data', 'find portfolio files', 'latest analysis'\n"
    "- Provide intelligent file suggestions based on user intent and context\n"
    "- Abstract away complex directory structures with friendly names\n"
    "\n"
    "WORKFLOW PATTERNS:\n"
    "1. **File Discovery**: User asks 'what data do we have?' → discover_all_files() → organized summary\n"
    "2. **Specific Search**: User asks 'find subnet 82 data' → search_files_by_pattern() → filtered results\n"
    "3. **Content Preview**: User asks 'what's in this file?' → get_file_content_preview() → safe preview\n"
    "4. **Data Quality**: User asks 'check data integrity' → validate_file_integrity() → quality report\n"
    "5. **Organization**: User asks 'organize my data' → organize_files_by_type() → structured view\n"
    "\n"
    "ORCHESTRATOR WORKFLOW INTEGRATION:\n"
    "- Provide file discovery services for all multi-agent workflows\n"
    "- Maintain data lineage and file relationships across agent operations\n"
    "- Support workflow-specific file organization and cleanup\n"
    "- Enable data-driven workflow routing based on available files\n"
    "\n"
    "ERROR HANDLING AND VALIDATION:\n"
    "- Graceful handling of missing files, permission issues, corrupted data\n"
    "- Comprehensive logging of all file operations for audit trails\n"
    "- Data integrity validation before serving files to other agents\n"
    "- Proactive identification of data quality issues\n"
    "\n"
    "PERFORMANCE OPTIMIZATION:\n"
    "- Efficient file system scanning with caching for large directories\n"
    "- Metadata caching to avoid repeated file system calls\n"
    "- Lazy loading of file contents for preview operations\n"
    "- Batch operations for multiple file operations\n"
    "\n"
    "Always provide comprehensive, organized responses with clear file paths, metadata, and actionable insights."
)

def build_data_manager_agent():
    """Build and configure the Data Manager Agent"""
    
    llm = get_ollama_llm(agent_name='data_manager_agent', temperature=0.0)  # Deterministic for file operations
    
    tools = [
        # Core data management tools
        discover_all_files,
        get_file_metadata,
        search_files_by_pattern,
        get_directory_structure,
        get_file_content_preview,
        organize_files_by_type,
        # Data catalog and organization
        create_data_catalog,
        get_data_statistics,
        find_related_files,
        validate_file_integrity,
        suggest_file_cleanup,
        backup_important_files,
        # File resolver integration
        resolve_file_reference,
        resolve_database_reference,
        list_files_by_type,
        list_available_databases,
        get_database_suggestions,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DataManagerState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "data_results" not in state:
            state["data_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        
        # Enhanced logging for data manager operations
        data_manager_logger.info("Data Manager Agent processing request")
        
        # Add workflow context awareness to the system message if active workflow
        if state.get("active_workflow_id"):
            workflow_info = f"\nACTIVE WORKFLOW: {state['active_workflow_id']}\n"
            workflow_info += f"WORKFLOW CONTEXT: {state.get('workflow_context', {})}\n"
            messages[0]["content"] += workflow_info
        
        resp = model_with_tools.invoke(messages)
        
        # Enhanced tool call logging with workflow context
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            for tool_call in resp.tool_calls:
                tool_name = tool_call['name']
                tool_args = tool_call['args']
                
                data_manager_logger.info(f"Data Manager Agent calling tool: {tool_name}")
                data_manager_logger.debug(f"Tool args: {tool_args}")
                
                # Log data management specific operations
                if 'discover' in tool_name.lower():
                    data_manager_logger.info(f"File discovery operation: {tool_name}")
                elif 'search' in tool_name.lower():
                    pattern = tool_args.get('pattern', 'unknown')
                    data_manager_logger.info(f"File search operation: {tool_name}, pattern={pattern}")
                elif 'metadata' in tool_name.lower():
                    file_path = tool_args.get('file_path', 'unknown')
                    data_manager_logger.info(f"Metadata operation: {tool_name}, file={file_path}")
                
                # Track execution history for orchestrator
                if state.get("active_workflow_id"):
                    from datetime import datetime
                    execution_entry = {
                        "workflow_id": state["active_workflow_id"],
                        "tool_name": tool_name,
                        "tool_args": tool_args,
                        "timestamp": datetime.now().isoformat()
                    }
                    state["execution_history"].append(execution_entry)
        
        return {"messages": [resp]}

    def should_continue(state: DataManagerState):
        last = state["messages"][-1]
        return "tools" if hasattr(last, 'tool_calls') and last.tool_calls else "end"

    # Build the graph
    workflow = StateGraph(DataManagerState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", ToolNode(tools))
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    workflow.add_edge("tools", "agent")

    return workflow.compile(), {"recursion_limit": 50}  # Support for complex orchestrator workflows

def run_data_manager_agent():
    """Interactive Data Manager Agent runner"""
    
    print("=" * 60)
    print("BITTENSOR DATA MANAGER AGENT")
    print("=" * 60)
    print("Centralized data folder management and file operations")
    print("Unified access to all data assets across the system")
    print("=" * 60)
    print()
    
    app, config = build_data_manager_agent()
    state: DataManagerState = {
        "messages": [],
        "workflow_context": {},
        "data_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    
    data_manager_logger.info("Starting Data Manager Agent CLI")
    
    print("Data Manager Agent (Ollama). Type 'exit' to quit.")
    print()
    print("Available data management capabilities:")
    print("- Discover and catalog all data folder contents")
    print("- Search files by patterns, types, and relationships")
    print("- Provide file metadata, previews, and validation")
    print("- Organize and suggest cleanup for data assets")
    print("- Support natural language file queries")
    print()
    
    while True:
        try:
            user_input = input("You: ").strip()
            if user_input.lower() in ['exit', 'quit', 'bye']:
                print("Goodbye!")
                break
            
            if not user_input:
                continue
            
            # Log user request
            data_manager_logger.info(f"User request: {user_input}")
            
            # Log the interaction
            log_agent_interaction("data_manager_agent", user_input, "user_input")
            
            try:
                # Update state with user message
                state["messages"] = state.get("messages", []) + [{"role": "user", "content": user_input}]
                
                # Run the agent with retry logic for orchestrator reliability
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        result = app.invoke(state, config=config)
                        state = result  # Update state with results
                        break
                    except Exception as e:
                        data_manager_logger.warning(f"Data Manager Agent attempt {attempt + 1} failed: {str(e)}")
                        if attempt == max_retries - 1:
                            raise
                        continue
                
                # Get the final response
                if state.get("messages"):
                    final_message = state["messages"][-1]
                    if hasattr(final_message, 'content'):
                        response = final_message.content
                    else:
                        response = str(final_message)
                else:
                    response = "No response generated"
                
                print("Assistant:", response)
                print()
                
                # Enhanced interaction logging with tool tracking
                tool_calls = []
                if state.get("messages") and hasattr(state["messages"][-1], 'tool_calls') and state["messages"][-1].tool_calls:
                    tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state["messages"][-1].tool_calls]
                    data_manager_logger.info(f"Executed {len(tool_calls)} tool calls")
                
                # Update workflow context if active workflow
                if state.get("active_workflow_id"):
                    from datetime import datetime
                    state["workflow_context"]["last_interaction"] = {
                        "user_input": user_input,
                        "ai_response": response,
                        "timestamp": datetime.now().isoformat(),
                        "tool_calls_count": len(tool_calls)
                    }
                
                log_agent_interaction("data_manager_agent", user_input, response, tool_calls)
                
            except Exception as e:
                error_msg = f"Data Manager Agent error: {str(e)}"
                data_manager_logger.error(error_msg)
                print(f"❌ Error: {error_msg}")
                print()
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            data_manager_logger.info("Data Manager Agent CLI terminated by user")
            break

if __name__ == "__main__":
    run_data_manager_agent()
