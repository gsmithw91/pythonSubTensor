"""
Entry points for ad-hoc runs. Kept minimal.

Available modules:
- taoTools: fetch_TAO_history_to_csv, fetch_TAO_ohlc_to_csv
- subnetTools: write_subnets_live_snapshot, fetch_subnet_pool_history_paged_to_csv, fetch_subnet_ohlc_windowed_to_csv
- stakeTools: interactive and JSON-returning wrappers around btcli
"""

from taoTools import fetch_TAO_history_to_csv, fetch_TAO_ohlc_to_csv
from subnetTools import (
    write_subnets_live_snapshot,
    fetch_subnet_pool_history_paged_to_csv,
    fetch_subnet_ohlc_windowed_to_csv,
)

# No top-level execution here.


