# data_loader.py
from __future__ import annotations

from pathlib import Path
import os
from typing import Iterable, Sequence
import time

import pandas as pd
from logs.logger import log_file_discovery, log_data_combination
from config.logging_config import get_logger
data_loader_logger = get_logger("data_loader", extra={"service":"data"})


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
    start_time = time.time()
    p = Path(path)
    
    data_loader_logger.debug(f"Loading CSV: {p}")
    
    if not p.exists():
        data_loader_logger.error(f"CSV file not found: {p}")
        raise FileNotFoundError(f"CSV not found: {p}")

    try:
        df = pd.read_csv(p, parse_dates=parse_date_cols or [], **read_csv_kwargs)
        if index_col and index_col in df.columns:
            df.set_index(index_col, inplace=True)
        
        load_time = time.time() - start_time
        data_loader_logger.info(f"Successfully loaded CSV: {p.name} ({len(df)} rows, {len(df.columns)} columns) in {load_time:.2f}s")
        return df
        
    except Exception as e:
        data_loader_logger.error(f"Failed to load CSV {p}: {str(e)}")
        raise


# -----------------------------
# Subnet: Pool history (per subnet / many subnets)
# -----------------------------
def get_subnet_history_df(
    subnet: int,
    base_dir: str | Path = "data",
    subdir: str = "subnetPoolHistPaged",
    filename: str | None = None,
) -> pd.DataFrame:
    """
    Load pool history for a single subnet.
    If filename not provided, searches for files matching pattern 'subnet_{id}_pool_history_*.csv'.
    """
    data_loader_logger.info(f"Loading subnet {subnet} history data")
    
    if filename:
        file = filename
        data_loader_logger.debug(f"Using specified filename: {filename}")
    else:
        # Find the most recent file for this subnet
        folder = Path(base_dir) / subdir
        pattern = f"subnet_{subnet}_pool_history_*.csv"
        matching_files = list(folder.glob(pattern))
        
        data_loader_logger.debug(f"Searching for pattern '{pattern}' in {folder}")
        data_loader_logger.debug(f"Found {len(matching_files)} matching files")
        
        if not matching_files:
            data_loader_logger.error(f"No history file found for subnet {subnet} in {folder}")
            raise FileNotFoundError(f"No history file found for subnet {subnet} in {folder}")
        
        # Use the most recent file (sorted by name, which includes timestamp)
        file = sorted(matching_files)[-1].name
        data_loader_logger.info(f"Selected file: {file} for subnet {subnet}")
    
    path = Path(base_dir) / subdir / file
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


def get_all_subnet_histories(
    subnets: Sequence[int],
    base_dir: str | Path = "data",
    subdir: str = "subnetPoolHistPaged",
) -> pd.DataFrame:
    """
    Load and concat pool history for multiple subnets.
    Adds a 'subnet_id' column for clarity.
    """
    start_time = time.time()
    data_loader_logger.info(f"Loading history data for {len(subnets)} subnets: {list(subnets)}")
    
    dfs: list[pd.DataFrame] = []
    source_files = []
    
    for s in subnets:
        try:
            df = get_subnet_history_df(s, base_dir=base_dir, subdir=subdir).copy()
            df["subnet_id"] = s
            dfs.append(df)
            
            # Track source file for logging
            folder = Path(base_dir) / subdir
            pattern = f"subnet_{s}_pool_history_*.csv"
            matching_files = list(folder.glob(pattern))
            if matching_files:
                source_files.append(sorted(matching_files)[-1].name)
                
        except Exception as e:
            data_loader_logger.warning(f"Failed to load subnet {s}: {str(e)}")
    
    if not dfs:
        data_loader_logger.error("No subnet data could be loaded")
        return pd.DataFrame()
    
    combined_df = pd.concat(dfs, ignore_index=False)
    load_time = time.time() - start_time
    
    log_data_combination(
        operation="get_all_subnet_histories",
        subnet_ids=list(subnets),
        output_file="memory_dataframe",
        rows_combined=len(combined_df),
        source_files=source_files,
        success=True
    )
    
    data_loader_logger.info(f"Combined {len(dfs)} subnet histories ({len(combined_df)} total rows) in {load_time:.2f}s")
    return combined_df


# -----------------------------
# Subnet: OHLC (per subnet / many subnets)
# -----------------------------
def get_subnet_ohlc_df(
    subnet: int,
    base_dir: str | Path = "data",
    subdir: str = "subnetOHLC",
    filename: str | None = None,
    *,
    prefer_db: bool = True,
    interval: str = "1m",
    start_unix: int | None = None,
    end_unix: int | None = None,
) -> pd.DataFrame:
    """
    Load OHLC candles for a single subnet.

    Prefers structured OHLC database when available (tables: ohlc_1m/5m/15m/1h/1d).
    Falls back to CSV: default filename pattern 'subnet{subnet}_ohlc.csv' under data/subnetOHLC.
    """
    if prefer_db:
        try:
            from tools.tools_ohlc_db import ohlc_query
            # Choose DB path: shared generic if set, else market_data default
            try:
                from tools.config_utils import load_cfg, get_str
                _cfg = load_cfg()
                db_path = get_str(_cfg, "database.generic_db_path", env_name="GENERIC_DB_PATH", default="data/market_data.db")
            except Exception:
                db_path = (os.getenv("GENERIC_DB_PATH") or "data/market_data.db")
            res = ohlc_query.invoke({
                "db_path": db_path,
                "interval": interval,
                "netuids": [int(subnet)],
                "start_unix": start_unix,
                "end_unix": end_unix,
                "limit": 100000,
            }) if hasattr(ohlc_query, 'invoke') else ohlc_query(db_path, interval, [int(subnet)], start_unix, end_unix, 100000)
            if res.get("success"):
                rows = [r for r in (res.get("rows") or []) if int(r.get("netuid", -1)) == int(subnet)]
                if rows:
                    df = pd.DataFrame(rows)
                    # Normalize to timestamp_iso index for compatibility
                    if "timestamp_unix" in df.columns:
                        df["timestamp_iso"] = pd.to_datetime(df["timestamp_unix"], unit="s", utc=True)
                        df.set_index("timestamp_iso", inplace=True)
                    return df
        except Exception:
            pass

    file = filename or f"subnet{subnet}_ohlc.csv"
    path = Path(base_dir) / subdir / file
    return load_csv(path, parse_date_cols=["timestamp_iso"], index_col="timestamp_iso")


def get_all_subnet_ohlc(
    subnets: Sequence[int],
    base_dir: str | Path = "data",
    subdir: str = "subnetOHLC",
    *,
    prefer_db: bool = True,
    interval: str = "1m",
    start_unix: int | None = None,
    end_unix: int | None = None,
) -> pd.DataFrame:
    """
    Load and concat OHLC for multiple subnets.
    Adds a 'subnet_id' column for clarity. Prefers structured DB.
    """
    dfs: list[pd.DataFrame] = []
    for s in subnets:
        df = get_subnet_ohlc_df(s, base_dir=base_dir, subdir=subdir, prefer_db=prefer_db, interval=interval, start_unix=start_unix, end_unix=end_unix).copy()
        if df.empty:
            continue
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
    subdir: str = "subnetPoolHistPaged",
) -> list[int]:
    """
    Discover subnet IDs that have a history CSV in data/subnetPoolHistPaged.
    Handles files like 'subnet_82_pool_history_20240903_1404.csv'.
    """
    folder = Path(base_dir) / subdir
    data_loader_logger.debug(f"Scanning directory: {folder}")
    
    if not folder.exists():
        data_loader_logger.warning(f"Directory does not exist: {folder}")
        return []
    
    out: list[int] = []
    files_found = []
    
    for p in folder.glob("subnet_*_pool_history_*.csv"):
        files_found.append(p.name)
        try:
            # Extract subnet ID from filename like 'subnet_82_pool_history_20240903_1404.csv'
            parts = p.stem.split('_')
            if len(parts) >= 2 and parts[0] == 'subnet':
                subnet_id = int(parts[1])
                out.append(subnet_id)
        except (ValueError, IndexError):
            data_loader_logger.warning(f"Could not parse subnet ID from filename: {p.name}")
    
    unique_subnets = sorted(list(set(out)))
    log_file_discovery(
        directory=str(folder),
        files_found=files_found,
        subnet_ids=unique_subnets,
        operation="list_available_subnet_history_files"
    )
    
    return unique_subnets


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
