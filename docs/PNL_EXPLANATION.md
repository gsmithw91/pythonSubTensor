# Realized vs. Unrealized PnL (TAO)

This system tracks per-action receipts to compute realized and unrealized profit and loss (PnL) in TAO terms.

- Receipt: A single buy or sell action for a specific subnet (`netuid`) with amount (TAO) and the close price at the action time (from the OHLC DB).
- Fees/Slippage: We apply basis-point inputs (`fee_bps`, `slippage_bps`) to adjust effective entry/exit levels for more realistic accounting.

Definitions
- Realized PnL: Profits or losses from completed round trips. We match sells against prior buys using FIFO. For each matched quantity `q`, realized PnL adds `q * (sell_price_adj - buy_price_adj)`.
- Unrealized PnL: Mark-to-market of open positions (buys that have not yet been fully sold). For each remaining lot `q` at adjusted buy price, we use the latest OHLC close to compute `q * (latest_close - buy_price_adj)`.

Notes
- Prices: The manager queries the latest close from `subnet_ohlc_minute` for marking and receipts.
- Dry-run: Receipts are still recorded using the latest price at event time for visibility/testing.
- Live vs. Paper: Mode is captured per receipt; PnL sums in TAO across modes unless filtered.
- Approximations: This PnL model assumes a linear TAO price per subnet for stake allocations. It is suitable for relative comparison and strategy iteration.

API
- GET `/api/auto-trader/instances/<id>/returns-detailed?mode=realized|unrealized`
- GET `/api/auto-trader/instances/<id>/receipts?limit=100`
- GET `/api/auto-trader/leaderboard` (expanded later to include PnL metrics)

Export (planned)
- CSV: Tabular receipts and PnL summary for a period.
- PNG: Quick chart (e.g., PnL by subnet) suitable for Discord attachments.

Next Steps
- Expand to include Sharpe/Drawdown using OHLC series and allocation weights over time.
- Add filters by mode (live/paper) and timeframe (e.g., 24h, 7d).
- Attach receipt alerts to Discord and surface in the React panel.
