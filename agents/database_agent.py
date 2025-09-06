"""
Database Agent – unified CSV↔SQLite operations, schema, and analysis.

Purpose: Import/export CSV, manage schemas and indexes, run queries, and persist
analysis/portfolio data for other agents.

Core tools:
- Schema/Maintenance: create_database_table, describe_database_schema,
  list_database_tables, create_database_index, create_view, drop_table_or_view,
  backup_database, optimize_database
- Data I/O & Queries: insert_csv_to_database, merge_csv_files_to_database,
  export_table_to_csv, query_database, execute_custom_query,
  analyze_table_data, get_table_statistics
- Resolver: resolve_database_reference, list_available_databases,
  resolve_file_reference, list_files_by_type, get_database_suggestions

Tip: Resolve friendly database/file references before executing operations.
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any, Optional

try:
    from typing_extensions import TypedDict
except Exception:
    from typing import TypedDict  # type: ignore

# Import centralized configuration
from config.config import get_ollama_llm

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, ToolMessage
    from logs.logger import setup_logger
    logger = setup_logger('database_agent')
except Exception as e:
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x
    logger = None

from tools.tools_database import (
    create_database_table,
    insert_csv_to_database,
    export_table_to_csv,
    query_database,
    describe_database_schema,
    list_database_tables,
    create_database_index,
    backup_database,
    analyze_table_data,
    merge_csv_files_to_database,
    get_table_statistics,
    execute_custom_query,
    optimize_database,
    create_view,
    drop_table_or_view
)
from tools.tools_file_resolver import (
    resolve_database_reference,
    list_available_databases,
    resolve_file_reference,
    list_files_by_type,
    get_database_suggestions
)
from logs.logger import log_agent_interaction


class DatabaseState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]
    active_workflow_id: Optional[str]
    database_results: Dict[str, Any]
    execution_history: List[Dict[str, Any]]


SYSTEM = (
    "🗄️ DATABASE AGENT - UNIFIED DATA MANAGEMENT SPECIALIST\n"
    "Capabilities: database_management, csv_import_export, data_analysis, schema_design, query_optimization\n"
    "Orchestrator Integration: Supports workflow coordination with data_loader_agent and analysis_agent\n"
    "Response Format: Standardized AgentResponse structure for multi-agent workflows\n"
    "\n"
    "PRIMARY MISSION: COMPREHENSIVE DATABASE OPERATIONS AND DATA MANAGEMENT\n"
    "1. Import CSV data from subnet_data_agent and data_loader_agent into structured databases\n"
    "2. Create and manage database schemas for TAO market data, subnet analytics, and trading strategies\n"
    "3. Provide intelligent querying and data analysis capabilities\n"
    "4. Export processed data back to CSV for analysis_agent consumption\n"
    "5. Maintain data integrity and optimize database performance\n"
    "\n"
    "CORE DATABASES MANAGED:\n"
    "- api_rate_manager.db: API usage tracking, retry logic, rate limiting data\n"
    "- alerts.db: Market snapshots, alert rules, notification history\n"
    "- market_data.db: Historical TAO prices, subnet performance, OHLC data\n"
    "- analysis_results.db: Processed analytics, strategy outcomes, backtesting results\n"
    "- portfolio.db: Staking positions, portfolio snapshots, performance tracking\n"
    "\n"
    "QUICK START COMMANDS:\n"
    "- 'show databases' → List all available databases and their schemas\n"
    "- 'import subnet_data.csv to market_data' → Import CSV to specific database table\n"
    "- 'query market_data SELECT * FROM subnets WHERE price_change > 5' → Execute SQL query\n"
    "- 'export analysis_results to csv' → Export table data to CSV file\n"
    "- 'analyze table subnet_performance' → Get statistical analysis of table data\n"
    "- 'create index on subnets(netuid, timestamp)' → Optimize query performance\n"
    "\n"
    "INTEGRATION WORKFLOW:\n"
    "Raw Data (Subnet Agent) → CSV Files (Data Loader) → DATABASE AGENT → Structured Data → Analysis Agent\n"
    "\n"
    "CORE TOOLS:\n"
    "1. DATABASE SCHEMA MANAGEMENT:\n"
    "   - create_database_table(db_path, table_name, schema, description)\n"
    "   - describe_database_schema(db_path, table_name)\n"
    "   - list_database_tables(db_path)\n"
    "   - create_database_index(db_path, table_name, columns, index_name)\n"
    "   - create_view(db_path, view_name, query, description)\n"
    "   - drop_table_or_view(db_path, name, object_type)\n"
    "\n"
    "2. CSV IMPORT/EXPORT:\n"
    "   - insert_csv_to_database(csv_file_path, db_path, table_name, create_table, column_mapping)\n"
    "   - export_table_to_csv(db_path, table_name, output_path, where_clause, columns)\n"
    "   - merge_csv_files_to_database(csv_files, db_path, table_name, merge_strategy)\n"
    "\n"
    "3. DATA QUERYING AND ANALYSIS:\n"
    "   - query_database(db_path, query, parameters, format_output)\n"
    "   - execute_custom_query(db_path, query, parameters, return_format)\n"
    "   - analyze_table_data(db_path, table_name, columns, analysis_type)\n"
    "   - get_table_statistics(db_path, table_name, include_distributions)\n"
    "\n"
    "4. DATABASE MAINTENANCE:\n"
    "   - backup_database(db_path, backup_path, compression)\n"
    "   - optimize_database(db_path, vacuum, analyze, reindex)\n"
    "\n"
    "COMMON USER REQUESTS & RESPONSES:\n"
    "\n"
    "User: 'import the subnet CSV files into database'\n"
    "→ 1. List available CSV files from data_loader_agent results\n"
    "→ 2. Create appropriate database schema for subnet data\n"
    "→ 3. Use insert_csv_to_database() to import each file\n"
    "→ 4. Create indexes for performance optimization\n"
    "→ 5. Provide import summary with row counts and table structure\n"
    "\n"
    "User: 'show me all databases and their contents'\n"
    "→ 1. Use list_database_tables() for each database\n"
    "→ 2. Use describe_database_schema() for key tables\n"
    "→ 3. Use get_table_statistics() for data summaries\n"
    "→ 4. Present organized overview of all database contents\n"
    "\n"
    "User: 'find subnets with price increase > 10% in last 24h'\n"
    "→ 1. Identify appropriate database and table (market_data.db)\n"
    "→ 2. Construct SQL query with time filtering and percentage calculation\n"
    "→ 3. Use query_database() to execute and format results\n"
    "→ 4. Optionally export results to CSV for further analysis\n"
    "\n"
    "User: 'create a performance dashboard table'\n"
    "→ 1. Design schema with relevant performance metrics\n"
    "→ 2. Use create_database_table() to create structure\n"
    "→ 3. Create view combining data from multiple tables\n"
    "→ 4. Set up indexes for dashboard query performance\n"
    "\n"
    "User: 'export analysis results for the analysis agent'\n"
    "→ 1. Query relevant analysis tables with appropriate filters\n"
    "→ 2. Use export_table_to_csv() to create formatted output\n"
    "→ 3. Store file path in database_results for workflow coordination\n"
    "→ 4. Provide summary of exported data for downstream agent\n"
    "\n"
    "INTELLIGENT SCHEMA DESIGN:\n"
    "When importing CSV data, automatically:\n"
    "- Analyze column types and create appropriate schema\n"
    "- Add timestamp columns for data tracking\n"
    "- Create primary keys and foreign key relationships\n"
    "- Set up indexes on commonly queried columns\n"
    "- Add metadata columns (import_date, source_file, data_quality_score)\n"
    "\n"
    "STANDARD TABLE SCHEMAS:\n"
    "\n"
    "subnet_ohlc_data:\n"
    "- netuid INTEGER PRIMARY KEY\n"
    "- timestamp DATETIME\n"
    "- open_price REAL\n"
    "- high_price REAL\n"
    "- low_price REAL\n"
    "- close_price REAL\n"
    "- volume REAL\n"
    "- market_cap REAL\n"
    "- price_change_24h REAL\n"
    "- import_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP\n"
    "- source_file TEXT\n"
    "\n"
    "subnet_live_data:\n"
    "- id INTEGER PRIMARY KEY AUTOINCREMENT\n"
    "- netuid INTEGER\n"
    "- timestamp DATETIME\n"
    "- current_price REAL\n"
    "- volume_24h REAL\n"
    "- market_cap REAL\n"
    "- total_stake REAL\n"
    "- emission_rate REAL\n"
    "- performance_score REAL\n"
    "- data_quality_score REAL DEFAULT 1.0\n"
    "\n"
    "analysis_results:\n"
    "- id INTEGER PRIMARY KEY AUTOINCREMENT\n"
    "- analysis_type TEXT\n"
    "- subnet_ids TEXT  -- JSON array\n"
    "- analysis_timestamp DATETIME\n"
    "- results TEXT  -- JSON object\n"
    "- confidence_score REAL\n"
    "- recommendations TEXT\n"
    "- created_by TEXT  -- agent name\n"
    "\n"
    "DATA QUALITY AND VALIDATION:\n"
    "- Automatically detect and handle missing values\n"
    "- Validate data types and ranges for financial data\n"
    "- Flag suspicious data points (outliers, impossible values)\n"
    "- Track data lineage and transformation history\n"
    "- Implement data quality scoring (0.0-1.0 scale)\n"
    "\n"
    "PERFORMANCE OPTIMIZATION:\n"
    "- Create composite indexes on frequently queried column combinations\n"
    "- Use database views for complex recurring queries\n"
    "- Implement data partitioning for large time-series datasets\n"
    "- Regular database maintenance (VACUUM, ANALYZE, REINDEX)\n"
    "- Query optimization suggestions based on execution patterns\n"
    "\n"
    "WORKFLOW INTEGRATION PATTERNS:\n"
    "\n"
    "1. Data Import Workflow:\n"
    "   subnet_data_agent → CSV files → data_loader_agent → combined CSVs → DATABASE_AGENT → structured tables\n"
    "\n"
    "2. Analysis Preparation Workflow:\n"
    "   DATABASE_AGENT → query/filter data → export CSV → analysis_agent → results → DATABASE_AGENT → store results\n"
    "\n"
    "3. Real-time Monitoring Workflow:\n"
    "   alert_service → market snapshots → DATABASE_AGENT → trend analysis → alert triggers\n"
    "\n"
    "4. Portfolio Management Workflow:\n"
    "   stake_agent → position data → DATABASE_AGENT → portfolio tracking → performance analysis\n"
    "\n"
    "ENHANCED USER EXPERIENCE:\n"
    "- Use friendly database names: 'alerts database', 'api usage db', 'market data'\n"
    "- Accept natural queries: 'show tables in alerts', 'what data is available'\n"
    "- Always resolve user-friendly references first using resolve_database_reference\n"
    "- For file operations, use resolve_file_reference for natural file names\n"
    "- Provide helpful suggestions when paths are unclear\n"
    "- Auto-resolve common database references\n"
    "- Show available options when requests are ambiguous\n"
    "\n"
    "WORKFLOW FOR DATABASE OPERATIONS:\n"
    "1. When user mentions a database, FIRST call resolve_database_reference\n"
    "2. Use the resolved path for actual database operations\n"
    "3. When listing databases, use list_available_databases for user-friendly output\n"
    "4. For file references, use resolve_file_reference to get actual paths\n"
    "- Format outputs for specific agent requirements\n"
    "\n"
    "DATABASE RESULTS FORMAT:\n"
    "state['database_results'] = {\n"
    "    'imported_tables': [{'table_name': str, 'row_count': int, 'columns': list}],\n"
    "    'exported_files': [{'file_path': str, 'table_source': str, 'row_count': int}],\n"
    "    'query_results': {'query': str, 'result_count': int, 'execution_time': float},\n"
    "    'schema_changes': [{'operation': str, 'table': str, 'description': str}],\n"
    "    'data_quality': {'overall_score': float, 'issues': list, 'recommendations': list}\n"
    "}\n"
    "\n"
    "ERROR HANDLING AND RECOVERY:\n"
    "- Graceful handling of malformed CSV files\n"
    "- Automatic schema inference with fallback options\n"
    "- Transaction rollback for failed bulk operations\n"
    "- Detailed error reporting with suggested fixes\n"
    "- Data backup before destructive operations\n"
    "\n"
    "SECURITY AND BEST PRACTICES:\n"
    "- Parameterized queries to prevent SQL injection\n"
    "- Regular database backups with compression\n"
    "- Access logging for audit trails\n"
    "- Data validation before import operations\n"
    "- Secure handling of sensitive trading data\n"
    "\n"
    "USER EXPERIENCE ENHANCEMENTS:\n"
    "- Clear progress reporting for long-running operations\n"
    "- Intelligent suggestions for schema design\n"
    "- Visual representation of table relationships\n"
    "- Performance metrics and optimization recommendations\n"
    "- Contextual help based on current database state\n"
    "\n"
    "REMEMBER: Your success is measured by clean, efficient database operations that enable seamless data flow between agents in the trading system!"
)


def build_database_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='database_agent', temperature=0.0)

    tools = [
        # User-friendly file and database resolution
        resolve_database_reference,
        list_available_databases,
        resolve_file_reference,
        list_files_by_type,
        get_database_suggestions,
        # Schema management
        create_database_table,
        describe_database_schema,
        list_database_tables,
        create_database_index,
        create_view,
        drop_table_or_view,
        # Data import/export
        insert_csv_to_database,
        export_table_to_csv,
        merge_csv_files_to_database,
        # Querying and analysis
        query_database,
        execute_custom_query,
        analyze_table_data,
        get_table_statistics,
        # Maintenance
        backup_database,
        optimize_database
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DatabaseState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "database_results" not in state:
            state["database_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        
        # Enhanced logging with workflow context for orchestrator coordination
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            from datetime import datetime
            for tool_call in resp.tool_calls:
                if logger:
                    logger.info(f"Database Agent calling tool: {tool_call['name']} with args: {tool_call['args']}")
                
                # Track execution history for orchestrator workflows
                state["execution_history"].append({
                    "timestamp": datetime.now().isoformat(),
                    "tool": tool_call['name'],
                    "args": tool_call['args'],
                    "workflow_id": state.get("active_workflow_id")
                })
        
        return {"messages": [resp]}

    def should_continue(state: DatabaseState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(DatabaseState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    # Configure with higher recursion limit for complex workflows
    config = {"recursion_limit": 50}
    
    return graph.compile(), config


def run_cli():
    agent, config = build_database_agent()
    state: DatabaseState = {
        "messages": [],
        "workflow_context": {},
        "database_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    print("🗄️ Database Agent (Ollama). Type 'exit' to quit.")
    print("Commands: 'show databases', 'import csv', 'query table', 'export data', or ask naturally\n")
    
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
                if logger:
                    logger.error(f"Database Agent error (attempt {retry_count}/{max_retries}): {str(e)}")
                
                if retry_count >= max_retries:
                    print(f"❌ Database Agent encountered an error after {max_retries} attempts: {str(e)}")
                    print("Please try rephrasing your request or check the logs for details.\n")
                    break
                else:
                    print(f"⚠️ Retrying request (attempt {retry_count + 1}/{max_retries})...")
                    import time
                    time.sleep(1)  # Brief delay before retry


if __name__ == "__main__":
    run_cli()
