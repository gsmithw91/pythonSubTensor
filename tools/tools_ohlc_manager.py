"""
OHLC Data Management Tools
Advanced tools for managing, cleaning, and combining OHLC data files with natural language interface.
"""

import os
import pandas as pd
import numpy as np
import glob
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from langchain_core.tools import tool
from pathlib import Path
import re
import shutil
from config.logging_config import get_logger
ohlc_logger = get_logger("ohlc_manager_tools", extra={"service":"ohlc"})

# Base data directory
BASE_DATA_DIR = "data/subnetOHLC"

@tool
def analyze_ohlc_folder_status() -> Dict[str, Any]:
    """
    Analyze the current status of the OHLC data folder.
    Returns comprehensive statistics about files, sizes, and patterns.
    """
    try:
        if not os.path.exists(BASE_DATA_DIR):
            os.makedirs(BASE_DATA_DIR, exist_ok=True)
            return {"status": "created_empty_directory"}
        
        all_files = glob.glob(f"{BASE_DATA_DIR}/*.csv")
        
        stats = {
            "total_files": len(all_files),
            "empty_files": 0,
            "non_empty_files": 0,
            "row_empty_files": 0,  # header-only or zero-row CSVs
            "files_with_rows": 0,
            "total_size_bytes": 0,
            "file_patterns": {},
            "subnet_counts": {},
            "timeframe_counts": {},
            "date_range": {},
        }
        
        for file_path in all_files:
            file_size = os.path.getsize(file_path)
            stats["total_size_bytes"] += file_size
            
            if file_size == 0:
                stats["empty_files"] += 1
            else:
                stats["non_empty_files"] += 1

            # Detect header-only (zero-row) CSVs
            is_row_empty = False
            try:
                # Read a tiny sample to determine if there are any rows
                df_head = pd.read_csv(file_path, nrows=1)
                if df_head.empty:
                    is_row_empty = True
            except Exception:
                # On read error, don't classify as row-empty; skip
                is_row_empty = False
            if is_row_empty:
                stats["row_empty_files"] += 1
            else:
                stats["files_with_rows"] += 1
            
            # Analyze filename patterns
            filename = os.path.basename(file_path)
            
            # Extract subnet number
            subnet_match = re.search(r'subnet_(\d+)', filename)
            if subnet_match:
                subnet_num = subnet_match.group(1)
                stats["subnet_counts"][subnet_num] = stats["subnet_counts"].get(subnet_num, 0) + 1
            
            # Extract timeframe
            if '1m_1h' in filename:
                stats["timeframe_counts"]["1m_1h"] = stats["timeframe_counts"].get("1m_1h", 0) + 1
            elif '1h_1h' in filename:
                stats["timeframe_counts"]["1h_1h"] = stats["timeframe_counts"].get("1h_1h", 0) + 1
            
            # Extract date
            date_match = re.search(r'(\d{8}_\d{4})', filename)
            if date_match:
                date_str = date_match.group(1)
                try:
                    file_date = datetime.strptime(date_str, "%Y%m%d_%H%M")
                    if not stats["date_range"]:
                        stats["date_range"] = {"earliest": file_date, "latest": file_date}
                    else:
                        if file_date < stats["date_range"]["earliest"]:
                            stats["date_range"]["earliest"] = file_date
                        if file_date > stats["date_range"]["latest"]:
                            stats["date_range"]["latest"] = file_date
                except:
                    pass
            
            # Identify file pattern types
            if filename.startswith("minute_"):
                stats["file_patterns"]["minute_prefixed"] = stats["file_patterns"].get("minute_prefixed", 0) + 1
            elif filename.startswith("momentum_test_"):
                stats["file_patterns"]["momentum_test"] = stats["file_patterns"].get("momentum_test", 0) + 1
            else:
                stats["file_patterns"]["standard"] = stats["file_patterns"].get("standard", 0) + 1
        
        # Convert datetime objects to strings for JSON serialization
        if stats["date_range"]:
            stats["date_range"]["earliest"] = stats["date_range"]["earliest"].strftime("%Y-%m-%d %H:%M")
            stats["date_range"]["latest"] = stats["date_range"]["latest"].strftime("%Y-%m-%d %H:%M")
        
        ohlc_logger.info(
            f"OHLC folder analysis complete: {stats['total_files']} files, "
            f"{stats['empty_files']} empty-bytes, {stats['row_empty_files']} zero-row"
        )
        return stats
        
    except Exception as e:
        ohlc_logger.error(f"Error analyzing OHLC folder: {str(e)}")
        return {"error": str(e)}

@tool
def cleanup_empty_ohlc_files(dry_run: bool = True, include_header_only: bool = True, row_threshold: int = 0) -> Dict[str, Any]:
    """
    Clean up empty OHLC files. Use dry_run=False to actually delete files.
    
    Args:
        dry_run: If True, only shows what would be deleted without actually deleting
    """
    try:
        if not os.path.exists(BASE_DATA_DIR):
            return {"message": "OHLC directory does not exist"}
        
        all_files = glob.glob(f"{BASE_DATA_DIR}/*.csv")
        empty_files = [f for f in all_files if os.path.getsize(f) == 0]
        header_only_files: List[str] = []
        if include_header_only:
            for f in all_files:
                if f in empty_files:
                    continue
                try:
                    # Count rows quickly
                    df = pd.read_csv(f)
                    if df.shape[0] <= max(0, int(row_threshold)):
                        header_only_files.append(f)
                except Exception:
                    # Skip unreadable files
                    continue
        
        files_to_delete = list(empty_files)
        if include_header_only:
            files_to_delete.extend(header_only_files)
        # Deduplicate
        files_to_delete = sorted(set(files_to_delete))

        result = {
            "empty_files_found": len(empty_files),
            "header_only_found": len(header_only_files) if include_header_only else 0,
            "total_files_scanned": len(all_files),
            "dry_run": dry_run,
            "row_threshold": int(row_threshold),
            "files_to_delete": [os.path.basename(f) for f in files_to_delete]
        }
        
        if not dry_run:
            deleted_count = 0
            for file_path in files_to_delete:
                try:
                    os.remove(file_path)
                    deleted_count += 1
                except Exception as e:
                    ohlc_logger.error(f"Failed to delete {file_path}: {str(e)}")

            result["files_actually_deleted"] = deleted_count
            ohlc_logger.info(f"Deleted {deleted_count} OHLC files (empty-bytes + header-only)")
        else:
            ohlc_logger.info(f"Dry run: Would delete {len(files_to_delete)} OHLC files (empty-bytes + header-only)")
        
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error cleaning up OHLC files: {str(e)}")
        return {"error": str(e)}

@tool
def cleanup_old_ohlc_files(days_old: int = 7, dry_run: bool = True) -> Dict[str, Any]:
    """
    Clean up OHLC files older than specified days.
    
    Args:
        days_old: Delete files older than this many days
        dry_run: If True, only shows what would be deleted
    """
    try:
        if not os.path.exists(BASE_DATA_DIR):
            return {"message": "OHLC directory does not exist"}
        
        cutoff_date = datetime.now() - timedelta(days=days_old)
        all_files = glob.glob(f"{BASE_DATA_DIR}/*.csv")
        old_files = []
        
        for file_path in all_files:
            # Extract date from filename
            filename = os.path.basename(file_path)
            date_match = re.search(r'(\d{8}_\d{4})', filename)
            
            if date_match:
                try:
                    file_date = datetime.strptime(date_match.group(1), "%Y%m%d_%H%M")
                    if file_date < cutoff_date:
                        old_files.append(file_path)
                except:
                    # If we can't parse the date, use file modification time
                    mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    if mod_time < cutoff_date:
                        old_files.append(file_path)
            else:
                # If no date in filename, use file modification time
                mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                if mod_time < cutoff_date:
                    old_files.append(file_path)
        
        result = {
            "old_files_found": len(old_files),
            "cutoff_date": cutoff_date.strftime("%Y-%m-%d %H:%M"),
            "total_files_scanned": len(all_files),
            "dry_run": dry_run,
            "files_to_delete": [os.path.basename(f) for f in old_files]
        }
        
        if not dry_run:
            deleted_count = 0
            for file_path in old_files:
                try:
                    os.remove(file_path)
                    deleted_count += 1
                except Exception as e:
                    ohlc_logger.error(f"Failed to delete {file_path}: {str(e)}")
            
            result["files_actually_deleted"] = deleted_count
            ohlc_logger.info(f"Deleted {deleted_count} old OHLC files (>{days_old} days)")
        else:
            ohlc_logger.info(f"Dry run: Would delete {len(old_files)} old OHLC files (>{days_old} days)")
        
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error cleaning up old OHLC files: {str(e)}")
        return {"error": str(e)}

@tool
def find_ohlc_files_by_criteria(
    subnet_ids: Optional[List[int]] = None,
    hours_back: Optional[int] = None,
    timeframe: Optional[str] = None,
    pattern_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Find OHLC files matching specific criteria.
    
    Args:
        subnet_ids: List of subnet IDs to include (e.g., [1, 27, 83])
        hours_back: Include files from this many hours back
        timeframe: Filter by timeframe (e.g., "1m_1h", "1h_1h")
        pattern_type: Filter by pattern ("minute", "momentum_test", "standard")
    """
    try:
        if not os.path.exists(BASE_DATA_DIR):
            return {"message": "OHLC directory does not exist"}
        
        all_files = glob.glob(f"{BASE_DATA_DIR}/*.csv")
        matching_files = []
        
        cutoff_time = None
        if hours_back:
            cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        for file_path in all_files:
            filename = os.path.basename(file_path)
            file_info = {
                "path": file_path,
                "filename": filename,
                "size": os.path.getsize(file_path),
                "subnet_id": None,
                "datetime": None
            }
            
            # Check subnet ID filter
            if subnet_ids:
                subnet_match = re.search(r'subnet_(\d+)', filename)
                if not subnet_match or int(subnet_match.group(1)) not in subnet_ids:
                    continue
                file_info["subnet_id"] = int(subnet_match.group(1))
            
            # Check timeframe filter
            if timeframe and timeframe not in filename:
                continue
            
            # Check pattern type filter
            if pattern_type:
                if pattern_type == "minute" and not filename.startswith("minute_"):
                    continue
                elif pattern_type == "momentum_test" and not filename.startswith("momentum_test_"):
                    continue
                elif pattern_type == "standard" and (filename.startswith("minute_") or filename.startswith("momentum_test_")):
                    continue
            
            # Check time filter
            if cutoff_time:
                date_match = re.search(r'(\d{8}_\d{4})', filename)
                if date_match:
                    try:
                        file_date = datetime.strptime(date_match.group(1), "%Y%m%d_%H%M")
                        if file_date < cutoff_time:
                            continue
                        file_info["datetime"] = file_date.strftime("%Y-%m-%d %H:%M")
                    except:
                        continue
            
            matching_files.append(file_info)
        
        # Sort by datetime if available (handle None values)
        matching_files.sort(key=lambda x: x.get("datetime") or "9999-99-99")
        
        result = {
            "matching_files": len(matching_files),
            "files": matching_files,
            "criteria": {
                "subnet_ids": subnet_ids,
                "hours_back": hours_back,
                "timeframe": timeframe,
                "pattern_type": pattern_type
            }
        }
        
        ohlc_logger.info(f"Found {len(matching_files)} OHLC files matching criteria")
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error finding OHLC files: {str(e)}")
        return {"error": str(e)}

@tool
def combine_ohlc_files(
    subnet_ids: List[int],
    hours_back: Optional[int] = None,
    output_filename: Optional[str] = None,
    include_metadata: bool = True
) -> Dict[str, Any]:
    """
    Combine OHLC data from multiple subnets into a single DataFrame/CSV.
    
    Args:
        subnet_ids: List of subnet IDs to combine (e.g., [1, 27, 83, 55])
        hours_back: Only include files from this many hours back
        output_filename: Custom output filename (auto-generated if not provided)
        include_metadata: Include file source information in combined data
    """
    try:
        # Find matching files
        search_result = find_ohlc_files_by_criteria.invoke({
            "subnet_ids": subnet_ids,
            "hours_back": hours_back
        })
        
        if "error" in search_result:
            return search_result
        
        matching_files = search_result["files"]
        non_empty_files = [f for f in matching_files if f["size"] > 0]
        
        if not non_empty_files:
            return {
                "error": "No non-empty OHLC files found for the specified criteria",
                "searched_files": len(matching_files)
            }
        
        combined_data = []
        files_processed = []
        
        for file_info in non_empty_files:
            try:
                df = pd.read_csv(file_info["path"])
                
                if df.empty:
                    continue
                
                if include_metadata:
                    df["source_file"] = file_info["filename"]
                    df["subnet_id"] = file_info["subnet_id"]
                
                combined_data.append(df)
                files_processed.append(file_info["filename"])
                
            except Exception as e:
                ohlc_logger.warning(f"Failed to read {file_info['filename']}: {str(e)}")
                continue
        
        if not combined_data:
            return {
                "error": "No valid data could be read from the matching files",
                "files_attempted": len(non_empty_files)
            }
        
        # Combine all DataFrames
        combined_df = pd.concat(combined_data, ignore_index=True)
        
        # Generate output filename if not provided
        if not output_filename:
            subnet_str = "_".join(map(str, sorted(subnet_ids)))
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            hours_str = f"_{hours_back}h" if hours_back else ""
            output_filename = f"combined_subnets_{subnet_str}{hours_str}_{timestamp}.csv"
        
        # Ensure output directory exists
        output_dir = "data/combined"
        os.makedirs(output_dir, exist_ok=True)
        
        output_path = os.path.join(output_dir, output_filename)
        combined_df.to_csv(output_path, index=False)
        
        result = {
            "success": True,
            "output_file": output_path,
            "total_rows": len(combined_df),
            "total_columns": len(combined_df.columns),
            "files_processed": len(files_processed),
            "files_list": files_processed,
            "subnet_ids": subnet_ids,
            "dataframe_info": {
                "shape": combined_df.shape,
                "columns": list(combined_df.columns),
                "memory_usage": f"{combined_df.memory_usage(deep=True).sum() / 1024:.2f} KB"
            }
        }
        
        ohlc_logger.info(f"Combined OHLC data: {len(files_processed)} files, {len(combined_df)} rows -> {output_path}")
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error combining OHLC files: {str(e)}")
        return {"error": str(e)}

@tool
def get_ohlc_dataframe_in_memory(
    subnet_ids: List[int],
    hours_back: Optional[int] = None
) -> Dict[str, Any]:
    """
    Load OHLC data into memory as a pandas DataFrame without saving to disk.
    Returns summary statistics and data info for immediate analysis.
    
    Args:
        subnet_ids: List of subnet IDs to load
        hours_back: Only include files from this many hours back
    """
    try:
        # Find matching files
        search_result = find_ohlc_files_by_criteria.invoke({
            "subnet_ids": subnet_ids,
            "hours_back": hours_back
        })
        
        if "error" in search_result:
            return search_result
        
        matching_files = search_result["files"]
        non_empty_files = [f for f in matching_files if f["size"] > 0]
        
        if not non_empty_files:
            return {
                "error": "No non-empty OHLC files found",
                "searched_files": len(matching_files)
            }
        
        combined_data = []
        
        for file_info in non_empty_files:
            try:
                df = pd.read_csv(file_info["path"])
                if not df.empty:
                    df["source_file"] = file_info["filename"]
                    df["subnet_id"] = file_info["subnet_id"]
                    combined_data.append(df)
            except:
                continue
        
        if not combined_data:
            return {"error": "No valid data could be loaded"}
        
        combined_df = pd.concat(combined_data, ignore_index=True)
        
        # Generate summary statistics
        numeric_columns = combined_df.select_dtypes(include=[np.number]).columns.tolist()
        summary_stats = {}
        
        if numeric_columns:
            summary_stats = combined_df[numeric_columns].describe().to_dict()
        
        result = {
            "success": True,
            "dataframe_loaded": True,
            "shape": combined_df.shape,
            "columns": list(combined_df.columns),
            "memory_usage_kb": f"{combined_df.memory_usage(deep=True).sum() / 1024:.2f}",
            "files_processed": len(combined_data),
            "subnet_ids": subnet_ids,
            "summary_statistics": summary_stats,
            "sample_data": combined_df.head(5).to_dict('records') if len(combined_df) > 0 else [],
            "unique_subnets": sorted(combined_df['subnet_id'].unique().tolist()) if 'subnet_id' in combined_df.columns else []
        }
        
        ohlc_logger.info(f"Loaded OHLC DataFrame in memory: {combined_df.shape[0]} rows, {len(combined_data)} files")
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error loading OHLC DataFrame: {str(e)}")
        return {"error": str(e)}

@tool
def smart_ohlc_cleanup_suggestions() -> Dict[str, Any]:
    """
    Analyze OHLC folder and provide intelligent cleanup suggestions.
    """
    try:
        folder_stats = analyze_ohlc_folder_status()
        
        if "error" in folder_stats:
            return folder_stats
        
        suggestions = []
        
        # Empty files suggestion (includes header-only/zero-row)
        row_empty = int(folder_stats.get("row_empty_files", 0) or 0)
        byte_empty = int(folder_stats.get("empty_files", 0) or 0)
        total_empty_like = row_empty + byte_empty
        if total_empty_like > 0:
            suggestions.append({
                "type": "empty_files",
                "priority": "high",
                "action": f"Delete {total_empty_like} empty/zero-row files",
                "command": "cleanup_empty_ohlc_files(dry_run=False, include_header_only=True, row_threshold=0)",
                "benefit": "Immediate cleanup, no data loss"
            })
        
        # Old files suggestion
        if folder_stats.get("date_range") and folder_stats["date_range"].get("earliest"):
            try:
                earliest_date = datetime.strptime(folder_stats["date_range"]["earliest"], "%Y-%m-%d %H:%M")
                days_old = (datetime.now() - earliest_date).days
                
                if days_old > 7:
                    suggestions.append({
                        "type": "old_files",
                        "priority": "medium",
                        "action": f"Consider deleting files older than 7 days (oldest: {days_old} days)",
                        "command": "cleanup_old_ohlc_files(days_old=7, dry_run=False)",
                        "benefit": "Reduce storage usage"
                    })
            except:
                pass
        
        # Duplicate pattern suggestion
        pattern_counts = folder_stats.get("file_patterns", {})
        if pattern_counts.get("minute_prefixed", 0) > 0 and pattern_counts.get("standard", 0) > 0:
            suggestions.append({
                "type": "duplicate_patterns",
                "priority": "low",
                "action": "Review files with different naming patterns for potential duplicates",
                "command": "Manual review recommended",
                "benefit": "Consolidate naming conventions"
            })
        
        result = {
            "total_suggestions": len(suggestions),
            "folder_stats": folder_stats,
            "suggestions": suggestions,
            "estimated_space_savings": f"{total_empty_like} files"
        }
        
        ohlc_logger.info(f"Generated {len(suggestions)} OHLC cleanup suggestions")
        return result
        
    except Exception as e:
        ohlc_logger.error(f"Error generating cleanup suggestions: {str(e)}")
        return {"error": str(e)}
