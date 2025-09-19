 ## Automated Arbitrage: Quick Start (Markdown Guide)

  This guide shows how to run an automated “arbitrage” instance end‑to‑end, see live alerts, and safely move from dry‑run to real trades. You currently have ~0.27 TAO free; the examples
  guard for that.

  - Assumptions
      - Backend is running (./start_backend.sh > out.txt).
      - Discord bot is online and AlertsRouter is configured (use DISCORD_ALERTS_CHANNEL_ID or fallback DISCORD_CHANNEL_ID).
      - OHLC minute service is started (Data freshness helps arbitrage and metrics).
  - Strategy behavior
      - Arbitrage rotates a small TAO amount toward recent outperformers among your currently staked subnets.
      - In dry-run it only proposes; in live it executes small top‑ups (per‑cycle cap + budget guardrails).

  ———

  ### 1) Prep: Ensure OHLC data is warm (optional but recommended)

  - Kick a minute cycle now (best‑effort):

  curl -s -X POST http://127.0.0.1:5001/api/services/ohlc_minute_service/run-now

  - If you want historical metrics (leaderboard/performance), a preset backfill can help:

  curl -s -X POST http://127.0.0.1:5001/api/services/ohlc/backfill \
    -H 'Content-Type: application/json' \
    -d '{"hours_from_end":24,"res":"1h","merge_to_db":true,"snapshot":true}'

  ———

  ### 2) Create an arbitrage instance (dry‑run first)

  Option A — Discord (DM the bot)

  - Create (dry‑run):

  /auto_create
    service_id: arb01
    strategies: arbitrage
    dry_run: true
    interval_seconds: 300
    max_tao_per_cycle: 0.25
    execution_mode: dry

  - Select and check status:

  /auto_select service_id: arb01
  /auto_status

  Option B — REST (curl)

  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances \
    -H 'Content-Type: application/json' \
    -d '{"service_id":"arb01",
         "config":{
           "strategies":["arbitrage"],
           "dry_run":true,
           "execution_mode":"dry",
           "interval_seconds":300,
           "max_tao_per_cycle":0.25
         }}'

  ———

  ### 3) Start and run a cycle

  - Start loop (dry‑run):

  # Discord
  /auto_start

  # or REST
  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/start

  - Trigger one cycle now (dry‑run proposal):

  # Discord
  /auto_run

  # or REST
  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/run-now

  - Inspect results:

  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/status
  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/events?limit=10
  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns

  Notes:

  - Arbitrage needs at least one staked subnet; you have staked subnets already, so proposals should appear.
  - Dry‑run returns “proposed_op” in results (no chain action).

  ———

  ### 4) See live alerts (Discord) and UI (React)

  - Discord
      - AlertsRouter posts a succinct summary when real trades occur (includes CSV/PNG links).
      - In dry‑run, you won’t get receipts alerts (no actual ops), but you can still run /auto_insight for cycle reasoning when a strategy payload exists.
  - React UI
      - Open the Services Dashboard → “Automated Trading” panel.
      - Select your instance to see status, events, and returns live (WebSocket updates).
      - Use the “Insight” button to pull the last cycle’s summary.

  ———

  ### 5) Switch to live trading with guardrails (your 0.27 TAO)

  - Recommended guardrails (for 0.27 TAO free):
      - Per‑cycle cap: max_tao_per_cycle: 0.25.
      - Total budget: budget_tao: 0.27 (prevents overspending across cycles).
      - Enable live mode and allow live ops explicitly.

  Option A — REST

  # Enable live and set budget on the same instance
  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/config \
    -H 'Content-Type: application/json' \
    -d '{"execution_mode":"live",
         "live_enabled":true,
         "wallet_name":"STSCryptoVid",
         "max_tao_per_cycle":0.25,
         "budget_tao":0.27}'

  Option B — Discord (DM)

  - Flip execution mode; for live_enabled, use REST config above or create with live_enabled initially in the React panel.

  /auto_config execution_mode: live
  /auto_status

  - Run a cycle to execute small allocation:

  /auto_run

  - Receipts alerts will appear in the alert channel with CSV/PNG links. The React panel updates immediately (WS).

  ———

  ### 6) Inspect receipts and PnL (realized/unrealized)

  - Receipts:

  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/receipts?limit=20

  - Realized/Unrealized PnL:

  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns-detailed?mode=realized
  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns-detailed?mode=unrealized

  - Exports for Discord or local review:

  # CSV
  curl -s -o arb01_pnl_realized.csv \
    "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=csv&mode=realized"

  # PNG (equity curve or bars)
  curl -s -o arb01_equity.png \
    "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=png&type=equity"
  curl -s -o arb01_pnl_bar.png \
    "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=png&type=bar"

  ———

  ### 7) Leaderboard and 24h performance

  - Leaderboard with Sharpe/DD (24h/1h):

  curl -s "http://127.0.0.1:5001/api/auto-trader/leaderboard?timeframe=24h&interval=1h"

  - Per-instance performance:

  curl -s "http://127.0.0.1:5001/api/auto-trader/instances/arb01/performance?timeframe=24h&interval=1h"

  Tip:

  - If “no_ohlc” or null metrics appear, the system tries a preset backfill automatically and retries; run again after a minute to see metrics populate.

  ———

  ### 8) “Why?” / Strategy insight

  - Discord (DM):

  /auto_insight

  - REST:

  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/insight

  - React: click “Insight” in the panel.

  Notes:

  - Insight is richer when the last cycle included a generated strategy payload (recommendations + reasoning). Arbitrage cycles are concise; if you want richer reasoning, run a “balanced”
  cycle once for a plan, then switch back to arbitrage.

  ———

  ### 9) Optional: propose an instance from natural language

  - Discord (DM):

  /auto_propose text:"run momentum with 1 TAO on paper every 10 minutes"

  - REST:

  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/propose-from-text \
    -H 'Content-Type: application/json' \
    -d '{"text":"arbitrage with 0.25 TAO per cycle, 24h run"}'

  - Then confirm with /auto_create using the proposed values.

  ———

  ### 10) Safety and tips

  - Keep dry_run true until you like the proposals. For live:
      - Require both execution_mode=live and live_enabled=true; set wallet_name.
      - Use “budget_tao” (0.27) and per‑cycle cap (0.25) to prevent overspend.
  - Arbitrage rotates toward top performers among your currently staked subnets. If you have no stakes, seed small stakes first (or use balanced once to diversify).
  - Use the React panel or Discord /auto_status frequently to monitor cycles.
  - For 24h runs, set auto_duration_hours: 24 (panel or config). The instance auto‑stops after duration.

  ———

  ### One‑liners you can copy/paste

  - Create arbitrage (dry‑run):

  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances \
    -H 'Content-Type: application/json' \
    -d '{"service_id":"arb01","config":{"strategies":["arbitrage"],"dry_run":true,"execution_mode":"dry","interval_seconds":300,"max_tao_per_cycle":0.25}}'

  - Enable live with a 0.27 TAO budget and 0.25 per‑cycle (guardrails):

  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/config \
    -H 'Content-Type: application/json' \
    -d '{"execution_mode":"live","live_enabled":true,"wallet_name":"STSCryptoVid","max_tao_per_cycle":0.25,"budget_tao":0.27,"auto_duration_hours":24}'

  - Run now (then watch Discord alerts and React panel):

  curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/run-now

  - Receipts & PnL:

  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/receipts
  curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns-detailed?mode=realized

  - Leaderboard & performance:

  curl -s "http://127.0.0.1:5001/api/auto-trader/leaderboard?timeframe=24h&interval=1h"
  curl -s "http://127.0.0.1:5001/api/auto-trader/instances/arb01/performance?timeframe=24h&interval=1h"

  ———

