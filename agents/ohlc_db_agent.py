"""
OHLC DB Agent

Natural-language control over the structured OHLC database: schema init,
imports per interval, and queries for downstream agents.
"""

from __future__ import annotations

from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama
import re

from config.logging_config import get_logger
ohlc_db_logger = get_logger("ohlc_db_agent", extra={"agent": "ohlc_db"})

from tools.tools_ohlc_db import (
    ohlc_create_schema,
    ohlc_import_csvs,
    ohlc_upsert_rows,
    ohlc_query,
)

logger = setup_logger("ohlc_db_agent", "logs/ohlc_db_agent.log")


class OHLCDBState(TypedDict):
    messages: Annotated[list, "Messages in the conversation"]
    db_path: str
    results: dict


def get_llm():
    return ChatOllama(model="gpt-oss:20b", temperature=0.1, num_ctx=4096)


def process(state: OHLCDBState):
    msgs = state.get("messages", [])
    if not msgs:
        return {"messages": [{"role": "assistant", "content": "How can I help with OHLC database? (init schema, import csv, query)"}], "results": {}}
    text = msgs[-1].get("content", "").lower()
    db_path = state.get("db_path") or "data/market_data.db"

    # Parse intents
    if any(x in text for x in ["init schema", "create schema", "setup tables"]):
        drop = bool(re.search(r"drop|reset|recreate", text))
        res = ohlc_create_schema.invoke({"db_path": db_path, "drop_existing": drop}) if hasattr(ohlc_create_schema,'invoke') else ohlc_create_schema(db_path, drop)
        msg = "✅ Schema initialized" if res.get("success") else f"❌ Schema error: {res.get('error')}"
        return {"messages": msgs + [{"role": "assistant", "content": msg}], "results": {"schema": res}, "db_path": db_path}

    if any(x in text for x in ["import csv", "ingest csv", "load csv"]):
        # detect interval token
        iv = "1m"
        for cand in ["1m","5m","15m","1h","1d"]:
            if cand in text:
                iv = cand; break
        # naive file capture (filenames in quotes)
        files = re.findall(r"['\"]([^'\"]+\.csv)['\"]", msgs[-1].get("content", ""))
        res = ohlc_import_csvs.invoke({"db_path": db_path, "interval": iv, "csv_files": files}) if hasattr(ohlc_import_csvs,'invoke') else ohlc_import_csvs(db_path, iv, files)
        msg = f"✅ Imported {res.get('inserted',0)} rows to {res.get('table')}" if res.get("success") else f"❌ Import error: {res.get('error')}"
        return {"messages": msgs + [{"role": "assistant", "content": msg}], "results": {"import": res}, "db_path": db_path}

    if any(x in text for x in ["query", "select", "fetch"]):
        iv = "1m"
        for cand in ["1m","5m","15m","1h","1d"]:
            if cand in text:
                iv = cand; break
        # extract netuids
        ns = [int(n) for n in re.findall(r"\b(\d+)\b", text) if int(n) < 10000]
        netuids = ns if ns else None
        res = ohlc_query.invoke({"db_path": db_path, "interval": iv, "netuids": netuids, "limit": 100}) if hasattr(ohlc_query,'invoke') else ohlc_query(db_path, iv, netuids, None, None, 100)
        cnt = res.get("count", 0)
        msg = f"📊 Returned {cnt} rows from {res.get('table')}"
        return {"messages": msgs + [{"role": "assistant", "content": msg}], "results": {"query": res}, "db_path": db_path}

    # Help
    help_msg = (
        "Commands: 'init schema', 'import csv 1m "
        "\"data/subnetOHLC/subnet_83_ohlc_1m.csv\"', 'query 5m 83 55'."
    )
    return {"messages": msgs + [{"role": "assistant", "content": help_msg}], "results": state.get("results", {})}


def build_ohlc_db_agent():
    graph = StateGraph(OHLCDBState)
    graph.add_node("process", process)
    graph.set_entry_point("process")
    graph.add_edge("process", END)
    return graph.compile(checkpointer=None, debug=False)


ohlc_db_agent = build_ohlc_db_agent()
