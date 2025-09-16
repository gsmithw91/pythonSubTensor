import os
import pandas as pd
from pathlib import Path

def test_correlation_and_timeseries_sanity(tmp_path):
    # Create small synthetic dataset
    df = pd.DataFrame({
        'ts': pd.date_range('2024-01-01', periods=20, freq='H'),
        'x': list(range(20)),
        'y': [v * 2 for v in range(20)],
        'z': [(-1)**v * v for v in range(20)],
    })
    csv_path = tmp_path / 'synthetic.csv'
    df.to_csv(csv_path, index=False)

    from tools.tools_analysis import correlation_analysis, time_series_analysis

    # Correlation should find strong correlation between x and y
    corr = correlation_analysis.invoke({
        'file_path': str(csv_path),
        'method': 'pearson',
        'min_correlation': 0.9,
        'save_heatmap': False,
    })
    assert corr['success'] is True
    assert any(c['variable1'] in ('x','y') and c['variable2'] in ('x','y') for c in corr.get('strong_correlations', []))

    # Time series analysis should produce a summary and optionally a plot path
    tsa = time_series_analysis.invoke({
        'file_path': str(csv_path),
        'value_columns': ['x','y'],
        'window': 3,
        'save_plot': False,
    })
    assert tsa['success'] is True
    assert 'primary_summary' in tsa and tsa['primary_summary'].get('column') in ('x','y')

