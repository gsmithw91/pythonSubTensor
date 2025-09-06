# Services Guide

## OHLCMinuteService
- Periodically collects minute OHLC and optionally merges into DB.
- Env: `OHLC_SERVICE_INTERVAL_SECONDS`, `OHLC_SERVICE_HOURS_FROM_END`, `OHLC_SERVICE_RES`.
- REST: `/api/services/ohlc-minute/status`, `/api/services/ohlc-minute/run-now`.
- Discord: `/services` shows status; `/services_ohlc_run_now` triggers a run (admin-only).

## PriceAlertService (live portfolio price updates)

Purpose: Post concise, periodic price updates for subnets in your portfolio to Discord. No CSV writes.

Enable via `.env`:
- `ENABLE_PRICE_ALERT_SERVICE=1`
- `PRICE_ALERT_INTERVAL_SECONDS=900` (default 15m)
- `PRICE_ALERT_MIN_CHANGE_PCT=0` (optional filter)
- `DISCORD_ALERT_CHANNEL_ID=<channel_id>` (optional; else uses bot default)

REST:
- `GET /api/services/price-alert/status` — service status
- `POST /api/services/price-alert/run-now` — trigger cycle on demand
Discord:
- `/alerts` — status card
- `/alerts_run_now` — admin-only manual run

Notes:
- Derives netuids from `get_portfolio_status()`
- Fetches live prices via `fetch_subnets_live()`
- Persists last seen prices to `data/servicesnapshots/price_alert_state.json`
- Posts a consolidated message like:
  - `📈 Portfolio Price Update (live)`
  - `  83: 0.535642 TAO/α (+0.42%)`
  - `  62: 0.703483 TAO/α (-0.05%)`

## AllSubnetsAlertService (hourly all-subnet summary)

Purpose: Hourly summary across all live subnets with top gainers/decliners/most-volatile.

Enable via `.env`:
- `ENABLE_ALL_SUBNET_ALERT_SERVICE=1`
- `ALL_SUBNET_ALERT_INTERVAL_SECONDS=3600` (default 1h)
- `ALL_SUBNET_ALERT_TOP_N=10`
- `DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID=<channel_id>` (optional)

REST:
- `GET /api/services/all-subnet-alert/status`
- `POST /api/services/all-subnet-alert/run-now`
Discord:
- `/alerts` — shows All-Subnets service status
- `/alerts_run_now` — triggers a run (admin-only)

Notes:
- Discovers netuids via live snapshot; computes returns via quick_returns_summary when CSV data is available
- Prefer processed datasets under `data/analysis_ready` (with fallbacks to `data/combined` where applicable)
- Falls back to live price ranking if returns are unavailable
- Posts rich embeds with Returns Explorer link; CSV exports saved under `data/exports/`
