"""
OHLC Manager Agent
Advanced agent for managing OHLC data files with natural language commands.
Handles cleanup, combining, time-based filtering, and intelligent data management.
"""

from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama
import json
import re
from datetime import datetime
from config.logging_config import get_logger
ohlc_logger = get_logger("ohlc_manager_agent", extra={"agent":"ohlc_manager"})

# Import all OHLC management tools
from tools.tools_ohlc_manager import (
    analyze_ohlc_folder_status,
    cleanup_empty_ohlc_files, 
    cleanup_old_ohlc_files,
    find_ohlc_files_by_criteria,
    combine_ohlc_files,
    get_ohlc_dataframe_in_memory,
    smart_ohlc_cleanup_suggestions
)

class OhlcManagerState(TypedDict):
    messages: Annotated[list, "Messages in the conversation"]
    current_operation: str
    last_result: dict
    workflow_context: dict
    active_workflow_id: str
    ohlc_results: dict
    execution_history: list

def get_ollama_llm():
    """Get Ollama LLM with optimal settings for tool calling"""
    return ChatOllama(
        model="gpt-oss:20b",  # Better function calling support
        temperature=0.1,
        num_ctx=4096
    )

def process_ohlc_request(state: OhlcManagerState):
    """Process OHLC management requests with advanced natural language understanding"""
    try:
        messages = state.get("messages", [])
        if not messages:
            return {"messages": [{"role": "assistant", "content": "How can I help you manage your OHLC data? I can clean up files, combine data from specific subnets, or provide folder statistics."}]}
        
        user_message = messages[-1]
        user_input = user_message.get("content", "").lower()
        
        ohlc_logger.info(f"Processing OHLC request: {user_input}")
        
        # Initialize response context
        response_data = {
            "messages": messages,
            "current_operation": "processing_request",
            "last_result": {},
            "workflow_context": state.get("workflow_context", {}),
            "active_workflow_id": state.get("active_workflow_id", ""),
            "ohlc_results": state.get("ohlc_results", {}),
            "execution_history": state.get("execution_history", [])
        }
        
        # Retry logic for robust operation
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Natural language command parsing
                if any(word in user_input for word in ["status", "analyze", "stats", "overview"]):
                    result = analyze_ohlc_folder_status.invoke({})
                    response_data["current_operation"] = "folder_analysis"
                    
                elif any(word in user_input for word in ["cleanup", "clean", "empty", "remove empty"]):
                    dry_run = "dry run" in user_input or "test" in user_input
                    result = cleanup_empty_ohlc_files.invoke({"dry_run": dry_run})
                    response_data["current_operation"] = "cleanup_empty_files"
                    
                elif any(word in user_input for word in ["old files", "delete old", "cleanup old"]):
                    # Extract days if mentioned
                    days_match = re.search(r'(\d+)\s*days?', user_input)
                    days_old = int(days_match.group(1)) if days_match else 7
                    dry_run = "dry run" in user_input or "test" in user_input
                    result = cleanup_old_ohlc_files.invoke({"days_old": days_old, "dry_run": dry_run})
                    response_data["current_operation"] = "cleanup_old_files"
                    
                elif any(word in user_input for word in ["combine", "merge", "join"]):
                    # Extract subnet IDs from user input
                    subnet_matches = re.findall(r'subnet[s]?\s*(\d+(?:,\s*\d+)*)', user_input)
                    if subnet_matches:
                        subnet_str = subnet_matches[0]
                        subnet_ids = [int(x.strip()) for x in subnet_str.split(',')]
                    else:
                        # Look for individual numbers that might be subnet IDs
                        numbers = re.findall(r'\b(\d+)\b', user_input)
                        subnet_ids = [int(n) for n in numbers if 0 <= int(n) <= 200]
                    
                    # Extract time constraint
                    hours_back = None
                    if "past" in user_input and "hour" in user_input:
                        hours_match = re.search(r'past\s*(\d+)\s*hours?', user_input)
                        if hours_match:
                            hours_back = int(hours_match.group(1))
                    
                    if subnet_ids:
                        if "dataframe" in user_input or "memory" in user_input:
                            result = get_ohlc_dataframe_in_memory.invoke({
                                "subnet_ids": subnet_ids,
                                "hours_back": hours_back
                            })
                            response_data["current_operation"] = "load_dataframe"
                        else:
                            result = combine_ohlc_files.invoke({
                                "subnet_ids": subnet_ids,
                                "hours_back": hours_back
                            })
                            response_data["current_operation"] = "combine_files"
                    else:
                        result = {"error": "Please specify subnet IDs (e.g., 'combine subnets 1,27,83,55')"}
                    
                elif any(word in user_input for word in ["find", "search", "filter"]):
                    # Parse search criteria
                    subnet_ids = None
                    hours_back = None
                    timeframe = None
                    
                    # Extract subnet IDs
                    subnet_matches = re.findall(r'subnet[s]?\s*(\d+(?:,\s*\d+)*)', user_input)
                    if subnet_matches:
                        subnet_str = subnet_matches[0]
                        subnet_ids = [int(x.strip()) for x in subnet_str.split(',')]
                    
                    # Extract time constraint
                    if "hour" in user_input:
                        hours_match = re.search(r'(\d+)\s*hours?', user_input)
                        if hours_match:
                            hours_back = int(hours_match.group(1))
                    
                    # Extract timeframe
                    if "1m_1h" in user_input:
                        timeframe = "1m_1h"
                    elif "1h_1h" in user_input:
                        timeframe = "1h_1h"
                    
                    result = find_ohlc_files_by_criteria.invoke({
                        "subnet_ids": subnet_ids,
                        "hours_back": hours_back,
                        "timeframe": timeframe
                    })
                    response_data["current_operation"] = "find_files"
                    
                elif any(word in user_input for word in ["suggest", "recommendation", "advice"]):
                    result = smart_ohlc_cleanup_suggestions.invoke({})
                    response_data["current_operation"] = "cleanup_suggestions"
                    
                else:
                    # Default to folder analysis for general queries
                    result = analyze_ohlc_folder_status.invoke({})
                    response_data["current_operation"] = "folder_analysis"
                    
                # Store results and update state
                response_data["last_result"] = result
                response_data["ohlc_results"][response_data["current_operation"]] = result
                response_data["execution_history"].append({
                    "operation": response_data["current_operation"],
                    "timestamp": str(datetime.now()),
                    "success": "error" not in result,
                    "workflow_id": response_data["active_workflow_id"]
                })
                
                # Generate human-readable response
                assistant_message = format_ohlc_response(result, response_data["current_operation"])
                response_data["messages"].append({"role": "assistant", "content": assistant_message})
                
                ohlc_logger.info(f"OHLC operation completed: {response_data['current_operation']}")
                return response_data
                
            except Exception as e:
                ohlc_logger.error(f"OHLC operation attempt {attempt + 1} failed: {str(e)}")
                if attempt == max_retries - 1:
                    error_response = {
                        "messages": messages + [{"role": "assistant", "content": f"Error processing OHLC request: {str(e)}"}],
                        "current_operation": "error",
                        "last_result": {"error": str(e)},
                        "workflow_context": state.get("workflow_context", {}),
                        "execution_history": response_data["execution_history"] + [{
                            "operation": "error",
                            "timestamp": str(datetime.now()),
                            "error": str(e)
                        }]
                    }
                    return error_response
                continue
        
    except Exception as e:
        ohlc_logger.error(f"Critical error in OHLC processing: {str(e)}")
        return {
            "messages": [{"role": "assistant", "content": f"Critical error: {str(e)}"}],
            "current_operation": "critical_error",
            "last_result": {"error": str(e)}
        }

def format_ohlc_response(result: dict, operation: str) -> str:
    """Format OHLC operation results into human-readable responses"""
    
    if "error" in result:
        return f"❌ **Error in {operation}**: {result['error']}"
    
    if operation == "folder_analysis":
        stats = result
        response = f"""📊 **OHLC Folder Analysis**

**File Statistics:**
- Total files: {stats['total_files']}
- Empty (0 bytes): {stats.get('empty_files', 0)}
- Empty (0 rows): {stats.get('row_empty_files', 0)} ⚠️
- Files with data: {stats.get('files_with_rows', stats.get('non_empty_files', 0))}
- Total size: {stats['total_size_bytes'] / 1024:.1f} KB

**File Patterns:**
"""
        for pattern, count in stats.get('file_patterns', {}).items():
            response += f"- {pattern}: {count} files\n"
        
        if stats.get('date_range'):
            response += f"\n**Date Range:** {stats['date_range']['earliest']} to {stats['date_range']['latest']}"
        
        try:
            empty_like = int(stats.get('empty_files', 0) or 0) + int(stats.get('row_empty_files', 0) or 0)
        except Exception:
            empty_like = stats.get('empty_files', 0)
        if empty_like and empty_like > 0:
            response += f"\n\n💡 **Suggestion:** Run cleanup to remove {empty_like} empty/zero-row files"
            
        return response
    
    elif operation == "cleanup_empty_files":
        if result.get("dry_run"):
            return f"🔍 **Dry Run Complete**: Found {result['empty_files_found']} empty files that would be deleted. Use `cleanup empty files` (without 'dry run') to actually delete them."
        else:
            return f"🗑️ **Cleanup Complete**: Deleted {result.get('files_actually_deleted', 0)} empty files out of {result['empty_files_found']} found."
    
    elif operation == "cleanup_old_files":
        if result.get("dry_run"):
            return f"🔍 **Dry Run Complete**: Found {result['old_files_found']} files older than cutoff date that would be deleted."
        else:
            return f"🗑️ **Old Files Cleanup**: Deleted {result.get('files_actually_deleted', 0)} old files."
    
    elif operation == "combine_files":
        if result.get("success"):
            return f"""✅ **Files Combined Successfully**
            
**Output:** `{result['output_file']}`
**Data:** {result['total_rows']} rows, {result['total_columns']} columns
**Sources:** {result['files_processed']} files from subnets {result['subnet_ids']}
**Size:** {result['dataframe_info']['memory_usage']}

Files processed: {', '.join(result['files_list'])}"""
        else:
            return f"❌ **Combine Failed**: {result.get('error', 'Unknown error')}"
    
    elif operation == "load_dataframe":
        if result.get("success"):
            return f"""📈 **DataFrame Loaded in Memory**
            
**Shape:** {result['shape'][0]} rows × {result['shape'][1]} columns
**Memory:** {result['memory_usage_kb']} KB
**Subnets:** {result['unique_subnets']}
**Files:** {result['files_processed']} processed

**Sample Data Preview:**
{format_sample_data(result.get('sample_data', []))}"""
        else:
            return f"❌ **Load Failed**: {result.get('error', 'Unknown error')}"
    
    elif operation == "find_files":
        files = result.get('files', [])
        criteria = result.get('criteria', {})
        
        response = f"🔍 **Found {len(files)} files matching criteria:**\n\n"
        
        if criteria.get('subnet_ids'):
            response += f"**Subnets:** {criteria['subnet_ids']}\n"
        if criteria.get('hours_back'):
            response += f"**Time Range:** Past {criteria['hours_back']} hours\n"
        if criteria.get('timeframe'):
            response += f"**Timeframe:** {criteria['timeframe']}\n"
        
        response += "\n**Files:**\n"
        for file_info in files[:10]:  # Show first 10
            size_kb = file_info['size'] / 1024 if file_info['size'] > 0 else 0
            response += f"- {file_info['filename']} ({size_kb:.1f} KB)\n"
        
        if len(files) > 10:
            response += f"... and {len(files) - 10} more files"
            
        return response
    
    elif operation == "cleanup_suggestions":
        suggestions = result.get('suggestions', [])
        response = f"💡 **Smart Cleanup Suggestions** ({len(suggestions)} recommendations):\n\n"
        
        for i, suggestion in enumerate(suggestions, 1):
            priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(suggestion['priority'], "⚪")
            response += f"{priority_emoji} **{suggestion['action']}**\n"
            response += f"   Command: `{suggestion['command']}`\n"
            response += f"   Benefit: {suggestion['benefit']}\n\n"
        
        if not suggestions:
            response += "✅ No cleanup needed - your OHLC folder looks good!"
            
        return response
    
    else:
        return f"✅ Operation '{operation}' completed successfully"

def format_sample_data(sample_data):
    """Format sample data for display"""
    if not sample_data:
        return "No sample data available"
    
    # Show first few rows in a readable format
    output = ""
    for i, row in enumerate(sample_data[:3]):
        output += f"Row {i+1}: "
        # Show key columns if they exist
        key_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 'subnet_id']
        shown_cols = []
        for col in key_cols:
            if col in row:
                shown_cols.append(f"{col}={row[col]}")
        output += ", ".join(shown_cols) + "\n"
    
    return output

def build_ohlc_manager_agent():
    """Build the OHLC Manager Agent using StateGraph"""
    
    # Create the state graph
    workflow = StateGraph(OhlcManagerState)
    
    # Add nodes
    workflow.add_node("process_request", process_ohlc_request)
    
    # Set entry point
    workflow.set_entry_point("process_request")
    
    # Add edges
    workflow.add_edge("process_request", END)
    
    # Compile the graph
    return workflow.compile(checkpointer=None, debug=False)

# Create the agent instance
ohlc_manager_agent = build_ohlc_manager_agent()

# Agent system prompt for orchestrator integration
OHLC_MANAGER_SYSTEM_PROMPT = """
You are an OHLC Data Management Specialist for the Bittensor trading system.

**CORE CAPABILITIES:**
- Clean up empty and old OHLC files with intelligent suggestions
- Combine OHLC data from multiple subnets with time-based filtering
- Load OHLC data into memory for immediate analysis
- Find files by subnet IDs, timeframes, and date ranges
- Provide folder statistics and health analysis
- Natural language command processing for data operations

**NATURAL LANGUAGE EXAMPLES:**
- "Clean up empty files" → cleanup_empty_ohlc_files()
- "Combine OHLC data from subnets 1,27,83,55 from the past 24 hours" → combine_ohlc_files()
- "Load subnets 35,82 data into dataframe" → get_ohlc_dataframe_in_memory()
- "Find files for subnet 21 from past 6 hours" → find_ohlc_files_by_criteria()
- "Show folder status" → analyze_ohlc_folder_status()
- "Give cleanup suggestions" → smart_ohlc_cleanup_suggestions()

**INTEGRATION FEATURES:**
- Works with existing subnet_data_agent for fresh data collection
- Feeds cleaned data to analysis_agent for advanced analytics
- Orchestrator-compatible with workflow context tracking
- File management for optimized storage and performance

**ADVANCED FEATURES:**
- Time-based filtering (hours_back parameter)
- Subnet-specific data combination
- In-memory DataFrame operations
- Smart cleanup with dry-run capabilities
- Comprehensive folder health monitoring

Always provide clear, actionable responses with file counts, data sizes, and next steps.
"""
