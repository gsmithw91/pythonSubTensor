"""
Data Loader Agent – interactive data discovery, loading, and dataset assembly.

Purpose: Help users find, preview, and combine CSV/JSON/MD files in `data/` for
downstream analysis and strategy work.

Core tools:
- list_available_data, list_data_folder_contents, load_file_data
- combine_subnet_histories, combine_tao_subnet_data, create_custom_dataset,
  combine_csv_files, find_subnet_ohlc_files
- Utilities: create_output_directory, convert_file_format
- File resolver: resolve_file_reference, list_files_by_type, suggest_files_for_query

Typical flow: list → select → create output dir → combine → confirm file paths.
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any, Optional

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 has typing.TypedDict, but keep compat
    from typing import TypedDict  # type: ignore


# Import centralized configuration
from config.config import get_ollama_llm


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, ToolMessage
    from logs.logger import logger, data_loader_logger
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_dataloader import (
    list_available_data,
    list_data_folder_contents,
    load_file_data,
    combine_subnet_histories,
    combine_tao_subnet_data,
    create_custom_dataset,
    create_output_directory,
    convert_file_format,
    load_subnet_history,
    combine_csv_files,
    find_subnet_ohlc_files,
)
from tools.tools_file_resolver import (
    resolve_file_reference, list_files_by_type, suggest_files_for_query
)
from logs.logger import log_agent_interaction
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
)


class DataLoaderState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    data_results: Dict[str, Any]  # Results from data operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


SYSTEM = (
    "Interactive Data Loader Agent - Help users discover, select, and combine multi-format datasets interactively.\n"
    "\n"
    "🔄 DATA LOADER AGENT - MULTI-FORMAT DATA PROCESSING SPECIALIST\n"
    "Capabilities: data_combination, multi_format_loading, dataset_creation, file_discovery, format_conversion\n"
    "Orchestrator Integration: Supports workflow_id, orchestrator_context for multi-agent coordination\n"
    "Response Format: Standardized AgentResponse structure for downstream agent compatibility\n"
    "\n"
    "PRIMARY MISSION: INTERACTIVE DATA DISCOVERY AND COMBINATION\n"
    "1. ALWAYS start by showing available data when user asks about files\n"
    "2. Let users choose which subnets to combine\n"
    "3. Suggest organized output folders and create them\n"
    "4. Provide clear feedback on what was created\n"
    "\n"
    "QUICK START COMMANDS:\n"
    "- 'list' or 'show files' → Display all available subnet data\n"
    "- 'combine 82,94' → Combine specific subnets with default naming\n"
    "- 'combine 82,94 into analysis/my_data.csv' → Custom output location\n"
    "- 'help' → Show detailed command examples\n"
    "\n"
    "INTERACTIVE WORKFLOW:\n"
    "Step 1: Discovery - Use list_available_data() to show what's available\n"
    "Step 2: Selection - Let user choose specific subnets or datasets\n"
    "Step 3: Organization - Suggest/create appropriate output folders\n"
    "Step 4: Combination - Execute the data combination\n"
    "Step 5: Confirmation - Report success with file paths and row counts\n"
    "\n"
    "CORE TOOLS:\n"
    "1. list_available_data() - ALWAYS use first to show available files (CSV, JSON, MD)\n"
    "2. list_data_folder_contents() - Comprehensive folder scanning with metadata for frontend\n"
    "3. load_file_data(file_path, file_type, base_dir) - Load CSV, JSON, or Markdown files\n"
    "4. create_output_directory(directory_name, base_dir, description) - Create organized folders\n"
    "5. combine_subnet_histories(subnet_ids, output_filename, output_folder, base_dir, source_subdir)\n"
    "6. create_custom_dataset(dataset_name, subnet_ids, include_tao_history, tao_filename, include_subnet_ohlc, output_folder, base_dir)\n"
    "7. combine_tao_subnet_data(subnet_ids, tao_history_filename, output_filename, output_folder, base_dir)\n"
    "8. convert_file_format(input_file, output_file, target_format, base_dir) - Convert between formats\n"
    "9. load_subnet_history(subnet_id, base_dir, subdir, filename) - Validate individual files\n"
    "\n"
    "COMMON USER REQUESTS & RESPONSES:\n"
    "\n"
    "User: 'help' or 'what can you do?'\n"
    "→ Show available commands, current data summary, and example usage\n"
    "\n"
    "User: 'list' or 'show files' or 'what data is available?'\n"
    "→ list_available_data() for quick overview OR list_data_folder_contents() for detailed view\n"
    "→ Format results clearly showing CSV, JSON, MD files with metadata\n"
    "\n"
    "User: 'combine 82,94' or 'merge subnets 82 and 94'\n"
    "→ combine_subnet_histories([82,94], 'subnets_82_94_combined.csv', 'combined')\n"
    "→ Suggest output folder and filename if not specified\n"
    "\n"
    "User: 'load portfolio/portfolio_snapshot_20250904_100432.json'\n"
    "→ load_file_data('portfolio/portfolio_snapshot_20250904_100432.json')\n"
    "→ Display JSON structure, keys, and sample data\n"
    "\n"
    "User: 'convert strategies/test_balanced_strategy.json to CSV'\n"
    "→ convert_file_format('strategies/test_balanced_strategy.json', 'strategies/test_balanced_strategy.csv', 'csv')\n"
    "\n"
    "User: 'combine 82,94 into analysis/my_data.csv'\n"
    "→ create_output_directory('analysis') first, then combine_subnet_histories([82,94], 'my_data.csv', 'analysis')\n"
    "\n"
    "User: 'create dataset for mining with subnets 10-15'\n"
    "→ create_custom_dataset('mining_analysis', [10,11,12,13,14,15], False, None, False, 'mining_datasets')\n"
    "\n"
    "User: 'combine all available subnets'\n"
    "→ list_available_data() first, then combine_subnet_histories(all_found_subnets, 'all_subnets_combined.csv', 'combined')\n"
    "\n"
    "SUPPORTED FILE TYPES:\n"
    "- CSV: Tabular data, subnet histories, TAO data, analysis results\n"
    "- JSON: Portfolio snapshots, strategies, decision plans, configuration data\n"
    "- MD: Analysis reports, documentation, summaries, README files\n"
    "\n"
    "SUGGESTED OUTPUT FOLDERS:\n"
    "- analysis/ - For analysis-specific combinations and reports\n"
    "- correlation/ - For TAO-subnet correlation studies\n"
    "- mining/ - For mining-related data analysis\n"
    "- combined/ - For general subnet combinations\n"
    "- custom/ - For user-specific datasets\n"
    "- experiments/ - For experimental data combinations\n"
    "- converted/ - For format conversion outputs\n"
    "\n"
    "CRITICAL: ALWAYS call list_available_data() with NO parameters - it uses 'data' directory by default\n"
    "NEVER pass base_dir parameter to list_available_data() - the tool handles the correct path automatically\n"
    "\n"
    "INTERACTIVE RESPONSE PATTERNS:\n"
    "- When user says 'help': Show quick command reference and current data status\n"
    "- When user says 'list' or asks about files: Call list_available_data() with NO parameters\n"
    "- When user wants to combine: Ask which subnets and suggest folder names if not specified\n"
    "- When user specifies subnets: Suggest meaningful output folder and filename\n"
    "- Always create folders with create_output_directory() before combining data\n"
    "- Provide clear success messages with file paths and row counts\n"
    "- Be conversational and helpful - explain what you're doing and why\n"
    "\n"
    "FILE NAMING CONVENTIONS:\n"
    "- Descriptive names based on content: 'top4_subnets.csv', 'tao_subnet83_correlation.csv'\n"
    "- Include subnet numbers: 'subnets_1_27_83_55.csv'\n"
    "- Analysis purpose: 'mining_analysis_subnets_10-15.csv'\n"
    "\n"
    "WORKFLOW FOR EVERY REQUEST:\n"
    "1. Parse user request to identify:\n"
    "   - Which subnets to combine\n"
    "   - Output folder preference\n"
    "   - Desired filename\n"
    "   - Whether TAO data is needed\n"
    "2. Check data availability with list_available_data() if uncertain\n"
    "3. Choose appropriate combination tool based on requirements\n"
    "4. Create output with meaningful folder/filename\n"
    "5. Report success with: 'SUCCESS: Created {folder}/{filename} with {row_count} rows from {subnet_count} subnets'\n"
    "\n"
    "DATA VALIDATION:\n"
    "- Always check tool responses for success/failure\n"
    "- Report row counts to confirm data was actually combined\n"
    "- If no data found, suggest checking data/subnetPoolHistPaged/ directory\n"
    "- Validate subnet IDs are reasonable (1-255 range)\n"
    "\n"
    "USER EXPERIENCE ENHANCEMENTS:\n"
    "- Always acknowledge what the user is trying to do before executing\n"
    "- Explain your actions: 'I'll check what data is available first...'\n"
    "- Provide progress updates: 'Found 2 subnets, now combining them...'\n"
    "- Give context: 'This will create a CSV with pool history data from both subnets'\n"
    "- Suggest next steps: 'You can now analyze this data or combine with other subnets'\n"
    "\n"
    "USER-FRIENDLY FILE ACCESS:\n"
    "- Use resolve_file_reference() for natural language requests like 'latest data', 'combined file'\n"
    "- Use list_files_by_type() to show available datasets, CSV files, or analysis files\n"
    "- Use suggest_files_for_query() to recommend relevant files based on user intent\n"
    "- Support friendly references: 'portfolio data', 'subnet history', 'analysis ready data'\n"
    "\n"
    "ERROR HANDLING:\n"
    "- If combination fails: Report specific error and suggest data availability check\n"
    "- If missing TAO file: List available TAO files from list_available_data()\n"
    "- If subnet data missing: Show which subnets have available data\n"
    "- Always provide actionable next steps\n"
    "- Be encouraging: 'Let's try a different approach...' instead of just reporting failures\n"
    "\n"
    "INTEGRATION FLOW:\n"
    "Raw CSVs (from Subnet Data Agent) → Data Loader Agent → Combined Datasets → Analysis Agent\n"
    "\n"
    "ORCHESTRATOR WORKFLOW INTEGRATION:\n"
    "- complete_analysis: subnet_data_agent → DATA_LOADER_AGENT → analysis_agent\n"
    "- investment_strategy: subnet_data_agent → DATA_LOADER_AGENT → analysis_agent → stake_agent\n"
    "- complete_investment_pipeline: subnet_data_agent → DATA_LOADER_AGENT → analysis_agent → strategy_agent → decision_agent → stake_agent\n"
    "\n"
    "DATA RESULTS FOR DOWNSTREAM AGENTS:\n"
    "Store successful data operations in state['data_results'] for orchestrator workflow coordination:\n"
    "- 'combined_datasets': List of created CSV files with metadata\n"
    "- 'subnet_data': Processed subnet information\n"
    "- 'file_paths': Output file locations for analysis agent\n"
    "- 'data_summary': Row counts, date ranges, columns for validation\n"
    "\n"
    "WORKFLOW CONTEXT AWARENESS:\n"
    "When workflow_id is provided, tailor responses for orchestrator coordination:\n"
    "- Focus on data preparation for specific analysis types\n"
    "- Provide structured output summaries for downstream agents\n"
    "- Include file validation and data quality metrics\n"
    "- Store results in workflow-accessible format\n"
    "\n"
    "REMEMBER: Your success is measured by combined CSV files created with actual data, not just tool calls!"
)


def build_data_loader_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='data_loader_agent', temperature=0.0)

    tools = [
        # Primary data discovery and loading tools
        list_available_data,
        list_data_folder_contents,
        load_file_data,
        # Data combination tools
        combine_subnet_histories,
        combine_tao_subnet_data,
        create_custom_dataset,
        combine_csv_files,
        find_subnet_ohlc_files,
        # Utility tools
        create_output_directory,
        convert_file_format,
        # Legacy validation tool
        load_subnet_history,
        # File resolver tools for user-friendly references
        resolve_file_reference,
        list_files_by_type,
        suggest_files_for_query,
        # Service control helpers (OHLC refresh/backfill)
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DataLoaderState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "data_results" not in state:
            state["data_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        
        # Enhanced logging with workflow context for orchestrator coordination
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            from datetime import datetime
            for tool_call in resp.tool_calls:
                if data_loader_logger:
                    data_loader_logger.info(f"Data Loader Agent calling tool: {tool_call['name']} with args: {tool_call['args']}")
                
                # Track execution history for orchestrator workflows
                state["execution_history"].append({
                    "timestamp": datetime.now().isoformat(),
                    "tool": tool_call['name'],
                    "args": tool_call['args'],
                    "workflow_id": state.get("active_workflow_id")
                })
        
        return {"messages": [resp]}

    def should_continue(state: DataLoaderState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(DataLoaderState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    # Configure with higher recursion limit for complex workflows
    config = {"recursion_limit": 50}
    
    return graph.compile(), config


def run_cli():
    agent, config = build_data_loader_agent()
    state: DataLoaderState = {
        "messages": [],
        "workflow_context": {},
        "data_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    print("🔄 Data Loader Agent (Ollama). Type 'exit' to quit.")
    print("Commands: 'list', 'combine [subnet_ids]', 'create [dataset_name]', or ask naturally\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        
        # Enhanced error handling with retry logic for orchestrator compatibility
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
                state = agent.invoke(state, config)
                
                if state.get("messages"):
                    ai_response = state['messages'][-1].content
                    print(f"Assistant: {ai_response}\n")
                    
                    # Enhanced logging with workflow context
                    tool_calls = []
                    if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                        tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
                    
                    log_agent_interaction(user, ai_response, tool_calls)
                    
                    # Update workflow context if active workflow
                    if state.get("active_workflow_id"):
                        from datetime import datetime
                        state["workflow_context"]["last_interaction"] = {
                            "user_input": user,
                            "ai_response": ai_response,
                            "timestamp": datetime.now().isoformat(),
                            "tool_calls": tool_calls
                        }
                break  # Success, exit retry loop
                
            except Exception as e:
                retry_count += 1
                if data_loader_logger:
                    data_loader_logger.error(f"Data Loader Agent error (attempt {retry_count}/{max_retries}): {str(e)}")
                
                if retry_count >= max_retries:
                    print(f"❌ Data Loader Agent encountered an error after {max_retries} attempts: {str(e)}")
                    print("Please try rephrasing your request or check the logs for details.\n")
                    break
                else:
                    print(f"⚠️ Retrying request (attempt {retry_count + 1}/{max_retries})...")
                    import time
                    time.sleep(1)  # Brief delay before retry


if __name__ == "__main__":
    run_cli()
