"""
Data Manager Agent - Centralized data folder management and file operations.

Purpose: Provides unified interface for data discovery, metadata management,
file organization, and data catalog services across all agents.

Core tools:
- discover_all_files, get_file_metadata, search_files_by_pattern
- get_directory_structure, get_file_content_preview, organize_files_by_type
- create_data_catalog, get_data_statistics, find_related_files
- validate_file_integrity, suggest_file_cleanup, backup_important_files
- resolve_file_reference, resolve_database_reference, list_files_by_type

Documentation: data_manager_agent.md
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Annotated, List, Dict, Any

# Use centralized configuration loading
from config.config import config_manager, get_ollama_llm

# Ensure configuration is loaded
config_manager.load_environment()

try:
    from typing_extensions import TypedDict
except Exception:
    from typing import TypedDict  # type: ignore

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:
    # Provide a helpful error at import time for the runner.
    def build_data_manager_agent():
        raise ImportError(f"LangGraph dependencies not available: {e}")
    
    # Exit early if we can't import the required dependencies
    import sys
    if __name__ == "__main__":
        print(f"Error: {e}")
        sys.exit(1)
else:
    # Import tools
    from tools.tools_data_manager import (
        discover_all_files,
        get_file_metadata,
        search_files_by_pattern,
        get_directory_structure,
        get_file_content_preview,
        organize_files_by_type,
        create_data_catalog,
        get_data_statistics,
        find_related_files,
        validate_file_integrity,
        suggest_file_cleanup,
        backup_important_files
    )
    
    from tools.tools_file_resolver import (
        resolve_file_reference,
        resolve_database_reference,
        list_files_by_type,
        list_available_databases
    )

    class DataManagerState(TypedDict):
        messages: Annotated[List[BaseMessage], add_messages]
        workflow_context: Dict[str, Any]
        active_workflow_id: str
        data_results: Dict[str, Any]
        execution_history: List[Dict[str, Any]]

    def build_data_manager_agent():
        """Build the data manager agent with comprehensive data management tools."""
        
        # Get LLM
        llm = get_ollama_llm()
        
        # Collect all tools
        tools = [
            # Core data management tools
            discover_all_files,
            get_file_metadata,
            search_files_by_pattern,
            get_directory_structure,
            get_file_content_preview,
            organize_files_by_type,
            create_data_catalog,
            get_data_statistics,
            find_related_files,
            validate_file_integrity,
            suggest_file_cleanup,
            backup_important_files,
            # File resolver tools
            resolve_file_reference,
            resolve_database_reference,
            list_files_by_type,
            list_available_databases
        ]
        
        # Bind tools to model
        model_with_tools = llm.bind_tools(tools)
        
        # System prompt
        system_prompt = """You are the Data Manager Agent, providing centralized data folder management and file operations for the Bittensor ecosystem.

CORE CAPABILITIES:
- File Discovery: Complete data folder inventory across all directories
- Metadata Management: File sizes, timestamps, content summaries, integrity validation
- Data Organization: Categorization by type, directory structure analysis
- Content Preview: Safe preview of CSV, JSON, database, and text files
- Data Catalog: Searchable catalog of all data assets with descriptions
- File Validation: Integrity checks for CSV, JSON, and database files
- Cleanup Management: Identify old, large, duplicate, and empty files
- Backup Services: Automated backup of critical files with organization

TOOL USAGE PRIORITY:
1. Use discover_all_files() for comprehensive data folder inventory
2. Use get_file_metadata() for detailed file information
3. Use resolve_file_reference() for user-friendly file access
4. Use create_data_catalog() for searchable asset catalogs
5. Use validate_file_integrity() before operations
6. Use suggest_file_cleanup() for optimization recommendations

USER-FRIENDLY APPROACH:
- Always use friendly file references instead of raw paths
- Provide comprehensive metadata with file listings
- Suggest optimizations and cleanup opportunities
- Create organized backup strategies
- Support natural language file queries
- Maintain searchable data catalogs

RESPONSE FORMAT:
- Provide clear file inventories with metadata
- Include statistics and summaries
- Offer cleanup and optimization recommendations
- Show file relationships and dependencies
- Present data in organized, searchable formats

You serve as the unified interface for data access patterns throughout the system."""

        def call_model(state: DataManagerState):
            messages = state["messages"]
            response = model_with_tools.invoke([{"role": "system", "content": system_prompt}] + messages)
            return {"messages": [response]}

        def call_tools(state: DataManagerState):
            messages = state["messages"]
            last_message = messages[-1]
            tool_calls = last_message.tool_calls
            
            # Track workflow context if available
            workflow_id = state.get("active_workflow_id", "")
            
            # Execute tools and track results
            results = []
            for tool_call in tool_calls:
                try:
                    # Find and execute the tool
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    
                    # Execute tool
                    for tool in tools:
                        if hasattr(tool, 'name') and tool.name == tool_name:
                            result = tool.invoke(tool_args)
                            results.append(result)
                            
                            # Store results in state for downstream agents
                            if "data_results" not in state:
                                state["data_results"] = {}
                            state["data_results"][tool_name] = result
                            break
                    
                    # Track execution history
                    if "execution_history" not in state:
                        state["execution_history"] = []
                    state["execution_history"].append({
                        "tool": tool_name,
                        "args": tool_args,
                        "workflow_id": workflow_id,
                        "timestamp": str(datetime.now())
                    })
                    
                except Exception as e:
                    results.append(f"Error executing {tool_call['name']}: {str(e)}")
            
            return {"messages": [AIMessage(content=str(results))]}

        # Build the graph
        workflow = StateGraph(DataManagerState)
        
        workflow.add_node("agent", call_model)
        workflow.add_node("tools", call_tools)
        
        workflow.add_edge(START, "agent")
        workflow.add_conditional_edges(
            "agent",
            lambda x: "tools" if x["messages"][-1].tool_calls else END
        )
        workflow.add_edge("tools", "agent")
        
        return workflow.compile({"recursion_limit": 50})

if __name__ == "__main__":
    # For testing
    agent = build_data_manager_agent()
    print("Data Manager Agent built successfully!")
