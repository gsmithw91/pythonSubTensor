import time
from pathlib import Path

from tools.tools_returns_quick import quick_returns_summary


def test_quick_returns_summary_with_csv(tmp_path, monkeypatch):
    # Arrange: create expected data directory and a sample CSV for one subnet
    data_dir = tmp_path / "data" / "subnetOHLC"
    data_dir.mkdir(parents=True, exist_ok=True)

    now = int(time.time())
    csv_path = data_dir / "manual_subnet_83_ohlc_sample.csv"
    # Two recent rows within 1h window: price up from 10 to 11 (+10%)
    csv_path.write_text(
        "timestamp_unix,open,high,low,close\n"
        f"{now - 120},10,10.5,9.8,10\n"
        f"{now - 60},10.5,11.2,10.4,11\n"
    )

    # Use tmp as CWD so tools read from tmp_path/data/subnetOHLC
    monkeypatch.chdir(tmp_path)

    # Act
    res = quick_returns_summary.invoke({
        "netuids": [83],
        "timeframe": "1h",
        "res_hint": "1m",
        "top_n": 5,
        "combine_all_matching": True,
        "mode": "gainers",
        "include_series": False,
    }) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(
        netuids=[83], timeframe="1h", res_hint="1m", top_n=5,
        combine_all_matching=True, mode="gainers", include_series=False
    )

    # Assert
    assert isinstance(res, dict)
    assert res.get("success") is True
    rows = res.get("rows") or []
    assert len(rows) >= 1
    # Find our subnet 83 entry
    row83 = next((r for r in rows if int(r.get("netuid", -1)) == 83), None)
    assert row83 is not None
    # Should have computed return percentage
    assert "return_pct" in row83
