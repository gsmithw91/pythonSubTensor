from pathlib import Path
from tools.tools_strategy import load_analysis_summary

def test_load_analysis_summary_parses_metrics(tmp_path: Path):
    # Arrange: create a simple markdown summary with metrics
    md = tmp_path / "analysis_summary_20250101_120000.md"
    md.write_text(
        """
        # Analysis Summary
        
        ### Performance
        - Sharpe: 1.23
        - Max Drawdown: -12.5
        
        ### Liquidity
        - Avg Volume: 12345
        """.strip()
    )

    # Act
    res = load_analysis_summary(str(md))

    # Assert
    assert isinstance(res, dict)
    assert res.get("success") is True
    insights = res.get("insights") or {}
    assert insights.get("file_path") == str(md)
    # Basic structure checks
    assert "key_metrics" in insights
    assert "charts_available" in insights
    # Metrics parsed
    km = insights.get("key_metrics") or {}
    assert "Performance" in km
    assert "Liquidity" in km
