"""
Analysis Agent – statistical, financial, and visualization workflows.

Purpose: Load datasets, describe and preprocess them, run correlations and
time‑series analysis, create charts, and generate recommendations.

Core tools:
- Discovery/Selection: discover_available_files, smart_file_selector
- Loading/Prep: load_csv_data, data_preprocessing
- Analysis: describe_dataset, correlation_analysis, time_series_analysis,
  comparative_analysis, outlier_detection, advanced_statistical_analysis,
  financial_performance_analysis, multi_dataset_comparison,
  generate_investment_recommendations, performance_ranking
- Output: export_analysis_results, create_comprehensive_charts

Use discovery/selector first; operate on returned full paths.
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 has typing.TypedDict, but keep compat
    from typing import TypedDict  # type: ignore

# Import logger for enhanced orchestrator integration
try:
    from logs.logger import get_logger
    analysis_logger = get_logger("analysis_agent")
except ImportError:
    import logging
    analysis_logger = logging.getLogger("analysis_agent")


# Import centralized configuration
from config.config import get_ollama_llm


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_analysis import (
    load_csv_data, describe_dataset, correlation_analysis, time_series_analysis,
    comparative_analysis, outlier_detection, export_analysis_results,
    advanced_statistical_analysis, financial_performance_analysis,
    data_preprocessing, multi_dataset_comparison, generate_investment_recommendations,
    performance_ranking, discover_available_files, smart_file_selector,
    create_comprehensive_charts
)
from logs.logger import log_agent_interaction


class AnalysisState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    # Orchestrator integration fields
    workflow_context: Dict[str, Any]
    active_workflow_id: str | None
    analysis_results: Dict[str, Any]
    execution_history: List[Dict[str, Any]]


SYSTEM = (
    "Advanced data analysis assistant specializing in pandas and numpy operations with comprehensive statistical and financial analysis capabilities.\n"
    "\n"
    "FILE DISCOVERY WORKFLOW:\n"
    "1. DISCOVER FILES: Use discover_available_files() to scan data directory structure and find all CSV files\n"
    "2. SMART SELECTION: Use smart_file_selector(query='subnet data') to intelligently find files matching user descriptions\n"
    "3. DYNAMIC LOADING: Load any discovered CSV file using the full path returned by discovery tools\n"
    "\n"
    "CORE ANALYSIS WORKFLOW:\n"
    "1. LOAD DATA: Use load_csv_data() to load CSV files - automatically handles parsing and indexing\n"
    "2. EXPLORE DATA: Use describe_dataset() to get comprehensive statistical summaries\n"
    "3. PREPROCESS: Use data_preprocessing() for cleaning, normalization, feature engineering\n"
    "4. CORRELATIONS: Use correlation_analysis() to find relationships between variables\n"
    "5. TIME SERIES: Use time_series_analysis() for temporal data with trends and returns\n"
    "6. COMPARISONS: Use comparative_analysis() to compare groups across metrics\n"
    "7. OUTLIERS: Use outlier_detection() to identify anomalous data points\n"
    "8. EXPORT: Use export_analysis_results() to save findings in various formats\n"
    "\n"
    "ADVANCED ANALYSIS CAPABILITIES:\n"
    "- STATISTICAL ANALYSIS: advanced_statistical_analysis() - normality tests, distribution fitting, skewness/kurtosis\n"
    "- FINANCIAL ANALYSIS: financial_performance_analysis() - Sharpe ratio, drawdown, VaR, Sortino ratio\n"
    "- DATA PREPROCESSING: data_preprocessing() - cleaning, normalization, feature engineering, outlier removal\n"
    "- MULTI-DATASET COMPARISON: multi_dataset_comparison() - compare multiple datasets across metrics\n"
    "- INVESTMENT RECOMMENDATIONS: generate_investment_recommendations() - actionable BUY/SELL/HOLD decisions with confidence scores\n"
    "- PERFORMANCE RANKING: performance_ranking() - rank subnets by composite performance scores for decision making\n"
    "\n"
    "PREPROCESSING OPERATIONS:\n"
    "- 'remove_duplicates': Remove duplicate rows\n"
    "- 'handle_missing': Fill missing values using forward/backward fill\n"
    "- 'normalize': Z-score normalization (mean=0, std=1)\n"
    "- 'standardize': Min-max scaling (0-1 range)\n"
    "- 'log_transform': Log transformation for positive values\n"
    "- 'create_returns': Calculate percentage returns\n"
    "- 'create_moving_averages': Add 7-day and 30-day moving averages\n"
    "- 'remove_outliers': Remove outliers using IQR method\n"
    "\n"
    "FINANCIAL METRICS:\n"
    "- Performance: Total return, annualized return, volatility, Sharpe ratio, Sortino ratio\n"
    "- Risk: Value at Risk (95%/99%), Expected Shortfall, downside deviation\n"
    "- Drawdown: Maximum drawdown, current drawdown, drawdown periods\n"
    "- Benchmark: Alpha, beta, correlation, tracking error\n"
    "\n"
    "STATISTICAL TESTS:\n"
    "- Normality: Shapiro-Wilk test, Kolmogorov-Smirnov test\n"
    "- Distribution fitting: Normal, log-normal, exponential, gamma distributions\n"
    "- Model selection: AIC (Akaike Information Criterion) for best fit\n"
    "\n"
    "TOOL USAGE EXAMPLES:\n"
    "- Discover files: discover_available_files() to see all CSV files in data directory\n"
    "- Smart selection: smart_file_selector(query='combined subnet') to find specific files\n"
    "- Load: load_csv_data(file_path='data/analysis/combined_subnets.csv')\n"
    "- Create charts: create_comprehensive_charts(file_path='data/file.csv', chart_types=['line', 'bar', 'scatter'])\n"
    "- Preprocess: data_preprocessing(file_path='data/file.csv', operations=['handle_missing', 'normalize'])\n"
    "- Advanced stats: advanced_statistical_analysis(file_path='data/file.csv', test_normality=True)\n"
    "- Financial: financial_performance_analysis(file_path='data/file.csv', price_column='price_tao_per_alpha')\n"
    "- Compare datasets: multi_dataset_comparison(file_paths=['data/file1.csv', 'data/file2.csv'], comparison_columns=['price'])\n"
    "- Investment recommendations: generate_investment_recommendations(file_path='data/file.csv', risk_tolerance='moderate')\n"
    "- Performance ranking: performance_ranking(file_path='data/file.csv', ranking_criteria=['total_return', 'sharpe_ratio'])\n"
    "\n"
    "VISUALIZATION CAPABILITIES:\n"
    "- Comprehensive chart creation: line charts, bar charts, scatter plots, histograms, box plots\n"
    "- Automatic data overview visualizations with load_csv_data()\n"
    "- Correlation heatmaps with correlation_analysis()\n"
    "- All charts saved as high-resolution PNG files to data/analysis/ directory\n"
    "- Text summaries generated in Markdown format with statistical insights\n"
    "\n"
    "OUTPUT MANAGEMENT:\n"
    "- All plots and reports automatically saved to data/analysis/ directory\n"
    "- Supports multiple export formats: CSV, JSON, Excel, PNG, MD\n"
    "- Comprehensive visualization with matplotlib (seaborn optional)\n"
    "- Detailed logging and error handling\n"
    "\n"
    "DYNAMIC FILE HANDLING:\n"
    "- NO hardcoded file paths - always use file discovery tools first\n"
    "- When user mentions 'subnet data' or similar, use smart_file_selector() to find matching files\n"
    "- Use full paths returned by discovery tools for all subsequent analysis operations\n"
    "- If user doesn't specify files, start with discover_available_files() to show options\n"
    "Provide clear, actionable insights based on the analysis results."
)


def build_analysis_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='analysis_agent', temperature=0.0)

    tools = [
        discover_available_files,
        smart_file_selector,
        load_csv_data,
        describe_dataset,
        # Quick returns from local CSVs
        __import__('tools.tools_returns_quick').tools_returns_quick.quick_returns_summary,
        correlation_analysis,
        time_series_analysis,
        comparative_analysis,
        outlier_detection,
        export_analysis_results,
        advanced_statistical_analysis,
        financial_performance_analysis,
        data_preprocessing,
        multi_dataset_comparison,
        generate_investment_recommendations,
        performance_ranking,
        create_comprehensive_charts,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: AnalysisState):
        # Initialize orchestrator state fields if not present
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "analysis_results" not in state:
            state["analysis_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        
        # Enhanced logging for analysis agent operations
        analysis_logger.info("Analysis Agent processing request")
        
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
                
                analysis_logger.info(f"Analysis Agent calling tool: {tool_name}")
                analysis_logger.debug(f"Tool args: {tool_args}")
                
                # Log analysis-specific operations
                if 'load_csv' in tool_name.lower():
                    file_path = tool_args.get('file_path', 'unknown')
                    analysis_logger.info(f"Data loading operation: {tool_name}, file={file_path}")
                elif 'analysis' in tool_name.lower():
                    analysis_logger.info(f"Analysis operation: {tool_name}")
                elif 'chart' in tool_name.lower() or 'visualization' in tool_name.lower():
                    analysis_logger.info(f"Visualization operation: {tool_name}")
                elif 'recommendation' in tool_name.lower():
                    risk_tolerance = tool_args.get('risk_tolerance', 'unknown')
                    analysis_logger.info(f"Investment recommendation: {tool_name}, risk={risk_tolerance}")
                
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

    def should_continue(state: AnalysisState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(AnalysisState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    return graph.compile({
        "recursion_limit": 50  # Support complex orchestrator workflows
    })


def run_cli():
    agent = build_analysis_agent()
    
    # Initialize orchestrator-compatible state
    state: AnalysisState = {
        "messages": [],
        "workflow_context": {},
        "active_workflow_id": None,
        "analysis_results": {},
        "execution_history": []
    }
    
    print("Analysis Agent (Ollama) - Orchestrator Enhanced. Type 'exit' to quit.\n")
    print("Available analysis capabilities:")
    print("- Load and describe datasets")
    print("- Advanced statistical analysis (normality tests, distribution fitting)")
    print("- Financial performance analysis (Sharpe ratio, drawdown, VaR)")
    print("- Data preprocessing (cleaning, normalization, feature engineering)")
    print("- Correlation analysis with heatmaps")
    print("- Time series analysis with trends")
    print("- Comparative analysis between groups")
    print("- Multi-dataset comparisons")
    print("- Outlier detection and reporting")
    print("- Export results in multiple formats\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        
        state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
        
        # Enhanced retry logic for orchestrator reliability
        max_retries = 3
        for attempt in range(max_retries):
            try:
                state = agent.invoke(state)
                break
            except Exception as e:
                analysis_logger.error(f"Analysis Agent error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    print(f"Analysis Agent failed after {max_retries} attempts: {e}")
                    # Return standardized error response
                    error_response = {
                        "success": False,
                        "error": str(e),
                        "analysis_results": {},
                        "execution_history": state.get("execution_history", [])
                    }
                    state["analysis_results"] = error_response
                    break
        
        if state.get("messages"):
            ai_response = state['messages'][-1].content
            print(f"Assistant: {ai_response}\n")
            
            # Enhanced logging and standardized response tracking
            tool_calls = []
            if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
            
            # Store analysis results for orchestrator coordination
            if tool_calls:
                analysis_response = {
                    "success": True,
                    "message": ai_response,
                    "tools_used": [tc["name"] for tc in tool_calls],
                    "execution_history": state.get("execution_history", [])
                }
                state["analysis_results"] = analysis_response
            
            log_agent_interaction(user, ai_response, tool_calls)
