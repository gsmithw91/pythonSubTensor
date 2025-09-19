# Automated Arbitrage: Quick Start

This guide shows how to run an automated “arbitrage” instance end‑to‑end, see live alerts, and safely move from dry‑run to real trades. Assumes the backend is running via `./start_backend.sh > out.txt` and the Discord bot is online.

- Strategy behavior
  - Arbitrage rotates a small TAO amount toward recent outperformers among your currently staked subnets.
  - In dry‑run it proposes; in live it executes small top‑ups (per‑cycle cap + budget guardrails).

- Your example budget
  - You mentioned ~0.27 TAO free. Recommended guards:
    - `max_tao_per_cycle: 0.25`
    - `budget_tao: 0.27`

## 1) Warm data (optional but recommended)

- Trigger an OHLC minute cycle (best‑effort):
```
curl -s -X POST http://127.0.0.1:5001/api/services/ohlc_minute_service/run-now
```

- Backfill a 24h, 1h‑resolution window (helps metrics/leaderboard):
```
curl -s -X POST http://127.0.0.1:5001/api/services/ohlc/backfill \
  -H 'Content-Type: application/json' \
  -d '{"hours_from_end":24,"res":"1h","merge_to_db":true,"snapshot":true}'
```

## 2) Create an arbitrage instance (dry‑run)

Discord (DM the bot):
```
/auto_create \
  service_id: arb01 \
  strategies: arbitrage \
  dry_run: true \
  interval_seconds: 300 \
  max_tao_per_cycle: 0.25 \
  execution_mode: dry

/auto_select service_id: arb01
/auto_status
```

REST (curl):
```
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
```

## 3) Start and run a cycle

Discord:
```
/auto_start
/auto_run
```

REST:
```
curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/start
curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/run-now
```

Check:
```
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/status
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/events?limit=10
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns
```

## 4) Live alerts (Discord) and UI (React)

- Discord: Alerts appear when real trades execute (live mode), including CSV/PNG links.
- React: Services Dashboard → Automated Trading panel. Select your instance to see status, events, returns; “Insight” shows per‑cycle reasoning.

## 5) Switch to live with 0.27 TAO budget and 0.25 per‑cycle cap

REST:
```
curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/arb01/config \
  -H 'Content-Type: application/json' \
  -d '{"execution_mode":"live",
       "live_enabled":true,
       "wallet_name":"<YOUR_WALLET_NAME>",
       "max_tao_per_cycle":0.25,
       "budget_tao":0.27,
       "auto_duration_hours":24}'
```

Discord:
```
/auto_config execution_mode: live
/auto_status
/auto_run  # executes a small live rotation if feasible
```

## 6) Receipts & PnL

```
# Receipts
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/receipts?limit=20

# Detailed PnL
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns-detailed?mode=realized
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns-detailed?mode=unrealized

# Exports
curl -s -o arb01_pnl_realized.csv \
  "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=csv&mode=realized"

curl -s -o arb01_equity.png \
  "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=png&type=equity"

curl -s -o arb01_pnl_bar.png \
  "http://127.0.0.1:5001/api/auto-trader/instances/arb01/returns/export?format=png&type=bar"
```

## 7) Leaderboard & Performance (Sharpe/DD)

```
curl -s "http://127.0.0.1:5001/api/auto-trader/leaderboard?timeframe=24h&interval=1h"
curl -s "http://127.0.0.1:5001/api/auto-trader/instances/arb01/performance?timeframe=24h&interval=1h"
```

If metrics show as missing or `no_ohlc`, the system will attempt a backfill automatically; retry after a minute.

## 8) “Why?” Reasoning

Discord:
```
/auto_insight
```
REST:
```
curl -s http://127.0.0.1:5001/api/auto-trader/instances/arb01/insight
```
React: click “Insight” in the panel.

## 9) Natural language → proposal

Discord:
```
/auto_propose text:"arbitrage with 0.25 TAO per cycle, 24h"
```
REST:
```
curl -s -X POST http://127.0.0.1:5001/api/auto-trader/instances/propose-from-text \
  -H 'Content-Type: application/json' \
  -d '{"text":"arbitrage with 0.25 TAO per cycle, 24h run"}'
```
Then confirm `/auto_create` with the proposed values.

## 10) Safety

- Keep `dry_run: true` until comfortable.
- Live requires both `execution_mode: live` and `live_enabled: true` (plus `wallet_name`).
- Use `max_tao_per_cycle` and `budget_tao` to prevent overspend.
