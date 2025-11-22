# Auto-Trader (Arbitrage) – Current State and Next Steps

This note captures where we left off and what to do next.

## Current State (Live)
- Service: `automated_trading_service`
- Mode: `live` (dry_run=false), interval `900s`
- Wallet: `STSCryptoVid` (HOTKEY `TestHotKey`) – non‑interactive staking enabled via `BTCLI_PASSWORD`
- Risk: `min_cash_reserve_pct=0`, `max_total_exposure_pct=100`
- Arbitrage:
  - `arbitrage_scope=hybrid` (union of holdings + top‑N all)
  - `arbitrage_top_n=20`
  - `sell_to_fund_enable=true` (removes from worst to fund best when free TAO is low)
  - Exposure‑aware sizing with epsilon guard (caps buy slightly under exposure slack)
- Service ID (receipts/returns): `007`

## What to Expect Overnight
- The loop runs every 15 minutes and attempts an arbitrage rotate.
- Log cues in `out.txt`:
  - `AutoTrader cycle start|end`
  - `Arb selection | best=… worst=… amount=… scope=hybrid`
  - `Sell-to-fund: removed alpha=…` (when free TAO is insufficient)
  - `Arb batch | success=… executed_add=…`
- Receipts/returns (service_id=007):
  - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/receipts | jq`
  - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/returns | jq`

## Known Constraints and Recent Fixes
- Exposure rounding at exactly 100.0% can trigger validator rejection. We added an epsilon guard and exposure‑aware sizing and adjusted buy size after sell‑to‑fund.
- Chain extrinsic fee requires a small TAO margin beyond the buy amount. If you request nearly all free TAO, you may see `NotEnoughBalanceToStake`.

## Immediate Next Steps (Tomorrow)
1) Fee headroom (now built-in)
   - New setting: `AUTO_TRADER_FEE_BUFFER_TAO` (default `0.0`) subtracts a small buffer from each buy to avoid 100% exposure and fee margin issues.
   - Recommended start: `AUTO_TRADER_FEE_BUFFER_TAO=0.00002`.
   - You can hot‑apply via API without restart:
     - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/config -H 'Content-Type: application/json' -d '{"fee_buffer_tao":0.00002}' | jq`
   - Or adjust per‑cycle amount: `max_tao_per_cycle=0.145`.

2) Confirm hybrid scope + sell‑to‑fund
   - Verify with a manual cycle:
     - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/run-now | jq`
   - Check for `executed_remove` (sell‑to‑fund) and `executed_add` in the result and in receipts.

3) UI toggles (optional, next task)
   - Add controls in React Services → AutoTrader for:
     - `arbitrage_scope` (portfolio|all|hybrid)
     - `arbitrage_top_n`
     - `sell_to_fund_enable`, `sell_to_fund_max_frac`, `sell_to_fund_min_alpha`
     - `max_tao_per_cycle` (with a “test amount” helper)
     - `fee_buffer_tao` (small fee + exposure headroom)

4) Instance‑config route polish (optional)
   - Patch the `?storage=instance` call path to pass kwargs to `update_config` so hot‑apply works without restart.

5) Gradually increase size
   - Once a few successful cycles land (receipts present), increase `max_tao_per_cycle` incrementally while staying within exposure and fee margins.

## Useful Commands
- Start/Stop/Run‑Now
  - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/start | jq`
  - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/stop | jq`
  - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/run-now | jq`
- Status
  - `curl -s http://127.0.0.1:5001/api/services/automated_trading_service/status | jq`
- Receipts/Returns (service_id=007)
  - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/receipts | jq`
  - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/returns | jq`
- Risk Config
  - Get:  `curl -s http://127.0.0.1:5001/api/risk/config | jq`
  - Set:  `curl -s -X POST http://127.0.0.1:5001/api/risk/config -H 'Content-Type: application/json' -d '{"new_config":{"min_cash_reserve_pct":0,"max_total_exposure_pct":100}}' | jq`

## Troubleshooting
- `cycle_locked`: wait 2–3s or do `stop → run-now → start`.
- `NotEnoughBalanceToStake`: reduce `max_tao_per_cycle` slightly (e.g., 0.145) to leave fee headroom.
- Check btcli stderr: `tail -n 200 logs/stake_exec.log` (shows exact on‑chain error text).
 - New tolerances: risk validator now uses tiny tolerances to avoid floating point edge cases at exactly 100% exposure (`RISK_EXPOSURE_TOL_PCT`, default `0.0001`) and cash (`RISK_CASH_TOL_TAO`, default `0.000001`).

### If overnight produced no receipts (cycles=0)
1) Verify service status
   - `curl -s http://127.0.0.1:5001/api/services/automated_trading_service/status | jq`
   - If `running: true` but `cycles: 0` and `last_cycle: null`, the loop may not have ticked yet or a lock was held.

2) Force a clean manual cycle
   - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/stop | jq`
   - `sleep 3`
   - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/run-now | jq`
   - `curl -s -X POST http://127.0.0.1:5001/api/services/automated_trading_service/start | jq`
   - If you see `cycle_locked`, wait 2–3s and retry the run‑now.

3) Confirm background loop cadence
   - Ensure `.env` has `ENABLE_AUTOMATED_TRADER_SERVICE=1` and a numeric `AUTO_TRADER_ARBITRAGE_TOP_N` (e.g., 20).
   - Restart backend to load `.env`: `APP_ENV=development ./start_backend.sh > out.txt 2>&1`.
   - Within 15m, `status` should show `cycles ≥ 1` and `last_cycle` timestamp.

4) Verify service_id alignment
   - Receipts/returns use `AUTO_TRADER_SERVICE_ID` (e.g., `007`). Query the same ID:
     - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/receipts | jq`
     - `curl -s http://127.0.0.1:5001/api/auto-trader/instances/007/returns | jq`

5) Keep test trades small
   - Near 100% exposure, set a smaller `max_tao_per_cycle` (e.g., 0.02–0.03) to confirm rotation, then scale up.

---
If you want me to implement the fee buffer setting and the React UI controls next, I can do that first thing.
