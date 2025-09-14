"""
Data Agent – Consolidated TAO/Subnet data collection, OHLC file management, and OHLC DB operations.

Purpose: Provide a single simple-model-friendly agent that can export CSVs, manage OHLC files, and interact with the OHLC DB using robust tool bindings and strict rules.

Documentation: agents/agents_instructions./data_agent.md
"""
from __future__ import annotations

from typing import Annotated, List, Dict, Any

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 fallback
    from typing import TypedDict  # type: ignore

from config.config import get_ollama_llm
from config.loader import load_config
from tools.agent_template_loader import get_system_template
import sqlite3

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    from config.logging_config import get_logger
    data_logger = get_logger("data_agent", extra={"agent":"data"})
except Exception as e:  # pragma: no cover
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

# TAO & Subnet tools
from tools.tools_tao import (
    fetch_tao_live,
    fetch_tao_history,
    fetch_tao_ohlc,
    fetch_tao_ohlc_last_hours,
    save_tao_history_csv,
    save_tao_ohlc_csv,
)
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnet_pool_history,
    fetch_subnet_ohlc,
    fetch_subnet_ohlc_last_hours,
    save_subnet_pool_history_csv,
    save_subnet_ohlc_csv,
    save_subnet_ohlc_last_hours_csv,
    save_multi_subnet_pool_history_csv,
    save_multi_subnet_ohlc_last_hours_csv,
    save_subnets_live_snapshot,
    upsert_subnet_ohlc_last_hours_to_db,
    upsert_multi_subnet_ohlc_last_hours_to_db,
    upsert_subnet_ohlc_window_to_db,
    upsert_subnet_ohlc_window_to_db_async,
    upsert_multi_subnet_ohlc_window_to_db_async,
    upsert_subnet_ohlc_natural_time_to_db,
    upsert_multi_subnet_ohlc_natural_time_to_db_async,
    handle_ohlc_request,
)
from tools.tools_timeparse import parse_time_window
# OHLC DB
from tools.tools_ohlc_db import (
    ohlc_create_schema,
    ohlc_upsert_rows,
    ohlc_import_csvs,
    ohlc_query,
)
# OHLC file mgmt
from tools.tools_ohlc_manager import (
    analyze_ohlc_folder_status,
    cleanup_empty_ohlc_files,
    cleanup_old_ohlc_files,
    find_ohlc_files_by_criteria,
    combine_ohlc_files,
    get_ohlc_dataframe_in_memory,
    smart_ohlc_cleanup_suggestions,
)
# Helpers
from tools.tools_subnet import (
    get_api_rate_metrics,
    configure_api_rate_limits,
    probe_api_limits,
)
from tools.tools_btcli import btcli_subnet_list, btcli_stake_list, btcli_wallet_balance
from logs.logger import log_agent_interaction
from datetime import datetime
import re


class DataState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    runtime_config: Dict[str, Any]


SYSTEM = get_system_template('data_agent')


def build_data_agent():
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='data_agent', temperature=0.0)

    tools = [
        # CSV exports
        save_tao_history_csv,
        save_tao_ohlc_csv,
        save_subnets_live_snapshot,
        save_subnet_pool_history_csv,
        save_subnet_ohlc_csv,
        save_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        save_multi_subnet_ohlc_last_hours_csv,
        upsert_subnet_ohlc_last_hours_to_db,
        upsert_multi_subnet_ohlc_last_hours_to_db,
        upsert_subnet_ohlc_window_to_db,
        upsert_subnet_ohlc_window_to_db_async,
        upsert_multi_subnet_ohlc_window_to_db_async,
        upsert_subnet_ohlc_natural_time_to_db,
        upsert_multi_subnet_ohlc_natural_time_to_db_async,
        handle_ohlc_request,
        parse_time_window,
        # Previews
        fetch_tao_live,
        fetch_tao_ohlc_last_hours,
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_subnet_ohlc,
        fetch_subnet_ohlc_last_hours,
        # OHLC file management
        analyze_ohlc_folder_status,
        cleanup_empty_ohlc_files,
        cleanup_old_ohlc_files,
        find_ohlc_files_by_criteria,
        combine_ohlc_files,
        get_ohlc_dataframe_in_memory,
        smart_ohlc_cleanup_suggestions,
        # OHLC DB
        ohlc_create_schema,
        ohlc_upsert_rows,
        ohlc_import_csvs,
        ohlc_query,
        # Rate/metrics
        get_api_rate_metrics,
        configure_api_rate_limits,
        probe_api_limits,
        # Optional btcli helpers
        btcli_subnet_list,
        btcli_wallet_balance,
        btcli_stake_list,
    ]

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DataState):
        # Keep the agent thin: provide the system prompt and delegate to tools
        messages: List[Dict[str, Any]] = (
            [{"role": "system", "content": SYSTEM}] + state["messages"]
        )
        data_logger.info("Data Agent processing request")
        resp = model_with_tools.invoke(messages)
        # Tool call logging
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            for tool_call in resp.tool_calls:
                tname = tool_call['name']
                targs = tool_call['args']
                data_logger.info(f"Data Agent tool: {tname}")
                data_logger.debug(f"Args: {targs}")
        return {"messages": [resp]}

    def should_continue(state: DataState):
        last = state["messages"][ -1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(DataState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile()


def _print_help_menu():
    print("Assistant: Here are some things I can do.\n")
    print("Tools and Commands:")
    print("- db schema init  → Create/upgrade OHLC tables, indexes, triggers, and views")
    print("- fetch ohlc last <N> minutes for subnet <ID>  → Quick preview (no DB import)")
    print("- fetch tao ohlc last <H>h <period>  → Preview TAO OHLC (1m/1h/1d)")
    print("- save tao ohlc last <H>h <period> to db  → Export TAO CSV then import into DB")
    print("- backfill import all subnets last <H> hours <res>  → Background backfill+import")
    print("- live snapshot all subnets  → Save live comprehensive market snapshot")
    print("- query <interval> <netuids...> limit <N>  → Query DB (intervals: 1m,5m,15m,1h,1d)")
    print("- top <N> rows from <table>  → Quick DB table preview")
    print("- exit  → Quit\n")
    print("Examples:")
    print("- backfill import all subnets last 168 hours 1h")
    print("- save tao ohlc last 24h 1m to db")
    print("- fetch ohlc last 15 minutes for subnet 52")
    print("- query 1h 62 limit 10000\n")
    print("Tip: Use /api/data/tasks/status?task_id=... to check background jobs.")


def _print_tools_list():
    print("Assistant: Tool capabilities:\n")
    print("- Subnet Data Tools: live snapshot, OHLC fetch, backfill+import")
    print("- TAO Tools: history export, OHLC export, preview last-hours")
    print("- OHLC DB Tools: schema init, CSV import, query, latest views")
    print("- Background Tasks: start, status, active, recent, cancel (via API)")
    print("- Orchestrator Integration: multi-agent workflows (via orchestrator)")
    print("\nType 'help' for exact command syntax and examples.")


def run_cli(show_help_on_start: bool = False, conversational_only: bool = True):
    agent = build_data_agent()
    state: DataState = {"messages": [], "runtime_config": {}}
    print("Data Agent (Ollama). Type 'exit' to quit.\n")
    # Resolve default DB path from config
    try:
        cfg = load_config()
        DEFAULT_DB_PATH = (cfg.get('database') or {}).get('ohlc_db_path') or 'data/market_data.db'
    except Exception:
        DEFAULT_DB_PATH = 'data/market_data.db'
    # Show runtime configuration for visibility
    print("DEBUG: Using OHLC DB path:", DEFAULT_DB_PATH)
    # Store runtime config for LLM tool guidance
    try:
        state["runtime_config"]["ohlc_db_path"] = DEFAULT_DB_PATH
    except Exception:
        pass
    # Track runtime mode (can be switched interactively)
    conversational_mode = bool(conversational_only)
    print(f"DEBUG: Mode = {'conversational' if conversational_mode else 'command'}")
    if show_help_on_start:
        _print_help_menu()

    # Main REPL
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break

        # Always delegate to model + tools (disable deterministic intercepts)
        try:
            state["messages"].append({"role": "user", "content": user})
            result = agent.invoke(state)
            state = {**state, **result}
            last_msg = state["messages"][-1]
            content = getattr(last_msg, "content", None) if not isinstance(last_msg, dict) else last_msg.get("content")
            print(f"Assistant: {content if content else '(no content response)'}")
            continue
        except Exception as e:
            print(f"Assistant: ❌ Error processing your request via agent graph: {e}")
            continue


def run_cli_pure(show_help_on_start: bool = False) -> None:
    agent = build_data_agent()
    state: DataState = {"messages": [], "runtime_config": {}}
    print("Data Agent (Ollama). Type 'exit' to quit.\n")
    try:
        cfg = load_config()
        DEFAULT_DB_PATH = (cfg.get('database') or {}).get('ohlc_db_path') or 'data/system.db'
    except Exception:
        DEFAULT_DB_PATH = 'data/system.db'
    print("DEBUG: Using OHLC DB path:", DEFAULT_DB_PATH)
    try:
        state["runtime_config"]["ohlc_db_path"] = DEFAULT_DB_PATH
    except Exception:
        pass
    if show_help_on_start:
        _print_tools_list()
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        try:
            state["messages"].append({"role": "user", "content": user})
            result = agent.invoke(state)
            state = {**state, **result}
            last_msg = state["messages"][-1]
            content = getattr(last_msg, "content", None) if not isinstance(last_msg, dict) else last_msg.get("content")
            print(f"Assistant: {content if content else '(no content response)'}")
        except Exception as e:
            print(f"Assistant: ❌ Error processing your request via agent graph: {e}")
        except Exception:
            pass

        # Tools listing
        try:
            txt = user.strip().lower()
            if txt in {"tools", "list tools", "list capabilities"}:
                _print_tools_list()
                continue
        except Exception:
            pass

        # Intercept: direct SQL execution (e.g., "sql: SELECT * FROM ohlc_1m LIMIT 5")
        try:
            txt = user.strip()
            # Detect explicit prefix or inputs starting with common SQL keywords
            m_sql = re.match(r"^\s*(?:sql:|run\s+sql:|execute\s+sql:)\s*(?P<q>.+)$", txt, re.IGNORECASE)
            is_direct_sql = bool(m_sql) or bool(re.match(r"^(select|with|pragma|create|drop|alter|insert|update|delete|vacuum)\b", txt.strip(), re.IGNORECASE))
            if is_direct_sql:
                query = (m_sql.group('q') if m_sql else txt).strip().rstrip(';')
                # Enforce a sensible limit for SELECT without explicit limit
                needs_limit = bool(re.match(r"^select\b", query, re.IGNORECASE)) and not re.search(r"\blimit\s+\d+\b", query, re.IGNORECASE)
                effective_query = f"{query} LIMIT 100" if needs_limit else query
                try:
                    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
                        conn.row_factory = sqlite3.Row
                        cur = conn.cursor()
                        cur.execute(effective_query)
                        if re.match(r"^select|with", query, re.IGNORECASE):
                            rows = cur.fetchall()
                            if rows:
                                headers = rows[0].keys()
                                print("Assistant: SQL result:")
                                print("  Columns:", ", ".join(headers))
                                for i, r in enumerate(rows):
                                    if i >= 100:
                                        print("  ... (truncated at 100 rows)")
                                        break
                                    # Convert sqlite3.Row to dict for readable printing
                                    d = {k: r[k] for k in headers}
                                    print(" ", d)
                                print()
                            else:
                                print("Assistant: SQL result: (no rows)\n")
                        else:
                            affected = cur.rowcount
                            conn.commit()
                            print(f"Assistant: ✅ SQL executed. Affected rows: {affected if affected != -1 else 'n/a'}\n")
                    log_agent_interaction(user, "SQL executed", [("sql", {"db": DEFAULT_DB_PATH, "query": effective_query})])
                    continue
                except Exception as e:
                    print(f"Assistant: ❌ SQL error: {e}\n")
                    log_agent_interaction(user, f"SQL error: {e}", [])
                    # fall through to model
        except Exception:
            pass

        # NOTE: Conversational handoff happens at the end of the loop after
        # all deterministic intercepts, so natural language won't bypass them.
        # Intercept: quick DB overview / what is in the database
        try:
            txt_norm = user.strip()
            # More tolerant patterns: 'database', 'databse', 'datbase', 'data base', 'db'
            db_word = r"(?:data\s*base|database|databse|datbase|db)"
            if re.search(
                rf"(" 
                rf"what\s+is\s+in\s+the\s+{db_word}"
                rf"|{db_word}\s+contents"
                rf"|tables\s+in\s+{db_word}"
                rf"|\b(show|list)\b.*\btables\b"
                rf"|^\s*db\s+tables\s*$"
                rf")",
                txt_norm, re.IGNORECASE
            ):
                try:
                    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
                        cur = conn.cursor()
                        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                        tables = [r[0] for r in cur.fetchall()]
                        # Count rows for ohlc_* tables (best-effort, limited)
                        counts = {}
                        for t in tables:
                            if t.startswith('ohlc_'):
                                try:
                                    cur.execute(f"SELECT COUNT(*) FROM {t}")
                                    counts[t] = int(cur.fetchone()[0])
                                except Exception:
                                    counts[t] = None
                    print("Assistant: 📚 Database overview (", DEFAULT_DB_PATH, ")", sep="")
                    print("Tables:")
                    for t in tables:
                        c = counts.get(t)
                        if c is not None:
                            print(f"  - {t}: {c} rows")
                        else:
                            print(f"  - {t}")
                    log_agent_interaction(user, "Listed DB tables and counts", [("sqlite_master", {"database": DEFAULT_DB_PATH})])
                    continue
                except Exception as e:
                    print(f"Assistant: ❌ Failed to open DB at {DEFAULT_DB_PATH}: {e}\n")
                    log_agent_interaction(user, f"DB open error: {e}", [])
                    # fall through to model
        except Exception:
            pass
        # Intercept: DB schema init (e.g., "db schema init", "initialize schema drop")
        try:
            txt = user.strip().lower()
            if re.search(r"\b(db|database)\b.*\b(schema|init|initialize|create)\b", txt):
                drop = bool(re.search(r"\b(drop|reset|recreate)\b", txt))
                from tools.tools_ohlc_db import ohlc_create_schema as _schema
                payload = {"db_path": DEFAULT_DB_PATH, "drop_existing": drop}
                print(f"DEBUG: Calling ohlc_create_schema with: {payload}")
                res = _schema.invoke(payload) if hasattr(_schema, 'invoke') else _schema(**payload)
                ok = bool((res or {}).get('success'))
                msg = "✅ Schema initialized" if ok else f"❌ Schema error: {(res or {}).get('error')}"
                print(f"Assistant: {msg} (db={DEFAULT_DB_PATH}, drop={drop})\n")
                log_agent_interaction(user, msg, [("ohlc_create_schema", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Schema init failed: {e}\n")
            log_agent_interaction(user, f"Schema init error: {e}", [])
        # Intercept: Import CSVs (e.g., "import csv 1m 'file1.csv' 'file2.csv'")
        try:
            m_imp = re.search(r"import\s+csv\s+(?P<iv>1m|5m|15m|1h|1d)\b(?P<rest>.*)$", user.strip(), re.IGNORECASE)
            if m_imp:
                iv = m_imp.group('iv')
                rest = m_imp.group('rest') or ''
                files = re.findall(r"'([^']+)'|\"([^\"]+)\"", rest)
                # files is list of tuples; pick non-empty part
                csv_files = [a or b for (a, b) in files if (a or b)]
                if not csv_files:
                    print("Assistant: ❌ No CSV files provided. Use quotes around file paths.\n")
                    continue
                from tools.tools_ohlc_db import ohlc_import_csvs as _import
                payload = {"db_path": DEFAULT_DB_PATH, "interval": iv, "csv_files": csv_files}
                print(f"DEBUG: Calling ohlc_import_csvs with: {payload}")
                res = _import.invoke(payload) if hasattr(_import, 'invoke') else _import(**payload)
                ok = bool((res or {}).get('success'))
                inserted = (res or {}).get('inserted')
                msg = f"✅ Imported {inserted} rows to {res.get('table')}" if ok else f"❌ Import error: {(res or {}).get('error')}"
                print(f"Assistant: {msg}\n")
                log_agent_interaction(user, msg, [("ohlc_import_csvs", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Import failed: {e}\n")
            log_agent_interaction(user, f"Import error: {e}", [])
        # Intercept: Combine OHLC files (e.g., "combine ohlc 83,62 last 24h", "combine 83 62 past 6 hours")
        try:
            if re.search(r"\bcombine\b", user.strip(), re.IGNORECASE):
                # Extract hours_back from phrases like 'last 24h', 'past 6 hours', 'last hour'
                hours_back = None
                m_hours = re.search(r"(?:last|past)\s*(\d+)\s*(?:h|hours?)\b", user, re.IGNORECASE)
                if m_hours:
                    hours_back = int(m_hours.group(1))
                elif re.search(r"last\s+hour", user, re.IGNORECASE):
                    hours_back = 1
                # Extract potential subnet ids (numbers), then remove the hours number if it was captured
                nums = [int(n) for n in re.findall(r"\b(\d{1,4})\b", user)]
                if hours_back is not None and hours_back in nums:
                    # remove only one instance corresponding to hours mention
                    nums.remove(hours_back)
                netuids = nums
                from tools.tools_ohlc_manager import combine_ohlc_files as _combine
                if not netuids:
                    print("Assistant: ❌ Please specify subnet IDs to combine (e.g., 'combine 83,62 last 24h').\n")
                    continue
                payload = {"subnet_ids": netuids, "hours_back": hours_back}
                print(f"DEBUG: Calling combine_ohlc_files with: {payload}")
                res = _combine.invoke(payload) if hasattr(_combine, 'invoke') else _combine(**payload)
                if (res or {}).get('success'):
                    print(f"Assistant: ✅ Files Combined\nOutput: {res.get('output_file')}\nRows: {res.get('total_rows')} Cols: {res.get('total_columns')}\nSubnets: {res.get('subnet_ids')}\n")
                else:
                    print(f"Assistant: ❌ Combine failed: {(res or {}).get('error','Unknown error')}\n")
                log_agent_interaction(user, "combine_ohlc_files", [("combine_ohlc_files", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Combine failed: {e}\n")
            log_agent_interaction(user, f"Combine error: {e}", [])
        # Intercept: fetch ohlc last N minutes for subnet X (exact window)
        # Examples:
        #   "fetch ohlc last 15 minutes for subnet 52"
        #   "fetch ohlc 91 last 30 min"
        try:
            txt = user.strip().lower()
            if re.search(r"fetch\s+ohlc", txt):
                m_min = re.search(r"last\s*(\d+)\s*(?:min|mins|minute|minutes)\b", txt)
                ids = [int(n) for n in re.findall(r"\b(\d{1,4})\b", txt)]
                if m_min and ids:
                    minutes = int(m_min.group(1))
                    # Remove the minutes token from numeric ids if present
                    if minutes in ids:
                        try:
                            ids.remove(minutes)
                        except ValueError:
                            pass
                    netuid = ids[0] if ids else None
                    if netuid is None:
                        print("Assistant: ❌ Please specify a subnet id.\n")
                        continue
                    import time as _t
                    end_unix = int(_t.time())
                    start_unix = max(0, end_unix - minutes * 60)
                    from tools.tools_subnet import fetch_subnet_ohlc as _fetch_ohlc
                    # res as seconds string for per-minute candles
                    payload = {"netuid": netuid, "start_unix": start_unix, "end_unix": end_unix, "res": "60"}
                    print(f"DEBUG: Calling fetch_subnet_ohlc with: {payload}")
                    res = _fetch_ohlc.invoke(payload) if hasattr(_fetch_ohlc, 'invoke') else _fetch_ohlc(**payload)
                    ok = bool((res or {}).get('success'))
                    cnt = (res or {}).get('count')
                    msg = f"Retrieved {cnt} OHLC candles for subnet {netuid} (last {minutes}m)" if ok else f"Fetch failed: {(res or {}).get('message') or (res or {}).get('error')}"
                    print(f"Assistant: {'✅' if ok else '❌'} {msg}\n")
                    log_agent_interaction(user, msg, [("fetch_subnet_ohlc", payload)])
                    continue
        except Exception:
            pass
        # Intercept: Save OHLC last-hours to CSV then import into DB
        # Examples:
        #   "save ohlc last 24h for subnet 83 res 1h to db"
        #   "save ohlc 83 last 24 hours 1m to db"
        try:
            txt = user.strip()
            if re.search(r"save\s+ohlc.*to\s+db", txt, re.IGNORECASE):
                # netuid
                ids = [int(n) for n in re.findall(r"\b(\d{1,4})\b", txt)]
                netuid = ids[0] if ids else None
                # hours
                hours_back = None
                m_hours = re.search(r"last\s*(\d+)\s*(?:h|hours?)\b", txt, re.IGNORECASE)
                if m_hours:
                    hours_back = int(m_hours.group(1))
                # res (1m/5m/15m/1h/1d)
                m_res = re.search(r"\b(1m|5m|15m|1h|1d)\b", txt, re.IGNORECASE)
                res_token = (m_res.group(1).lower() if m_res else '1m')
                if netuid is None or hours_back is None:
                    print("Assistant: ❌ Please specify subnet ID and hours (e.g., 'save ohlc last 24h for subnet 83 res 1h to db').\n")
                    continue
                # Step 1: export CSV
                from tools.tools_subnet import save_subnet_ohlc_last_hours_csv as _export_one
                # Let the tool auto-name the file; it returns file_path
                payload_export = {"netuid": netuid, "filename": "", "hours_from_end": hours_back, "res": res_token}
                print(f"DEBUG: Calling save_subnet_ohlc_last_hours_csv with: {payload_export}")
                res1 = _export_one.invoke(payload_export) if hasattr(_export_one, 'invoke') else _export_one(**payload_export)
                if not (res1 or {}).get('success'):
                    print(f"Assistant: ❌ Export failed: {(res1 or {}).get('error','unknown')}\n")
                    log_agent_interaction(user, "export_failed", [("save_subnet_ohlc_last_hours_csv", payload_export)])
                    continue
                csv_path = (res1 or {}).get('file_path')
                # Step 2: import to DB
                from tools.tools_ohlc_db import ohlc_import_csvs as _import
                payload_import = {"db_path": DEFAULT_DB_PATH, "interval": res_token, "csv_files": [csv_path]}
                print(f"DEBUG: Calling ohlc_import_csvs with: {payload_import}")
                res2 = _import.invoke(payload_import) if hasattr(_import, 'invoke') else _import(**payload_import)
                if not (res2 or {}).get('success'):
                    print(f"Assistant: ❌ Import failed: {(res2 or {}).get('error','unknown')}\n")
                    log_agent_interaction(user, "import_failed", [("ohlc_import_csvs", payload_import)])
                    continue
                inserted = (res2 or {}).get('inserted')
                table = (res2 or {}).get('table')
                print(f"Assistant: ✅ Saved OHLC to DB: {inserted} rows into {table} from {csv_path}\n")
                log_agent_interaction(user, "export_then_import_ok", [("save_subnet_ohlc_last_hours_csv", payload_export), ("ohlc_import_csvs", payload_import)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Save to DB failed: {e}\n")
            log_agent_interaction(user, f"Save to DB error: {e}", [])
        # Intercept: Backfill OHLC for ALL subnets (background task)
        # Examples:
        #   "backfill all subnets last 1h res 1m"
        #   "refresh all subnets ohlc last 6 hours 5m"
        try:
            txt = user.strip().lower()
            if re.search(r"\b(all\s+subnets)\b.*\b(ohlc|backfill|refresh)\b", txt):
                # hours
                hours_back = 1
                m_hours = re.search(r"last\s*(\d+)\s*(?:h|hours?)\b", txt)
                if m_hours:
                    hours_back = int(m_hours.group(1))
                # res
                m_res = re.search(r"\b(1m|5m|15m|1h|1d)\b", txt)
                res_token = (m_res.group(1).lower() if m_res else '1m')
                # optional max_subnet_id
                m_max = re.search(r"max\s*subnet\s*id\s*(\d+)", txt)
                max_id = int(m_max.group(1)) if m_max else 128
                from tools.tools_subnet import save_all_subnets_ohlc_data as _all_ohlc
                payload = {"hours_from_end": hours_back, "res": res_token, "max_subnet_id": max_id}
                print(f"DEBUG: Calling save_all_subnets_ohlc_data with: {payload}")
                res_all = _all_ohlc(**payload)  # function starts background task and returns task_id
                ok = bool((res_all or {}).get('success'))
                task_id = (res_all or {}).get('task_id')
                msg = f"Started all-subnets OHLC backfill (task_id={task_id})" if ok else f"All-subnets backfill failed: {(res_all or {}).get('error')}"
                print(f"Assistant: {'✅' if ok else '❌'} {msg}\n")
                log_agent_interaction(user, msg, [("save_all_subnets_ohlc_data", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ All-subnets backfill error: {e}\n")
            log_agent_interaction(user, f"All-subnets backfill error: {e}", [])
        # Intercept: Live comprehensive snapshot for ALL subnets
        # Example: "live snapshot all subnets" or "all subnets live comprehensive"
        try:
            txt = user.strip().lower()
            if re.search(r"\b(all\s+subnets)\b.*\b(live|snapshot|comprehensive)\b", txt):
                from tools.tools_subnet import save_all_subnets_live_comprehensive as _live_all
                print("DEBUG: Calling save_all_subnets_live_comprehensive()")
                res_live = _live_all()
                ok = bool((res_live or {}).get('success', True))
                print(f"Assistant: {'✅' if ok else '❌'} Live comprehensive snapshot started\n")
                log_agent_interaction(user, "all_subnets_live_comprehensive", [("save_all_subnets_live_comprehensive", {})])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Live snapshot error: {e}\n")
            log_agent_interaction(user, f"All-subnets live snapshot error: {e}", [])
        # Intercept: One-shot backfill + import for ALL subnets (background)
        # Examples:
        #   "backfill import all subnets last 6 hours 5m"
        #   "import backfill all subnets last 24h 1m"
        try:
            txt = user.strip().lower()
            # Require presence of all three keywords in any order using lookaheads
            if re.search(r"(?=.*\ball\s+subnets\b)(?=.*\bbackfill\b)(?=.*\bimport\b)", txt):
                # hours
                hours_back = 1
                m_hours = re.search(r"last\s*(\d+)\s*(?:h|hours?)\b", txt)
                if m_hours:
                    hours_back = int(m_hours.group(1))
                # res
                m_res = re.search(r"\b(1m|5m|15m|1h|1d)\b", txt)
                res_token = (m_res.group(1).lower() if m_res else '1m')
                # optional max_subnet_id
                m_max = re.search(r"max\s*subnet\s*id\s*(\d+)", txt)
                max_id = int(m_max.group(1)) if m_max else 128
                from tools.tools_subnet import save_all_subnets_ohlc_data_and_import as _all_import
                payload = {"hours_from_end": hours_back, "res": res_token, "max_subnet_id": max_id, "db_path": DEFAULT_DB_PATH}
                print(f"DEBUG: Calling save_all_subnets_ohlc_data_and_import with: {payload}")
                res_job = _all_import(**payload)
                ok = bool((res_job or {}).get('success'))
                task_id = (res_job or {}).get('task_id')
                msg = f"Backfill+Import started (task_id={task_id}) for res={res_token}, hours={hours_back}, max_subnet_id={max_id}"
                print(f"Assistant: {'✅' if ok else '❌'} {msg}\n")
                log_agent_interaction(user, msg, [("save_all_subnets_ohlc_data_and_import", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Backfill+Import start failed: {e}\n")
            log_agent_interaction(user, f"Backfill+Import error: {e}", [])
        # Intercept: Fetch TAO OHLC last N hours (preview)
        # Examples:
        #   "fetch tao ohlc last 24h 1m"
        #   "fetch tao ohlc last 6 hours 1h"
        try:
            txt = user.strip().lower()
            if re.search(r"fetch\s+tao\s+ohlc", txt):
                # hours
                hours_back = None
                m_hours = re.search(r"last\s*(\d+)\s*(?:h|hours?)\b", txt)
                if m_hours:
                    hours_back = int(m_hours.group(1))
                # period
                m_per = re.search(r"\b(1m|1h|1d)\b", txt)
                period = (m_per.group(1) if m_per else '1h')
                if hours_back is None:
                    print("Assistant: ❌ Please specify hours (e.g., 'fetch tao ohlc last 24h 1m').\n")
                    continue
                from tools.tools_tao import fetch_tao_ohlc_last_hours as _tao_last
                payload = {"hours_from_end": hours_back, "period": period}
                print(f"DEBUG: Calling fetch_tao_ohlc_last_hours with: {payload}")
                res = _tao_last.invoke(payload) if hasattr(_tao_last, 'invoke') else _tao_last(**payload)
                ok = True if isinstance(res, list) else bool((res or {}).get('success', True))
                count = len(res) if isinstance(res, list) else (res or {}).get('count')
                print(f"Assistant: {'✅' if ok else '❌'} TAO OHLC fetched (period={period}, hours={hours_back}, candles={count})\n")
                log_agent_interaction(user, "fetch_tao_ohlc_last_hours", [("fetch_tao_ohlc_last_hours", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ TAO fetch failed: {e}\n")
            log_agent_interaction(user, f"TAO fetch error: {e}", [])
        # Intercept: Save TAO OHLC last-hours to CSV then import into DB
        # Examples:
        #   "save tao ohlc last 24h 1m to db"
        #   "save tao ohlc last 7 hours 1h to db"
        try:
            txt = user.strip().lower()
            if re.search(r"save\s+tao\s+ohlc.*to\s+db", txt):
                m_hours = re.search(r"last\s*(\d+)\s*(?:h|hours?)\b", txt)
                hours_back = int(m_hours.group(1)) if m_hours else None
                m_per = re.search(r"\b(1m|1h|1d)\b", txt)
                period = (m_per.group(1) if m_per else '1h')
                if hours_back is None:
                    print("Assistant: ❌ Please specify hours (e.g., 'save tao ohlc last 24h 1m to db').\n")
                    continue
                # Step 1: export TAO OHLC CSV
                from tools.tools_tao import save_tao_ohlc_csv as _save_tao
                payload_export = {"filename": "", "period": period, "hours_from_end": hours_back}
                print(f"DEBUG: Calling save_tao_ohlc_csv with: {payload_export}")
                res1 = _save_tao.invoke(payload_export) if hasattr(_save_tao, 'invoke') else _save_tao(**payload_export)
                if not (res1 or {}).get('success'):
                    print(f"Assistant: ❌ TAO export failed: {(res1 or {}).get('error','unknown')}\n")
                    log_agent_interaction(user, "tao_export_failed", [("save_tao_ohlc_csv", payload_export)])
                    continue
                csv_path = (res1 or {}).get('file_path')
                # Map period->interval for DB import
                interval = period
                from tools.tools_ohlc_db import ohlc_import_csvs as _import
                payload_import = {"db_path": DEFAULT_DB_PATH, "interval": interval, "csv_files": [csv_path]}
                print(f"DEBUG: Calling ohlc_import_csvs with: {payload_import}")
                res2 = _import.invoke(payload_import) if hasattr(_import, 'invoke') else _import(**payload_import)
                if not (res2 or {}).get('success'):
                    print(f"Assistant: ❌ TAO import failed: {(res2 or {}).get('error','unknown')}\n")
                    log_agent_interaction(user, "tao_import_failed", [("ohlc_import_csvs", payload_import)])
                    continue
                inserted = (res2 or {}).get('inserted')
                table = (res2 or {}).get('table')
                print(f"Assistant: ✅ Saved TAO OHLC to DB: {inserted} rows into {table} from {csv_path}\n")
                log_agent_interaction(user, "tao_export_then_import_ok", [("save_tao_ohlc_csv", payload_export), ("ohlc_import_csvs", payload_import)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ TAO save-to-DB failed: {e}\n")
            log_agent_interaction(user, f"TAO save-to-DB error: {e}", [])
        # Intercept: "query <interval> <netuids...> limit <N>" (e.g., "query 1m 83 62 limit 1000")
        try:
            txt = user.strip()
            m = re.search(r"\bquery\s+(?P<iv>(?:1m|5m|15m|1h|1d))\b(?P<rest>.*)$", txt, re.IGNORECASE)
            if m:
                iv = m.group('iv')
                rest = m.group('rest') or ''
                # Extract netuids from rest
                netuids = [int(n) for n in re.findall(r"\b(\d{1,4})\b", rest)]
                lim_m = re.search(r"limit\s+(\d+)", rest, re.IGNORECASE)
                limit = int(lim_m.group(1)) if lim_m else 100
                from tools.tools_ohlc_db import ohlc_query as _query
                payload = {"db_path": DEFAULT_DB_PATH, "interval": iv, "netuids": (netuids or None), "limit": limit}
                print(f"DEBUG: Calling ohlc_query with: {payload}")
                res = _query.invoke(payload) if hasattr(_query, 'invoke') else _query(db_path=DEFAULT_DB_PATH, interval=iv, netuids=(netuids or None), start_block=None, end_block=None, limit=limit)
                cnt = (res or {}).get('count') or 0
                table = (res or {}).get('table') or 'ohlc'
                print(f"Assistant: 📊 Returned {cnt} rows from {table} (interval={iv}, netuids={(netuids or 'ALL')}, limit={limit})\n")
                log_agent_interaction(user, f"Returned {cnt} rows from {table}", [("ohlc_query", payload)])
                continue
        except Exception:
            pass
        # Intercept: "count ohlc[_interval]" (e.g., "count ohlc_1m" or just "count ohlc")
        try:
            m3 = re.search(r"count\s+ohlc(?:_(1m|5m|15m|1h|1d))?\b", user.strip(), re.IGNORECASE)
            if m3:
                interval = m3.group(1) or '1m'
                table = f"ohlc_{interval}"
                with sqlite3.connect(DEFAULT_DB_PATH) as conn:
                    cur = conn.cursor()
                    cur.execute(f"SELECT COUNT(*) FROM {table}")
                    cnt = int(cur.fetchone()[0])
                print(f"Assistant: 📈 {table} rows: {cnt}\n")
                log_agent_interaction(user, f"Counted {table} rows: {cnt}", [("sqlite_count", {"table": table, "database": DEFAULT_DB_PATH})])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Count failed: {e}\n")
            log_agent_interaction(user, f"Count error: {e}", [])
            # fall through
        # Intercept: "select all ohlc[_interval]" with safety limit
        try:
            m4 = re.search(r"select\s+all\s+ohlc(?:_(1m|5m|15m|1h|1d))?\b", user.strip(), re.IGNORECASE)
            if m4:
                interval = m4.group(1) or '1m'
                iv = interval
                limit = 1000  # safety cap
                from tools.tools_ohlc_db import ohlc_query as _query
                payload = {"db_path": DEFAULT_DB_PATH, "interval": iv, "netuids": None, "limit": limit}
                print(f"DEBUG: Calling ohlc_query with: {payload}")
                res = _query.invoke(payload) if hasattr(_query, 'invoke') else _query(db_path=DEFAULT_DB_PATH, interval=iv, netuids=None, start_block=None, end_block=None, limit=limit)
                cnt = (res or {}).get('count') or 0
                print(f"Assistant: 📊 Returned {cnt} rows from ohlc_{iv} (limit={limit})\n")
                log_agent_interaction(user, f"Returned {cnt} rows from ohlc_{iv}", [("ohlc_query", payload)])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Query failed: {e}\n")
            log_agent_interaction(user, f"Query error: {e}", [])
            # fall through
        # Intercept: "top N rows" or "select top N rows" (defaults to ohlc_1m)
        try:
            m2 = re.search(r"(?:select\s+)?top\s+(?P<lim>\d+)\s*(?:rows)?$", user.strip(), re.IGNORECASE)
            if m2:
                limit = int(m2.group('lim'))
                iv = '1m'
                from tools.tools_ohlc_db import ohlc_query as _query
                payload = {"db_path": DEFAULT_DB_PATH, "interval": iv, "netuids": None, "limit": limit}
                print(f"DEBUG: Calling ohlc_query with: {payload}")
                res = _query.invoke(payload) if hasattr(_query, 'invoke') else _query(db_path=DEFAULT_DB_PATH, interval=iv, netuids=None, start_block=None, end_block=None, limit=limit)
                cnt = (res or {}).get('count') or 0
                table = (res or {}).get('table') or 'ohlc'
                print(f"Assistant: 📊 Returned {cnt} rows from {table} (interval={iv}, limit={limit})\n")
                log_agent_interaction(user, f"Returned {cnt} rows from {table}", [("ohlc_query", payload)])
                continue
        except Exception:
            pass
        # Intercept: "top N rows from <table>" using sqlite directly
        try:
            mtab = re.search(r"top\s+(\d+)\s+rows?\s+from\s+([A-Za-z0-9_]+)", user.strip(), re.IGNORECASE)
            if mtab:
                limit = int(mtab.group(1))
                table = mtab.group(2)
                sql = f"SELECT * FROM {table} LIMIT {limit}"
                print(f"DEBUG: SQLite query on {DEFAULT_DB_PATH}: {sql}")
                with sqlite3.connect(DEFAULT_DB_PATH) as conn:
                    conn.row_factory = sqlite3.Row
                    cur = conn.cursor()
                    cur.execute(sql)
                    rows = [dict(r) for r in cur.fetchall()]
                preview = rows[:min(len(rows), 5)]
                print(f"Assistant: ✅ Top {limit} rows from {table} (showing {len(preview)}):\n{preview}\n")
                log_agent_interaction(user, f"Top {limit} rows from {table}", [("sqlite_query", {"db": DEFAULT_DB_PATH, "sql": sql})])
                continue
        except Exception as e:
            print(f"Assistant: ❌ Table query failed: {e}\n")
            log_agent_interaction(user, f"Table query error: {e}", [])

        # No intercept matched → hand off to agent graph (LLM with tools)
        try:
            # Append user message to conversation state
            state["messages"].append({"role": "user", "content": user})
            result = agent.invoke(state)
            # Merge state for continuity
            state = {**state, **result}
            # Extract latest AI response content (robust to different msg types)
            last_msg = state["messages"][-1]
            content = None
            try:
                # langchain_core.messages.AIMessage
                content = getattr(last_msg, "content", None)
            except Exception:
                pass
            if content is None and isinstance(last_msg, dict):
                content = last_msg.get("content")
            if content:
                print(f"Assistant: {content}")
            else:
                print("Assistant: (no content response)")
            continue
        except Exception as e:
            print(f"Assistant: ❌ Error processing your request via agent graph: {e}")
            continue

# Backward-compatible alias: ensure all callers use the pure CLI
run_cli = run_cli_pure

if __name__ == "__main__":
    run_cli()
