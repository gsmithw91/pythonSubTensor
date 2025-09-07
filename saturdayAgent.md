Today I want to take a look at more of the backend and make sure I have solid implementation that will be useable across different interfaces

One of the things that I know could help is having better formatted answers and having more responses sent to the user when the model is thinking or executing tools, that way
in something like Discord users would get messages instead of just waiting with '....typing'
    -CLI tools, the most straight forward this already seems pretty solid but i want to make sure all of the agents are integrated properly into the orchestrator 
    -React Front end- should be a straightforward way to use the agent not much change is needed here 
    -Discord - this agent/service could use more revision to give a cleaner interaction, in particular the ability for the orchestrator or a sub agent to find and return files 


The end goal is to essentially have end-to-end capabilities through multiple interfaces where a user can do the following

Agents:
    -Introduce state/context to improve the interaction between the below agents 
    -Request subnet and TAO pricing information via subnet_data_agent.py and its tools. 
        -We could defintely improve on file structure and naming convention when saving and loading data, currently the data fold is messy and not very organized 
    -Clean combine and load data to the state graph with - data_loader_agent.pretty
        -I want to make sure this agent has the access to the tools needed to clean and combine data. If our file naming convention in subnet_data_agent and subnet tools are 
        impvoed, this agent could better handle combining, cleaning and retriving data to be given to the state/context and save it as CSV after performing and required/requested
        transformation. 
            -We do a lot of batch exporting by subnet so it would be usful to be able to combine this data. One of the services runs a data pull ever 15 minutes and one every hour
            this is to catch quick price changes and form an idea about momentum that a subnet work may have 
    -Perform Anlysis on the data and make insights with - analysis_agent.py 
        -This hasn't been tested as thoroughly, i would like for this agent to servce as the math/stats brain for the orchestrator so that we can perform different analysis and 
        add that to state/context so that strategy and decisions agents can use this insight
    -Come up with different strategies based on analysis and retrieved data  - strategy_agent.py
        -This agent would be the most beneficial to have thought out responses as I am not super famimilar with trading strategies and would want to try out many different ones
    -Make decisions about the data and make suggestions for adding and removing stake - decision_agent.pretty
        -This agent would help decide what subnetworks to invest in and possibly have paper trading strategies 
            -An idea would be to say 'If you had put X TAO in these subnets, you could have have X% increase', of course this would use the by the minute subnet ohlc information
            from the data loader or the insights given through state/context 
    -Be informed of alerts through alert_agent.py and alerts services
        -This one is the last one added and not as well thought out, the idea here is to have an alert service (which we do have and is working in discord)
            -Current the service gives great information about changes and sends it to DISCORD_ALERT_CHANNEL(given in .env)
    -Be able to manage wallet balance, stake listing, stake adding and removing through the use of stake_agent based on load/analyze/strategy/decision workflow above
        -This was tested and was working but i want to double check the removing stake function/tool 
    -Interfact with orchestrator agent via CLI, React App, and Discord and have similar capabilities and experience
        -The most crucial  piece as this is how the different intefaces will be interacting with the capabilities of the different agents
        -Currently i want to add the following functions explore_directory, find_files_by_pattern, check_file_exists to capabilities so that we don't have to use agents to
        achieve this , the orchestrator could do this directly
        -I lke formatting the output for front-end, we could probably enhance this for the different use cases 
        -I haven't thought out/tested much of the workflows functionality. 
Services:
    -Alert service - should be emitting alerts for other areas to 'consume' 
        -currently I am getting updates after the hourly and 15 minute fetch(for staked subnets) and this has been very helpful. It would be great to enhance this so that whenever 
        trends are noticed using this information i also get 'High Value' Alerts that let me know about the momentum for, triggereing buys and sells. 
            -It would be great to extend the functionality of these so that I could respond to the alerts and make buys and sells based off these signals 
        -would also be great to have alerts that have derived for infromation that is dervied frrom the loading/analysis/strategy/decision workflow described above
            -'Your stake in subnet 83 is up 63 %, would you like to sell some off to take profits'
            -'You're hitting a stop loss on these subnets, would you like to remove some' 
        -Would be great to be able to take actions via messaging back to 'Please buy' 
        -Alerts for wallet and stake balance changes to monitor when balances have sudden shif 
        -Alerts for all staking operations (adding, removing swapping) 
    -Discord Bot- should service as as way to interact with orchestator 
        -This is probably this most useful and meaningful interface to use to get insights. i have set up a channel for alerts directly using 
            DISCORD_ALERT_CHANNEL_ID=1366996788493418617
            DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID=1366996788493418617
        -I think currently a few use can interact with it there for certain purposes, but when it comes to staking/walllet operations it is limited to DM messaging 
            DISCORD_ADMIN_USER_IDS=711687371325964288, 208658382272462849
                -Have access to request limited functionality from the agents 
            DISCORD_STAKE_WRITE_ADMIN_USER_IDS=711687371325964288
                -Have DM access to stake, add , remove money 
        -If you have ideas to expand the capabilities it would be great 
        -the card feedback from the agent is very helpful, standardized responses should always come back like this otherwise plan text is fine 
        -There seems to be timing issues because the agent sometimes has to think and take time to repsonse . I am getting 'typing...' notficiation but perhaps we send messaging
        to let the user know that the agent is responding. 
        -Pretty unfamiliar with the total capabilities of discord but i would love to hear more suggestions based on everything above about how we could extend the capabilities
    -OHLC minute sservices
        -as described earlier this grabs infromation about the subnets at certain interval and focused subnets and a more frequent interval 
        -enhancing this while resppecting my TAO stats API limit (60 per minute) would be helpful 
        -Perhaps these messages could be more given as they are and also 'insight' alerts that have gone through load/analyze/strategy/decision workflows described 

React: 
    -Havent' touched this as much, could use revamping and considerable revision given the above changes but would rather focus on backend for the time being 
Docker vs scripts launch
    -I am making this containerizable so that I can run this when i switch from my Ubuntu setup  to the Windows setup so that I have consistency. Currently I am in ubuntu annd
    will use ./start_frontend ./start_backend to launch the server 
    -


General Considerations
    -I want to make sure I have extensive logging throughout the application

Sample .env file 


BACKEND_BASE_URL=http://127.0.0.1:5001
ENABLE_DISCORD_BOT=1
DISCORD_TOKEN=
DISCORD_CLIENT_ID=1370886993621422140
DISCORD_CLIENT_SECRET=
DISCORD_CREATE_THREADS=1 
COMMAND_RATE_LIMIT_SECONDS=2
DISCORD_SESSION_PATH=data/bot_sessions.json
DISCORD_SENSITIVE_DM_ONLY=1

DISCORD_ADMIN_USER_IDS=711687371325964288, 208658382272462849

DISCORD_STAKE_WRITE_ADMIN_USER_IDS=711687371325964288


BTCLI_PASSWORD=
COLDKEY_WALLET_NAME=STSCryptoVid
HOTKEY_WALLET_NAME=TestHotKey


OLLAMA_MODEL=gpt-oss:20b
OLLAMA_MODEL_SIMPLE=llama3.1
OLLAMA_MODEL_COMPLEX=gpt-oss:20b
OLLAMA_VISION_MODEL=gemma3


FLASK_HOST=127.0.0.1
FLASK_DEBUG=0
ORCHESTRATOR_LOG_LEVEL=INFO
WORKFLOW_STATE_DIR=/abs/path/to/workflows - maybe need to enhance improve this implementation 

OHLC_SERVICE_INTERVAL_SECONDS=3600
OHLC_SERVICE_RES=1m
OHLC_SERVICE_MAX_SUBNET_ID=128
OHLC_DB_PATH=data/market_data.db
OHLC_SNAPSHOT_DIR=data/servicesnapshots
OHLC_ALIGN_TO_HOUR=1
OHLC_STATE_PATH=data/servicesnapshots/ohlc_minute_state.json


ORCHESTRATOR_CHAT_TIMEOUT_SECONDS=600
DISCORD_CHAT_TIMEOUT_SECONDS=600

DISCORD_ALERT_CHANNEL_ID=1366996788493418617

ENABLE_PRICE_ALERT_SERVICE=1
PRICE_ALERT_INTERVAL_SECONDS=900
PRICE_ALERT_MIN_CHANGE_PCT=0            # optional filter
PRICE_ALERT_ENRICH_WITH_ANALYSIS=1      # optional; adds returns summary
PRICE_ALERT_ANALYSIS_TIMEFRAME=1h       # optional; defaults 1h
PRICE_ALERT_ANALYSIS_RES=1m       
PRICE_ALERT_USE_ALERT_AGENT=1
PRICE_ALERT_ANALYSIS_TIMEFRAME=1h
PRICE_ALERT_ANALYSIS_RES=1m


ALL_SUBNET_ALERT_INTERVAL_SECONDS=3600
ALL_SUBNET_ALERT_TOP_N=10
DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID=1366996788493418617

PRICE_ALERT_USE_ALERT_AGENT=1
PRICE_ALERT_ENRICH_WITH_ANALYSIS=1


DATA_HOST_DIR=/mnt/c/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/data
LO



I have put it through an LLM to give you cleaner instructions 


Perfect — let’s expand and enhance your draft into a more complete, structured design specification. I’ll keep the technical depth you provided, but enrich it with expanded sections, clearer hierarchies, suggested workflows, and additional considerations that will help when you or others work on this project.

Multi-Agent Orchestrator Design Specification
Vision

Create a modular multi-agent orchestration system with consistent cross-interface behavior (CLI, React, Discord). Users should be able to interact seamlessly with backend agents and services, receiving actionable insights, managing wallets, and responding to alerts — all while the system maintains context and state across interactions.

1. Backend Orchestration
Goals

Provide a single orchestration layer that routes tasks to specialized agents.

Manage state/context for continuity across sessions and interfaces.

Allow agents to interact in pipelines (data → analysis → strategy → decision → action).

Provide real-time feedback (progress messages, intermediate outputs).

Features

Agent Integration: Consistent interface for calling and chaining agents.

File Operations: Orchestrator supports explore_directory, find_files_by_pattern, and check_file_exists natively.

Output Formatting: Unified, customizable formatting for CLI, React, and Discord.

Logging: Comprehensive structured logs for monitoring and debugging.

Workflows: Orchestrator defines reusable pipelines (e.g., data loading → analysis → strategy evaluation).

2. Interfaces
CLI

Already functional. Validate orchestrator-agent binding.

Add options for workflow execution (e.g., orchestrator run data-analysis).

React

Future revamp opportunity:

Dashboards for insights, alerts, and staking actions.

Graph visualizations of subnet data and momentum trends.

Interactive workflow builder UI.

Discord

Highest-priority improvements:

Better UX: Reduce “typing…” delays with interim status messages.

File Support: Agents/orchestrator can return structured files.

Alerts: Standardized card-based feedback (compact, visually distinct).

Role-Based Access:

Admins: full orchestration and staking.

Stake-Write Admins: restricted wallet/stake ops.

General Users: insights, alerts, simulations.

Interactive Alerts: Users can confirm actions (e.g., “✅ Sell now”).

3. Agents
Agent Responsibilities

subnet_data_agent.py

Fetches TAO/subnet pricing data.

To Improve: Standardize directory/file naming for clean downstream use.

data_loader_agent.pretty

Cleans, merges, and loads data into state graph.

Outputs CSV snapshots after transformation.

Supports batch subnet exports (15-min and hourly).

analysis_agent.py

Core stats/math engine.

Provides insights like momentum, volatility, or correlation.

To be expanded/tested for robust analytics coverage.

strategy_agent.py

Proposes trading strategies based on state/context.

Must return structured, reasoned strategies (with pros/cons).

Allows experimentation with multiple approaches.

decision_agent.pretty

Simulates and recommends real staking decisions.

Supports paper-trading (e.g., “If you had staked 100 TAO last week…”).

alert_agent.py

Emits alerts (currently Discord).

Expand to:

Derived trend/momentum alerts.

Stop-loss / take-profit triggers.

Wallet/stake balance monitoring.

Two-way interaction: allow action from alerts.

stake_agent

Wallet/stake ops (list, add, remove).

Validate remove stake functionality.

orchestrator agent

Central dispatcher for all above agents.

Capabilities:

Workflow execution.

Direct file operations.

Output formatting per interface.

Future: AI-driven workflow optimization.

4. Services
Alert Service

Emits both raw updates (every 15 min / hourly) and derived insights.

Responds to patterns/trends by suggesting actions.

Can receive commands back (e.g., "Please stake 20 TAO").

Discord Bot

Key interface for orchestration.

Features:

Status messages for long operations.

Role-based permissions.

Rich responses (cards, graphs, insights).

Ability to execute workflows.

OHLC Minute Service

Periodic subnet OHLC data pulls.

Balances frequency vs. API limits (60/min).

Enhancements:

Pipeline data into analysis_agent automatically.

Tag results with momentum/volatility scores.

5. Deployment & Ops
Containerization

Dockerized services for cross-OS compatibility.

Scripts:

./start_frontend

./start_backend

Logging & Monitoring

Structured logging with log levels per agent/service.

Future:

Metrics dashboard (Grafana/Prometheus).

Discord “health alerts” when agents crash.

Configuration

.env structured for modularity.

Sensitive keys isolated (tokens, wallet creds).

Expand WORKFLOW_STATE_DIR handling for robustness.

6. Example Workflows
Data Workflow

subnet_data_agent fetches prices.

data_loader_agent merges, cleans, exports CSV.

analysis_agent computes volatility/momentum.

strategy_agent proposes staking options.

decision_agent simulates recommendations.

stake_agent executes if confirmed.

Alert Workflow

OHLC service detects volatility.

analysis_agent confirms momentum spike.

alert_agent sends Discord alert:

“Subnet 42 up 63% in 1h. Take profit?”

User replies “✅ Yes.”

stake_agent executes sell.

7. Future Considerations

Automated Strategy Backtesting: Run historical simulations to validate strategies.

Learning Loop: Feed decision outcomes back into strategy optimization.

Cross-Agent Knowledge Graph: Shared memory of subnet trends, actions, results.

Extended Interfaces: Mobile app or web dashboards.

Scalable Infrastructure: Horizontal scaling for high-frequency data pulls.





Follup focus on alerts 
    -I would like to focus more on the alerts and make the more meaningful as in giving suggetsions on when and where to buu more alpha fora subnet. 
    -We currenlt have alerts that get hourly and 15m pricing data. I am thinking it might be useful to have different levels of notifications and have a way to dynamically add 
    more subnets to the alert is their hourly prices are morving they should then be moved to the 15 minute alerts system. If the are moving agressively it would be helpful to have 
    it then move to a more agressive alert for 5 mins. and even scale it 1 min for recent trades that have a lot of activity 
    -The end goal is to have intelligent alerts delivered whenever meaning market moves are avilable. Notified when a stock is hot or dropping and know how to balance my portfolio     
    and make trade suggestions that I can execute in discord or VIA react. or via the CLI  

Please ask any clarification questions you may have 





Awesome project. Here’s a ready-to-run starter that uses Ollama + Playwright to visit each subnet’s /chart page, pull the sidebar stats (not OHLC), and spit out a CSV.

I generated a small repo for you:

scraper_agent.py – scraper + lightweight Ollama “agent”

requirements.txt

README.md

Why this works

It drives Chromium via Playwright, so it’s safe whether the site is server-rendered or hydrated client-side (Next.js, etc.).

It visits https://taostats.io/subnets/{id}/chart, grabs the page text, and extracts the sidebar values by matching the labels you see (e.g., “Emissions”, “Root Proportion”, “Emissions / Day”, etc.).
You can tweak the exact fields in the SIDEBAR_FIELDS list.

It can crawl https://taostats.io/subnets to auto-discover subnet IDs, or accept a list you provide.

The Ollama “agent” wraps scraping as a tool call so you can type things like “scrape all subnets to CSV”.

> [!NOTE]
> 

"""
taostats_agent: An Ollama-powered scraping agent that extracts sidebar metrics
for Bittensor subnets from https://taostats.io/subnets/{id}/chart and returns CSV.

Features
- Uses Playwright (Chromium) to render dynamic pages (works if SSR or CSR).
- Crawls the /subnets index to discover subnet IDs (or accept a list of IDs).
- Extracts sidebar fields via resilient text-based regex parsing.
- Saves results to CSV and optionally returns JSON.
- Lightweight "agent" loop with Ollama to interpret high-level tasks and call tools.

Usage examples
--------------
# 1) Scrape specific subnets and write CSV
python scraper_agent.py scrape --subnets 3 56 --out taostats.csv

# 2) Crawl all subnets currently listed and write CSV
python scraper_agent.py scrape --all --out taostats.csv

# 3) Chat agent mode (requires `ollama serve` running locally)
python scraper_agent.py chat

Requirements
------------
pip install -r requirements.txt
python -m playwright install chromium
"""

import argparse
import asyncio
import csv
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional

# ---- Optional Ollama (agent) ----
try:
    import ollama  # pip install ollama
    HAS_OLLAMA = True
except Exception:
    HAS_OLLAMA = False

from playwright.async_api import async_playwright

BASE = "https://taostats.io"
LISTING = f"{BASE}/subnets"

# Sidebar fields we want to extract. You can add/remove here.
SIDEBAR_FIELDS = [
    "Emissions",
    "Root Proportion",
    "Emissions / Day",
    "Owner / Day",
    "Miner / Day",
    "Validator / Day",
    "Reg Cost",
    "Recycled / Day",
    "UIDs",
]

VALUE_PATTERN = re.compile(r"""
    (?:
        ^|\n|\r                               # start or newline
    )
    (?P<label>{label})(?:\s*?:?)?            # the label
    [^\S\r\n]*                                # optional whitespace
    (?P<value>
        [-+]?                                 # sign
        (?:\d{1,3}(?:,\d{3})*|\d+)?           # integer part
        (?:\.\d+)?                            # decimal
        (?:%|[kKmMbB]|/|[\u03C4\u03C4]?)?     # % or suffix or TAO symbol
        (?:\s*/\s*\d+)?                       # UIDs like 256/256
        |
        [\u03C4]\s*\S+                        # TAO symbol + number
        |
        [A-Za-z]+                             # fallback token like 'NA'
    )
""", re.VERBOSE)

@dataclass
class SubnetMetrics:
    subnet_id: str
    url: str
    fields: Dict[str, str]

async def get_text(page) -> str:
    # Grab as much visible text as possible from the page
    body_text = await page.locator("body").inner_text()
    return body_text

async def discover_subnet_ids(page) -> List[str]:
    await page.goto(LISTING, wait_until="domcontentloaded")
    # Wait for rows to render; use a generic wait for anchors with /subnets/<id>
    await page.wait_for_timeout(1500)
    links = await page.eval_on_selector_all("a[href*='/subnets/']", "els => els.map(e => e.getAttribute('href'))")
    ids = set()
    for href in links:
        if not href:
            continue
        # Normalize like /subnets/56 or /subnets/56/chart
        m = re.search(r"/subnets/(\d+)", href)
        if m:
            ids.add(m.group(1))
    return sorted(ids, key=lambda x: int(x))

async def scrape_sidebar_for_subnet(page, subnet_id: str) -> SubnetMetrics:
    url = f"{BASE}/subnets/{subnet_id}/chart"
    await page.goto(url, wait_until="domcontentloaded")
    # Give time for any client-side render; increase if needed
    await page.wait_for_timeout(1500)

    # Try to prefer a container that includes "SUBNET DATA" if present.
    text = await get_text(page)

    extracted: Dict[str, str] = {}
    for label in SIDEBAR_FIELDS:
        # Build a label-specific regex
        pattern = re.compile(VALUE_PATTERN.pattern.format(label=re.escape(label)), re.VERBOSE)
        m = pattern.search(text)
        if m:
            value = m.group("value").strip()
            # Cleanup: remove stray newlines and currency symbols that sneak in
            value = re.sub(r"\s+", " ", value)
            extracted[label] = value
        else:
            # Try a looser search: next token after label
            m2 = re.search(re.escape(label) + r"\s+([^\n\r]+)", text)
            if m2:
                extracted[label] = m2.group(1).strip()
            else:
                extracted[label] = ""

    return SubnetMetrics(subnet_id=subnet_id, url=url, fields=extracted)

async def scrape_many(subnet_ids: Optional[List[str]] = None, crawl_all: bool = False) -> List[SubnetMetrics]:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            ids: List[str]
            if crawl_all or not subnet_ids:
                ids = await discover_subnet_ids(page)
            else:
                ids = [str(i) for i in subnet_ids]

            results: List[SubnetMetrics] = []
            for sid in ids:
                try:
                    metrics = await scrape_sidebar_for_subnet(page, sid)
                    results.append(metrics)
                except Exception as e:
                    # Capture the failure but keep going
                    results.append(
                        SubnetMetrics(subnet_id=sid, url=f"{BASE}/subnets/{sid}/chart", fields={"error": str(e)})
                    )
            return results
        finally:
            await browser.close()

def write_csv(records: List[SubnetMetrics], out_path: str) -> None:
    # Build header
    fieldnames = ["subnet_id", "url"] + SIDEBAR_FIELDS
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in records:
            row = {"subnet_id": r.subnet_id, "url": r.url}
            for k in SIDEBAR_FIELDS:
                row[k] = r.fields.get(k, "")
            writer.writerow(row)

# ---------------- Agent (very light) ----------------

SYSTEM_PROMPT = """You are a helpful assistant that can decide when to call tools.
You have these tools:
- scrape(subnets: list[int] | null, all: bool) -> returns JSON of scraped sidebar metrics.
- save_csv(filename: str, data: JSON) -> writes a CSV to disk and returns path.

Only call tools when the user asks for scraping or CSV results. Otherwise, answer normally.
"""

def tool_scrape(args: Dict[str, Any]) -> Dict[str, Any]:
    subnets = args.get("subnets")
    all_flag = args.get("all", False)
    results = asyncio.run(scrape_many(subnet_ids=subnets, crawl_all=all_flag))
    # Convert to plain dicts
    payload = [dict(subnet_id=r.subnet_id, url=r.url, **{k: r.fields.get(k, "") for k in SIDEBAR_FIELDS}) for r in results]
    return {"ok": True, "data": payload}

def tool_save_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    filename = args.get("filename", "taostats.csv")
    data = args.get("data", [])
    if not data:
        return {"ok": False, "error": "No data provided."}
    fieldnames = ["subnet_id", "url"] + SIDEBAR_FIELDS
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in data:
            writer.writerow(row)
    return {"ok": True, "path": os.path.abspath(filename)}

def chat_loop(model: str = "llama3.1:latest"):
    if not HAS_OLLAMA:
        print("Ollama not installed. Run `pip install ollama` and `ollama serve`.", file=sys.stderr)
        sys.exit(1)

    tools = {
        "scrape": tool_scrape,
        "save_csv": tool_save_csv,
    }

    tool_schemas = [
        {
            "type": "function",
            "function": {
                "name": "scrape",
                "description": "Scrape taostats sidebar metrics for given subnets or all.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "subnets": {"type": "array", "items": {"type": "integer"}},
                        "all": {"type": "boolean", "default": False},
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "save_csv",
                "description": "Save scraped data to a CSV file.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "filename": {"type": "string"},
                        "data": {"type": "array"},
                    },
                    "required": ["data"],
                },
            },
        },
    ]

    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    print("Agent ready. Type your request (e.g., 'scrape all subnets to CSV'). Ctrl+C to quit.")
    while True:
        user = input("\nYou: ")
        msgs.append({"role": "user", "content": user})

        resp = ollama.chat(model=model, messages=msgs, tools=tool_schemas)
        msgs.append(resp["message"])

        msg = resp["message"]
        if "tool_calls" in msg and msg["tool_calls"]:
            for call in msg["tool_calls"]:
                name = call["function"]["name"]
                args = json.loads(call["function"]["arguments"] or "{}")
                if name in tools:
                    result = tools[name](args)
                    msgs.append({"role": "tool", "content": json.dumps(result), "name": name})
                    # Continue the conversation so model can summarize / follow-up
                    resp = ollama.chat(model=model, messages=msgs, tools=tool_schemas)
                    msgs.append(resp["message"])
                    print(f"Agent: {resp['message']['content']}")
                else:
                    print(f"[Unknown tool: {name}]")
        else:
            print(f"Agent: {msg['content']}")

# ---------------- CLI ----------------

def main():
    parser = argparse.ArgumentParser(description="Scrape taostats.io subnet sidebar data.")
    subparsers = parser.add_subparsers(dest="cmd", required=True)

    sp_scrape = subparsers.add_parser("scrape", help="Scrape now and write CSV.")
    sp_scrape.add_argument("--subnets", nargs="*", type=int, help="Subnet IDs to scrape, e.g. 3 56")
    sp_scrape.add_argument("--all", action="store_true", help="Crawl index to scrape all subnets listed.")
    sp_scrape.add_argument("--out", default="taostats.csv", help="Output CSV path")

    sp_chat = subparsers.add_parser("chat", help="Run interactive Ollama agent.")
    sp_chat.add_argument("--model", default="llama3.1:latest", help="Ollama model tag")

    args = parser.parse_args()

    if args.cmd == "scrape":
        data = asyncio.run(scrape_many(subnet_ids=args.subnets, crawl_all=args.all))
        out_path = args.out
        write_csv(data, out_path)
        print(f"Wrote {out_path} with {len(data)} rows.")
    elif args.cmd == "chat":
        chat_loop(model=args.model)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()



