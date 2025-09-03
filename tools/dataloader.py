# data_loader.py
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import pandas as pd


# -----------------------------
# Core CSV loader
# -----------------------------
def load_csv(
    path: str | Path,
    parse_date_cols: list[str] | None = None,
    index_col: str | None = None,
    **read_csv_kwargs,
) -> pd.DataFrame:
    """
    Generic CSV loader with optional date parsing and index setting.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"CSV not found: {p}")

    df = pd.read_csv(p, parse_dates=parse_date_cols or [], **read_csv_kwargs)
    if index_col and index_col in df.columns:
        df.set_index(index_col, inplace=True)
    return df


# -----------------------------
# Subnet: Pool history (per subnet / many subnets)
# -----------------------------
def get_subnet_history_df(
    subnet: int,
    base_dir: str | Path = "data",
    subdir: str = "subnetPoolHist",
    filename: str | None = None,
) -> pd.DataFrame:
    """
    Load pool history for a single subnet.
    """
    file = filename or f"{subnet}.csv"
    path = Path(base_dir) / subdir / file
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


def get_all_subnet_histories(
    subnets: Sequence[int],
    base_dir: str | Path = "data",
    subdir: str = "subnetPoolHist",
) -> pd.DataFrame:
    """
    Load and concat pool history for multiple subnets.
    Adds a 'subnet_id' column for clarity.
    """
    dfs: list[pd.DataFrame] = []
    for s in subnets:
        df = get_subnet_history_df(s, base_dir=base_dir, subdir=subdir).copy()
        df["subnet_id"] = s
        dfs.append(df)
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs).sort_index()


# -----------------------------
# Subnet: OHLC (per subnet / many subnets)
# -----------------------------
def get_subnet_ohlc_df(
    subnet: int,
    base_dir: str | Path = "data",
    subdir: str = "subnetOHLC",
    filename: str | None = None,
) -> pd.DataFrame:
    """
    Load OHLC candles for a single subnet.
    Default filename pattern produced by your fetcher: 'subnet{subnet}_ohlc.csv'
    """
    file = filename or f"subnet{subnet}_ohlc.csv"
    path = Path(base_dir) / subdir / file
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


def get_all_subnet_ohlc(
    subnets: Sequence[int],
    base_dir: str | Path = "data",
    subdir: str = "subnetOHLC",
) -> pd.DataFrame:
    """
    Load and concat OHLC for multiple subnets.
    Adds a 'subnet_id' column for clarity.
    """
    dfs: list[pd.DataFrame] = []
    for s in subnets:
        df = get_subnet_ohlc_df(s, base_dir=base_dir, subdir=subdir).copy()
        df["subnet_id"] = s
        dfs.append(df)
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs).sort_index()


# -----------------------------
# Subnet: Current snapshot
# -----------------------------
def get_all_subnets_current(
    base_dir: str | Path = "data",
    subdir: str = "subnetsCurrent",
    filename: str = "all_subnet_current.csv",
) -> pd.DataFrame:
    """
    Load the latest snapshot across all subnets.
    """
    path = Path(base_dir) / subdir / filename
    # No guaranteed timestamp column in every build; adjust if needed
    return load_csv(
        path,
        parse_date_cols=(
            ["timestamp_iso"]
            if "timestamp_iso" in pd.read_csv(path, nrows=0).columns
            else []
        ),
    )


# -----------------------------
# TAO: History + OHLC
# -----------------------------
def get_tao_history_df(
    filename: str = "tao_history.csv",
    base_dir: str | Path = "data",
    subdir: str = "taoHistory",
) -> pd.DataFrame:
    """
    Load TAO history (price + stats) written by your taoTools fetcher.
    """
    path = Path(base_dir) / subdir / filename
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


def get_tao_ohlc_df(
    filename: str,
    base_dir: str | Path = "data",
    subdir: str = "taoOHLC",
) -> pd.DataFrame:
    """
    Load TAO OHLC file (e.g., 'tao_1h_7d.csv' or 'tao_OHLC_daily30d.csv').
    """
    path = Path(base_dir) / subdir / filename
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


# -----------------------------
# Convenience utilities
# -----------------------------
def list_available_subnet_history_files(
    base_dir: str | Path = "data",
    subdir: str = "subnetPoolHist",
) -> list[int]:
    """
    Discover subnet IDs that have a history CSV in data/subnetPoolHist.
    """
    folder = Path(base_dir) / subdir
    if not folder.exists():
        return []
    out: list[int] = []
    for p in folder.glob("*.csv"):
        try:
            out.append(int(p.stem))
        except ValueError:
            pass
    return sorted(out)


def list_available_subnet_ohlc_files(
    base_dir: str | Path = "data",
    subdir: str = "subnetOHLC",
) -> list[int]:
    """
    Discover subnet IDs that have an OHLC CSV in data/subnetOHLC (pattern 'subnet{ID}_ohlc.csv').
    """
    folder = Path(base_dir) / subdir
    if not folder.exists():
        return []
    out: list[int] = []
    for p in folder.glob("subnet*_ohlc.csv"):
        stem = p.stem  # e.g., 'subnet77_ohlc'
        try:
            sid = int(stem.replace("subnet", "").replace("_ohlc", ""))
            out.append(sid)
        except ValueError:
            pass
    return sorted(out)


# -----------------------------
# Quick self-test
# -----------------------------
if __name__ == "__main__":
    # Example usage (adjust files to what you have on disk)
    try:
        df1 = get_subnet_history_df(1)
        print("Subnet 1 history:", df1.shape, df1.index.min(), "→", df1.index.max())
    except FileNotFoundError as e:
        print(e)

    try:
        tao_hist = get_tao_history_df()
        print(
            "TAO history:",
            tao_hist.shape,
            tao_hist.index.min(),
            "→",
            tao_hist.index.max(),
        )
    except FileNotFoundError as e:
        print(e)
