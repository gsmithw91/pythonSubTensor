#!/usr/bin/env python3
import os
import pandas as pd
import time
from logs.logger import log_data_combination
from config.logging_config import get_logger
data_loader_logger = get_logger("data_loader", extra={"service":"data"})

def combine_subnet_hist(folder="subnetPoolHist", output="all_subnets_hist.csv"):
    """Combine all subnetPoolHist/*.csv into one file."""
    start_time = time.time()
    base_dir = os.path.dirname(__file__)  # points to ./data
    hist_dir = os.path.join(base_dir, folder)
    out_path = os.path.join(base_dir, output)

    data_loader_logger.info(f"Starting subnet history combination from {hist_dir}")
    
    dfs = []
    source_files = []
    subnet_ids = []
    
    try:
        for fname in os.listdir(hist_dir):
            if fname.endswith(".csv"):
                path = os.path.join(hist_dir, fname)
                data_loader_logger.debug(f"Loading file: {fname}")
                df = pd.read_csv(path)
                subnet_name = fname.replace(".csv", "")
                df["subnet"] = subnet_name
                dfs.append(df)
                source_files.append(fname)
                
                # Try to extract subnet ID for logging
                try:
                    if subnet_name.isdigit():
                        subnet_ids.append(int(subnet_name))
                    elif subnet_name.startswith("subnet_"):
                        parts = subnet_name.split("_")
                        if len(parts) >= 2 and parts[1].isdigit():
                            subnet_ids.append(int(parts[1]))
                except (ValueError, IndexError):
                    pass

        if not dfs:
            data_loader_logger.warning("No subnet CSVs found in directory")
            print("No subnet CSVs found.")
            return 0

        combined = pd.concat(dfs, ignore_index=True)
        combined.to_csv(out_path, index=False)
        
        duration = time.time() - start_time
        
        log_data_combination(
            operation="combine_subnet_hist",
            subnet_ids=subnet_ids,
            output_file=out_path,
            rows_combined=len(combined),
            source_files=source_files,
            success=True
        )
        
        data_loader_logger.info(f"Successfully combined {len(source_files)} files ({len(combined)} rows) to {out_path} in {duration:.2f}s")
        print(f"Wrote {len(combined)} rows to {out_path}")
        return len(combined)
        
    except Exception as e:
        data_loader_logger.error(f"Failed to combine subnet history: {str(e)}")
        log_data_combination(
            operation="combine_subnet_hist",
            subnet_ids=subnet_ids,
            output_file=out_path,
            rows_combined=0,
            source_files=source_files,
            success=False,
            error=str(e)
        )
        raise

if __name__ == "__main__":
    combine_subnet_hist()
