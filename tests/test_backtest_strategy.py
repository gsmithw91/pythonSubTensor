import csv
from datetime import datetime, timedelta
from pathlib import Path

from tools.tools_strategy_enhanced import backtest_strategy


def _write_test_csv(path: Path, rows: int = 100, start_price: float = 1.0, drift: float = 0.001):
    path.parent.mkdir(parents=True, exist_ok=True)
    t0 = datetime(2024, 1, 1)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "price_tao_per_alpha"])  # minimal columns
        price = start_price
        for i in range(rows):
            ts = (t0 + timedelta(minutes=i)).isoformat()
            price *= (1.0 + drift)  # upward drift
            w.writerow([ts, price])


def test_backtest_strategy_with_sample_csv(tmp_path: Path):
    csv_file = tmp_path / "prices.csv"
    _write_test_csv(csv_file, rows=60, start_price=1.0, drift=0.002)

    strategy = {
        "strategy_id": "test_arbitrage_like",
        "strategy_type": "momentum",  # backtester recognizes momentum/contrarian
        "recommendations": [],
    }

    # Support both LangChain-wrapped tool and direct function
    if hasattr(backtest_strategy, 'invoke'):
        res = backtest_strategy.invoke({
            'strategy': strategy,
            'historical_data': str(csv_file),
            'start_date': None,
            'end_date': None,
            'initial_capital': 1000.0,
        })
    else:
        res = backtest_strategy(strategy=strategy, historical_data=str(csv_file), start_date=None, end_date=None, initial_capital=1000.0)
    assert res.get("success") is True
    back = res.get("backtest") or {}
    perf = back.get("performance") or {}
    assert "total_return" in perf
    assert back.get("total_trades") is not None
