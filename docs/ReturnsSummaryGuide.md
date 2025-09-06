# Returns Summary Guide

Quickly rank subnets by recent performance using local OHLC CSVs.

## REST API
- Endpoint: `GET /api/returns/summary`
- Params:
  - `scope`: `staked` (default) or `all`
  - `timeframe`: e.g., `1h`, `30m`, `4h`, `1d`
  - `res_hint`: prefer files containing this token (default `1m`)
  - `mode`: `gainers|decliners|volatility|all` (default `gainers`)
  - `top_n`: integer (default `10`)
  - `netuids`: comma‑separated list; overrides `scope`
  - `include_series`: `1` to include trend series
  - `series_points`: number of points in series (default `20`)

Example:
- `/api/returns/summary?scope=all&timeframe=1h&res_hint=1m&mode=all&top_n=10&include_series=1`

## Explorer Page
- `GET /returns` — simple HTML explorer for the API.
- Supports query prefill; runs automatically on load.

## Discord
- `/returns scope:staked|all res_hint:1m top_n:10 mode:all|gainers|decliners|volatility` — posts a card and a button to open the Returns Explorer.
- Cards show up to ~10 items per section; if there are more, a “Show More” button reveals the full list ephemerally.
- `/returns_csv scope:<...> res_hint:<...> top_n:<N> mode:<...>` — writes a CSV under `data/exports/` and sends it (size‑capped ~8 MiB).

## React UI
- Right sidebar card with quick controls and refresh.
- Full page (Returns Summary tab) with filters, tables, sparklines, and CSV export.

## Implementation Notes
- Scans `data/subnetOHLC/` for patterns: `manual_subnet_*`, `subnet_*`, `minute_subnet_*`.
- Merges all matching files per subnet (deduped by `timestamp_unix`).
- `return_pct` = (last_close / first_open − 1) × 100 over the timeframe window.
- Volatility: `stdev_pct` of close‑to‑close % changes; `range_pct` over first open.
