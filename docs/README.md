PythonSubTensor — Data + Stake Tools
====================================

This repo contains:
- TAO/subnet data fetchers (`taoTools.py`, `subnetTools.py`)
- Lightweight wrappers for managing Bittensor stake via `btcli` (`stakeTools.py` + `scripts/stake_cli.py`)
- Data processing and analysis helpers; processed datasets are written under `data/analysis_ready` (preferred) with some tools also supporting `data/combined` for backward compatibility.

Prerequisites
- `btcli` installed and available on PATH (Bittensor/Finney).
- Configure your network and wallet via `btcli config set` and `btcli wallet create`.

Quick Start (Stake CLI)
- Wallet create (interactive): `python scripts/stake_cli.py wallet-create`
- Set config (interactive): `python scripts/stake_cli.py config-set`
- Wallet balance: `python scripts/stake_cli.py wallet-balance --wallet_name <NAME>`
- List subnets: `python scripts/stake_cli.py subnet-list`
- Show subnet: `python scripts/stake_cli.py subnet-show --netuid 119`
- Stake add (multi): `python scripts/stake_cli.py stake-add --netuids 4,14,70 --amount 1.5`
- Stake list: `python scripts/stake_cli.py stake-list --wallet_name <NAME>`
- Stake transfer (interactive): `python scripts/stake_cli.py stake-transfer`
- Stake move (interactive): `python scripts/stake_cli.py stake-move`

Notes
- Many `btcli` flows are interactive (passwords, confirmations). The CLI passes through stdin/stdout so you can answer prompts.
- Minimum transaction size: 0.0005 TAO (500,000 RAO).
- Ensure `btcli` network is set appropriately (e.g., testnet) before executing staking operations.

Programmatic (JSON-like) access for LLM tools
- Import parsed, JSON-like functions:
  - `from tools_btcli import btcli_wallet_balance, btcli_subnet_list, btcli_subnet_show, btcli_stake_list`
  - These return Python dicts/lists by parsing btcli output.
- Action helpers (non-interactive when flags available):
    - `btcli_stake_add(...)` or `btcli_stake_add_by_uid(netuid, uid, amount, ...)`
    - `btcli_stake_transfer(wallet_name, dest_wallet_or_coldkey, netuid, amount, min_slippage_pct=None, ...)`
    - `btcli_stake_move(wallet_name, origin_netuid, dest_netuid, amount, min_slippage_pct=None, ...)`

LangChain/LLM integration (example)
```
from langgraph.prebuilt import ToolNode
from tools_btcli import (
    btcli_wallet_balance,
    btcli_subnet_list,
    btcli_subnet_show,
    btcli_stake_list,
    btcli_stake_add,
)

tools = [
    btcli_wallet_balance,
    btcli_subnet_list,
    btcli_subnet_show,
    btcli_stake_list,
    btcli_stake_add,
]
model_with_tools = llm.bind_tools(tools)
graph.add_node("tools", ToolNode(tools))
```

Stake Agent (Ollama + LangGraph)
- Run interactive agent: `python scripts/run_stake_agent.py`
- Configure model: `export OLLAMA_MODEL=llama3.1:latest` (defaults to this)
- Dependencies: `pip install langgraph langchain-core langchain-ollama typing_extensions`

Caveats
- Parsing relies on btcli’s text tables and may vary by version/localization.
- Non-interactive flags (e.g., `--wallet_name`, `--wallet_hotkey`, `--hotkey`, `--amount`, `--netuid`, `--yes`) can differ across btcli versions.
  If your environment uses dotted options (`--wallet.name`, etc.), pass them via `extra_args=[...]`.
  Slippage flags also vary; by default we use `--min-slippage <pct>`. If your btcli expects a different flag (e.g., `--max-slippage`), pass `slippage_flag='--max-slippage'`.
  All action tools return `{'returncode','stdout','stderr'}` so agents can decide on retries or display details.

Data locations and conventions
- Preferred processed datasets: `data/analysis_ready/*.csv`
- Legacy/compat datasets: `data/combined/*.csv`
- Quick exports and ad‑hoc CSVs: `data/exports/`
- You can set `DATA_LOADER_DEFAULT_ANALYSIS_READY=1` to direct combined outputs to `analysis_ready` by default.
