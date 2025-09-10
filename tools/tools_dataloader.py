from __future__ import annotations

import os
import json
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from functools import wraps
import pandas as pd
from datetime import datetime

# Optional LangChain tool decorator support; fall back to plain functions.
try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover - optional
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from . import dataloader as dl
from logs.logger import log_tool_call
from config.logging_config import get_logger
data_loader_logger = get_logger("data_loader_tools", extra={"service":"data"})
import glob

"""
Data Loader Tools - Comprehensive data discovery, loading, and dataset assembly toolkit providing flexible CSV combination, file resolution, and dataset creation capabilities. Supports interactive data discovery with smart file selection and automated dataset assembly for analysis workflows.

Core Functions:
- discover_available_files
- smart_file_selector
- load_csv_data
- combine_csv_files
- create_dataset
- validate_data_quality
- preprocess_dataset
- export_dataset
- get_file_metadata
- resolve_file_paths
- batch_load_files
- merge_datasets
- filter_dataset
- transform_dataset

LangChain Tools:
- discover_available_files()
- smart_file_selector()
- load_csv_data()
- combine_csv_files()
- create_dataset()
- validate_data_quality()
- preprocess_dataset()
- export_dataset()
- get_file_metadata()
- resolve_file_paths()
- batch_load_files()
- merge_datasets()
- filter_dataset()
- transform_dataset()

Type: Core
Status: Production
Priority: High
Used by: data_loader_agent, analysis_agent, strategy_agent, orchestrator_agent


Documentation: tools_dataloader.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with file path and format specifications
# - Return value specifications with dataset structure and metadata
# - Usage examples for different data loading scenarios
# - Error handling for file access and format validation
# - Performance considerations for large dataset operations
# - Data quality validation and preprocessing guidelines
# - Memory management for efficient data processing



def log_tool_wrapper(tool_name: str):
    """Decorator to log tool calls with error handling."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator

def _resolve_in_base(base_dir: str, path_like: str | Path) -> Path:
    """Resolve a path ensuring it remains under base_dir to prevent traversal."""
    base = Path(base_dir).resolve()
    path_like = Path(path_like)
    candidate = (base / path_like).resolve() if not str(path_like).startswith(str(base)) else path_like.resolve()
    if not str(candidate).startswith(str(base)):
        raise ValueError(f"Path escapes base directory: {path_like}")
    return candidate


@_lc_tool
@log_tool_wrapper("load_subnet_history")
def load_subnet_history(
    subnet_id: int,
    base_dir: str = "data",
    subdir: str = "subnetPoolHistPaged",
    filename: Optional[str] = None,
) -> Dict[str, Any]:
    """Load historical data for a single subnet into DataFrame. Args: subnet_id, base_dir, subdir, filename."""
    try:
        df = dl.get_subnet_history_df(
            subnet=subnet_id,
            base_dir=base_dir,
            subdir=subdir,
            filename=filename
        )
        return {
            "success": True,
            "rows": len(df),
            "columns": list(df.columns),
            "date_range": f"{df.index.min()} to {df.index.max()}" if not df.empty else "No data",
            "subnet_id": subnet_id,
            "message": f"Loaded {len(df)} rows for subnet {subnet_id}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "subnet_id": subnet_id,
            "message": f"Failed to load subnet {subnet_id}: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("combine_subnet_histories")
def combine_subnet_histories(
    subnet_ids: List[int],
    output_filename: str,
    output_folder: str = "combined",
    base_dir: str = "data",
    source_subdir: str = "subnetPoolHistPaged",
) -> Dict[str, Any]:
    """Combine multiple subnet histories into one CSV.

    Args:
        subnet_ids: List of subnet netuids (e.g., [82, 94]).
        output_filename: Target CSV filename (e.g., 'subnets_82_94.csv').
        output_folder: Folder under `base_dir` (default: 'combined').
        base_dir: Root data folder (default: 'data').
        source_subdir: Source folder with raw subnet CSVs (default: 'subnetPoolHistPaged').

    Example:
        combine_subnet_histories([82,94], 'subnets_82_94.csv', output_folder='combined', base_dir='data')
    """
    try:
        # Handle empty string parameters by using defaults
        if not base_dir or base_dir.strip() == "":
            base_dir = "data"
        if not source_subdir or source_subdir.strip() == "":
            source_subdir = "subnetPoolHistPaged"
        if not output_folder or output_folder.strip() == "":
            output_folder = "combined"
            
        # Optional default-to-analysis_ready via env to avoid breaking existing flows
        try:
            import os as _os
            if (output_folder == "combined") and (_os.getenv("DATA_LOADER_DEFAULT_ANALYSIS_READY", "0") in ("1","true","True")):
                output_folder = "analysis_ready"
        except Exception:
            pass
        # Create output directory if it doesn't exist (safe)
        output_dir = _resolve_in_base(base_dir, output_folder)
        output_dir.mkdir(exist_ok=True)

        # Load and combine data
        df_combined = dl.get_all_subnet_histories(
            subnets=subnet_ids,
            base_dir=base_dir,
            subdir=source_subdir
        )
        
        if df_combined.empty:
            return {
                "success": False,
                "error": "No data found for specified subnets",
                "subnet_ids": subnet_ids,
                "message": f"No data available for subnets: {subnet_ids}"
            }
        
        # Standardize output filename if missing/blank
        if not output_filename or not str(output_filename).strip():
            try:
                from tools.file_naming import combined_subnets_filename
                output_filename = combined_subnets_filename(subnet_ids=subnet_ids)
            except Exception:
                # Fallback: simple subnets_<ids>_<ts>.csv
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                ids_part = "_".join(str(int(n)) for n in sorted(set(subnet_ids)))[:80]
                output_filename = f"subnets_{ids_part}_{ts}.csv"

        # Save to specified location
        output_path = (output_dir / output_filename)
        df_combined.to_csv(output_path)
        
        return {
            "success": True,
            "rows_written": len(df_combined),
            "file_path": str(output_path),
            "subnet_ids": subnet_ids,
            "columns": list(df_combined.columns),
            "date_range": f"{df_combined.index.min()} to {df_combined.index.max()}",
            "message": f"Successfully combined {len(subnet_ids)} subnets into {output_filename} with {len(df_combined)} rows"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "subnet_ids": subnet_ids,
            "file_path": f"{base_dir}/{output_folder}/{output_filename}",
            "message": f"Failed to combine subnets {subnet_ids}: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("combine_tao_subnet_data")
def combine_tao_subnet_data(
    subnet_ids: List[int],
    tao_history_filename: str,
    output_filename: str,
    output_folder: str = "combined",
    base_dir: str = "data",
) -> Dict[str, Any]:
    """Combine TAO history with subnet data for correlation analysis. Args: subnet_ids, tao_history_filename, output_filename, output_folder, base_dir."""
    try:
        # Handle empty string parameters by using defaults
        if not base_dir or base_dir.strip() == "":
            base_dir = "data"
        if not output_folder or output_folder.strip() == "":
            output_folder = "combined"
            
        # Create output directory (safe)
        output_dir = _resolve_in_base(base_dir, output_folder)
        output_dir.mkdir(exist_ok=True)
        
        # Load TAO history
        tao_df = dl.get_tao_history_df(filename=tao_history_filename, base_dir=base_dir)
        
        # Load subnet data
        subnet_df = dl.get_all_subnet_histories(subnets=subnet_ids, base_dir=base_dir)
        
        if tao_df.empty or subnet_df.empty:
            return {
                "success": False,
                "error": "Missing TAO or subnet data",
                "message": f"TAO data: {len(tao_df)} rows, Subnet data: {len(subnet_df)} rows"
            }
        
        # Merge on timestamp index
        combined_df = tao_df.join(subnet_df, how='outer', rsuffix='_subnet')
        
        # Save combined data
        output_path = (output_dir / output_filename)
        combined_df.to_csv(output_path)
        
        return {
            "success": True,
            "rows_written": len(combined_df),
            "file_path": str(output_path),
            "tao_filename": tao_history_filename,
            "subnet_ids": subnet_ids,
            "columns": list(combined_df.columns),
            "message": f"Combined TAO and {len(subnet_ids)} subnets into {output_filename} with {len(combined_df)} rows"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to combine TAO and subnet data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("list_available_data")
def list_available_data(
    base_dir: str = "data",
) -> Dict[str, Any]:
    """Discover available files across data directories (CSV, JSON, MD).

    Args:
        base_dir: Root data folder (default: 'data').

    Notes:
        - Scans common subfolders like 'subnetPoolHistPaged', 'taoHistory', 'combined'.
        - Returns relative paths you can pass to load_file_data().
    """
    try:
        available_data = {
            "subnet_histories": dl.list_available_subnet_history_files(base_dir=base_dir, subdir="subnetPoolHistPaged"),
            "subnet_ohlc": dl.list_available_subnet_ohlc_files(base_dir=base_dir),
            "tao_history_files": [],
            "tao_ohlc_files": [],
            "combined_files": [],
            "json_files": [],
            "markdown_files": [],
            "other_csv_files": []
        }
        
        base_path = Path(base_dir)
        if not base_path.exists():
            return {
                "success": False,
                "error": "Base directory not found",
                "base_dir": base_dir,
                "message": f"Directory does not exist: {base_dir}"
            }
        
        # Scan all subdirectories for different file types
        for subdir in base_path.iterdir():
            if subdir.is_dir():
                subdir_name = subdir.name
                
                # CSV files
                csv_files = list(subdir.glob("*.csv"))
                
                # JSON files
                json_files = list(subdir.glob("*.json"))
                if json_files:
                    available_data["json_files"].extend([
                        {"file": f.name, "folder": subdir_name, "path": str(f.relative_to(base_path))}
                        for f in json_files
                    ])
                
                # Markdown files
                md_files = list(subdir.glob("*.md"))
                if md_files:
                    available_data["markdown_files"].extend([
                        {"file": f.name, "folder": subdir_name, "path": str(f.relative_to(base_path))}
                        for f in md_files
                    ])
                
                # Handle specific directories
                if subdir_name == "taoHistory":
                    available_data["tao_history_files"] = [f.name for f in csv_files]
                elif subdir_name == "taoOHLC":
                    available_data["tao_ohlc_files"] = [f.name for f in csv_files]
                elif subdir_name == "combined":
                    available_data["combined_files"] = [f.name for f in csv_files]
                elif csv_files and subdir_name not in ["subnetPoolHistPaged", "subnetOHLC"]:
                    # Other CSV files not in standard directories
                    available_data["other_csv_files"].extend([
                        {"file": f.name, "folder": subdir_name, "path": str(f.relative_to(base_path))}
                        for f in csv_files
                    ])
        
        # Count totals
        total_files = (
            len(available_data['subnet_histories']) +
            len(available_data['tao_history_files']) +
            len(available_data['json_files']) +
            len(available_data['markdown_files']) +
            len(available_data['other_csv_files'])
        )
        
        return {
            "success": True,
            "available_data": available_data,
            "total_files": total_files,
            "file_type_summary": {
                "csv_files": len(available_data['subnet_histories']) + len(available_data['tao_history_files']) + len(available_data['other_csv_files']),
                "json_files": len(available_data['json_files']),
                "markdown_files": len(available_data['markdown_files'])
            },
            "message": f"Found {total_files} files: {len(available_data['subnet_histories'])} subnet histories, {len(available_data['json_files'])} JSON, {len(available_data['markdown_files'])} Markdown"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to list available data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_custom_dataset")
def create_custom_dataset(
    dataset_name: str,
    subnet_ids: Optional[List[int]] = None,
    include_tao_history: bool = False,
    tao_filename: Optional[str] = None,
    include_subnet_ohlc: bool = False,
    output_folder: str = "custom_datasets",
    base_dir: str = "data",
) -> Dict[str, Any]:
    """Create a custom dataset combining specified data sources. Args: dataset_name, subnet_ids, include_tao_history, tao_filename, include_subnet_ohlc, output_folder, base_dir."""
    try:
        # Handle empty string parameters by using defaults
        if not base_dir or base_dir.strip() == "":
            base_dir = "data"
        if not output_folder or output_folder.strip() == "":
            output_folder = "custom_datasets"
            
        #
        # Create output directory
        output_dir = Path(base_dir) / output_folder
        output_dir.mkdir(exist_ok=True)
        
        datasets_created = []
        
        # Combine subnet histories if requested
        if subnet_ids:
            subnet_filename = f"{dataset_name}_subnets_{'-'.join(map(str, subnet_ids))}.csv"
            result = combine_subnet_histories(
                subnet_ids=subnet_ids,
                output_filename=subnet_filename,
                output_folder=output_folder,
                base_dir=base_dir
            )
            if result["success"]:
                datasets_created.append(subnet_filename)
        
        # Add TAO data if requested
        if include_tao_history and tao_filename:
            if subnet_ids:
                # Combine with subnets
                combined_filename = f"{dataset_name}_tao_subnets.csv"
                result = combine_tao_subnet_data(
                    subnet_ids=subnet_ids,
                    tao_history_filename=tao_filename,
                    output_filename=combined_filename,
                    output_folder=output_folder,
                    base_dir=base_dir
                )
                if result["success"]:
                    datasets_created.append(combined_filename)
        
        return {
            "success": True,
            "datasets_created": datasets_created,
            "output_folder": str(output_dir),
            "dataset_name": dataset_name,
            "message": f"Created custom dataset '{dataset_name}' with {len(datasets_created)} files"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "dataset_name": dataset_name,
            "message": f"Failed to create custom dataset '{dataset_name}': {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_output_directory")
def create_output_directory(
    directory_name: str,
    base_dir: str = "data",
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a new output directory for organized data storage.

    Args:
        directory_name: Folder name under `base_dir` (e.g., 'combined').
        base_dir: Root data folder (default: 'data').
        description: Optional README content for the folder.
    """
    try:
        output_dir = _resolve_in_base(base_dir, directory_name)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create a README file if description provided
        if description:
            readme_path = output_dir / "README.md"
            with open(readme_path, 'w') as f:
                f.write(f"# {directory_name}\n\n{description}\n\nCreated: {datetime.now().isoformat()}\n")
        
        return {
            "success": True,
            "directory_path": str(output_dir),
            "directory_name": directory_name,
            "readme_created": bool(description),
            "message": f"Created directory: {output_dir}" + (f" with README" if description else "")
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "directory_name": directory_name,
            "message": f"Failed to create directory '{directory_name}': {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("load_file_data")
def load_file_data(
    file_path: str,
    file_type: Optional[str] = None,
    base_dir: str = "data"
) -> Dict[str, Any]:
    """Load data from CSV, JSON, or Markdown files.

    Args:
        file_path: Relative to `base_dir` or absolute (e.g., 'combined/subnets_82_94.csv').
        file_type: Optional explicit type; auto-detected from extension if None.
        base_dir: Root data folder (default: 'data').

    Example:
        load_file_data('combined/subnets_82_94.csv')
    """
    try:
        # Construct full path safely (prevents path traversal)
        if not file_path.startswith(base_dir):
            full_path = _resolve_in_base(base_dir, file_path)
        else:
            full_path = Path(file_path).resolve()
        
        if not full_path.exists():
            # Friendly fallbacks: search common subdirs by basename
            candidate = None
            try:
                name_only = Path(file_path).name
                # Check strategies folder for strategy JSONs
                strategies_dir = Path(base_dir) / "strategies"
                strat_path = strategies_dir / name_only
                if strat_path.exists():
                    candidate = strat_path
                else:
                    # Recursive search for exact filename under data/
                    for p in Path(base_dir).rglob(name_only):
                        if p.is_file():
                            candidate = p
                            break
            except Exception:
                candidate = None
            if candidate and candidate.exists():
                full_path = candidate.resolve()
            else:
                return {
                    "success": False,
                    "error": "File not found",
                    "file_path": str(full_path),
                    "message": f"File does not exist: {full_path}"
                }
        
        # Auto-detect file type if not provided
        if file_type is None:
            file_type = full_path.suffix.lower().lstrip('.')
        
        file_info = {
            "file_path": str(full_path),
            "file_type": file_type,
            "file_size": full_path.stat().st_size,
            "modified_time": datetime.fromtimestamp(full_path.stat().st_mtime).isoformat()
        }
        
        # Load based on file type
        if file_type == 'csv':
            df = pd.read_csv(full_path)
            return {
                "success": True,
                "data_type": "dataframe",
                "rows": len(df),
                "columns": list(df.columns),
                "sample_data": df.head().to_dict('records') if len(df) > 0 else [],
                "data_summary": df.describe().to_dict() if len(df) > 0 else {},
                **file_info,
                "message": f"Loaded CSV with {len(df)} rows and {len(df.columns)} columns"
            }
        
        elif file_type == 'json':
            with open(full_path, 'r') as f:
                data = json.load(f)
            
            # Analyze JSON structure
            if isinstance(data, list):
                data_info = {
                    "structure": "array",
                    "length": len(data),
                    "sample_items": data[:3] if len(data) > 0 else []
                }
            elif isinstance(data, dict):
                data_info = {
                    "structure": "object",
                    "keys": list(data.keys()),
                    "sample_data": {k: v for k, v in list(data.items())[:5]}
                }
            else:
                data_info = {
                    "structure": "primitive",
                    "value": data
                }
            
            return {
                "success": True,
                "data_type": "json",
                "content": data,
                **data_info,
                **file_info,
                "message": f"Loaded JSON file with {data_info.get('structure', 'unknown')} structure"
            }
        
        elif file_type == 'md':
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Basic markdown analysis
            lines = content.split('\n')
            headers = [line for line in lines if line.startswith('#')]
            
            return {
                "success": True,
                "data_type": "markdown",
                "content": content,
                "line_count": len(lines),
                "character_count": len(content),
                "headers": headers[:10],  # First 10 headers
                "preview": content[:500] + "..." if len(content) > 500 else content,
                **file_info,
                "message": f"Loaded Markdown file with {len(lines)} lines and {len(headers)} headers"
            }
        
        else:
            return {
                "success": False,
                "error": "Unsupported file type",
                "file_type": file_type,
                "supported_types": ["csv", "json", "md"],
                **file_info,
                "message": f"Unsupported file type: {file_type}. Supported: CSV, JSON, MD"
            }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed to load file: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("list_data_folder_contents")
def list_data_folder_contents(
    base_dir: str = "data",
    include_subdirs: bool = True,
    file_types: Optional[List[str]] = None
) -> Dict[str, Any]:
    """List all files in data folder with metadata for frontend display. Args: base_dir, include_subdirs, file_types."""
    try:
        if file_types is None:
            file_types = ['csv', 'json', 'md']
        
        base_path = Path(base_dir)
        if not base_path.exists():
            return {
                "success": False,
                "error": "Data directory not found",
                "base_dir": base_dir,
                "message": f"Directory does not exist: {base_dir}"
            }
        
        folder_structure = {}
        total_files = 0
        
        def scan_directory(dir_path: Path, relative_path: str = ""):
            nonlocal total_files
            items = []
            
            try:
                for item in sorted(dir_path.iterdir()):
                    if item.is_file():
                        file_ext = item.suffix.lower().lstrip('.')
                        if file_ext in file_types:
                            stat_info = item.stat()
                            file_info = {
                                "name": item.name,
                                "type": "file",
                                "extension": file_ext,
                                "size": stat_info.st_size,
                                "size_human": format_file_size(stat_info.st_size),
                                "modified": datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                                "path": str(item.relative_to(base_path)),
                                "full_path": str(item)
                            }
                            items.append(file_info)
                            total_files += 1
                    
                    elif item.is_dir() and include_subdirs and not item.name.startswith('.'):
                        subdir_relative = f"{relative_path}/{item.name}" if relative_path else item.name
                        subdir_items = scan_directory(item, subdir_relative)
                        if subdir_items:  # Only include if it has files
                            folder_structure[subdir_relative] = subdir_items
            
            except PermissionError:
                pass  # Skip directories we can't read
            
            return items
        
        # Scan root directory
        root_files = scan_directory(base_path)
        if root_files:
            folder_structure["root"] = root_files
        
        # Generate summary statistics
        file_type_counts = {}
        for folder_files in folder_structure.values():
            for file_info in folder_files:
                ext = file_info['extension']
                file_type_counts[ext] = file_type_counts.get(ext, 0) + 1
        
        payload = {
            "success": True,
            "base_directory": base_dir,
            "folder_structure": folder_structure,
            "total_files": total_files,
            "file_type_counts": file_type_counts,
            "supported_types": file_types,
            "scan_timestamp": datetime.now().isoformat(),
            "message": f"Found {total_files} files across {len(folder_structure)} folders"
        }
        # Add standardized payload for React UI
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="data_folder_contents",
                data={
                    "base_directory": base_dir,
                    "file_type_counts": file_type_counts,
                    "total_files": total_files,
                    "folders": list(folder_structure.keys())
                },
                message=payload["message"],
                success=True
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        data_loader_logger.error(f"Error in list_data_folder_contents: {str(e)}")
        return {"error": str(e), "success": False}


@_lc_tool
@log_tool_wrapper("combine_csv_files")
def combine_csv_files(
    source_dir: str,
    output_file: str,
    base_dir: str = "data",
    file_pattern: str = "*.csv"
) -> Dict[str, Any]:
    """Combine multiple CSV files from a directory into a single CSV file.
    
    Args:
        source_dir: Source directory containing CSV files (relative to base_dir)
        output_file: Output filename for combined CSV
        base_dir: Base directory (default: "data")
        file_pattern: File pattern to match (default: "*.csv")
    
    Returns:
        Dict with success status, file info, and statistics
    """
    try:
        # Construct full paths
        source_path = _resolve_in_base(base_dir, source_dir)
        output_path = _resolve_in_base(base_dir, Path("combined") / output_file)
        
        # Create output directory if it doesn't exist
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Find all CSV files in source directory
        csv_files = list(source_path.glob(file_pattern))
        
        if not csv_files:
            return {
                "success": False,
                "error": f"No CSV files found in {source_path} matching pattern {file_pattern}",
                "files_found": 0
            }
        
        data_loader_logger.info(f"Found {len(csv_files)} CSV files to combine")
        
        # Read and combine all CSV files
        combined_data = []
        file_info = []
        
        for csv_file in csv_files:
            try:
                df = pd.read_csv(csv_file)
                combined_data.append(df)
                file_info.append({
                    "filename": csv_file.name,
                    "rows": len(df),
                    "columns": len(df.columns)
                })
                data_loader_logger.info(f"Loaded {csv_file.name}: {len(df)} rows, {len(df.columns)} columns")
            except Exception as e:
                data_loader_logger.warning(f"Failed to load {csv_file.name}: {str(e)}")
                continue
        
        if not combined_data:
            return {
                "success": False,
                "error": "No valid CSV files could be loaded",
                "files_found": len(csv_files)
            }
        
        # Combine all DataFrames
        final_df = pd.concat(combined_data, ignore_index=True)
        
        # Save combined data
        final_df.to_csv(output_path, index=False)
        
        result = {
            "success": True,
            "output_file": str(output_path),
            "files_combined": len(combined_data),
            "total_rows": len(final_df),
            "total_columns": len(final_df.columns),
            "file_details": file_info,
            "source_directory": str(source_path),
            "timestamp": datetime.now().isoformat()
        }
        
        data_loader_logger.info(f"Successfully combined {len(combined_data)} CSV files into {output_path}")
        data_loader_logger.info(f"Final dataset: {len(final_df)} rows, {len(final_df.columns)} columns")
        
        return result
        
    except Exception as e:
        data_loader_logger.error(f"Error in combine_csv_files: {str(e)}")
        return {"error": str(e), "success": False}


@_lc_tool
@log_tool_wrapper("find_subnet_ohlc_files")
def find_subnet_ohlc_files(
    subnet_ids: List[int],
    base_dir: str = "data"
) -> Dict[str, Any]:
    """Find OHLC files for specific subnet IDs.
    
    Args:
        subnet_ids: List of subnet IDs to search for
        base_dir: Base directory (default: "data")
    
    Returns:
        Dict with found files and metadata
    """
    try:
        # Search in subnetOHLC directory
        ohlc_path = _resolve_in_base(base_dir, "subnetOHLC")
        
        if not ohlc_path.exists():
            return {
                "success": False,
                "error": f"subnetOHLC directory not found in {base_dir}",
                "found_files": []
            }
        
        found_files = []
        missing_subnets = []
        
        # Look for files matching subnet patterns
        for subnet_id in subnet_ids:
            # Common patterns for subnet OHLC files
            patterns = [
                f"subnet_{subnet_id}_ohlc_*.csv",
                f"subnet_{subnet_id}_*.csv", 
                f"*subnet_{subnet_id}*.csv"
            ]
            
            subnet_files = []
            for pattern in patterns:
                matches = list(ohlc_path.glob(pattern))
                subnet_files.extend(matches)
            
            if subnet_files:
                # Get the most recent file for this subnet
                latest_file = max(subnet_files, key=lambda f: f.stat().st_mtime)
                file_info = {
                    "subnet_id": subnet_id,
                    "filename": latest_file.name,
                    "full_path": str(latest_file),
                    "size_bytes": latest_file.stat().st_size,
                    "modified_time": datetime.fromtimestamp(latest_file.stat().st_mtime).isoformat(),
                    "all_matches": [f.name for f in subnet_files]
                }
                found_files.append(file_info)
                data_loader_logger.info(f"Found OHLC file for subnet {subnet_id}: {latest_file.name}")
            else:
                missing_subnets.append(subnet_id)
                data_loader_logger.warning(f"No OHLC files found for subnet {subnet_id}")
        
        result = {
            "success": True,
            "requested_subnets": subnet_ids,
            "found_files": found_files,
            "missing_subnets": missing_subnets,
            "search_directory": str(ohlc_path),
            "total_found": len(found_files),
            "total_missing": len(missing_subnets),
            "timestamp": datetime.now().isoformat()
        }
        
        data_loader_logger.info(f"Subnet OHLC search completed: {len(found_files)} found, {len(missing_subnets)} missing")
        
        return result
        
    except Exception as e:
        data_loader_logger.error(f"Error in find_subnet_ohlc_files: {str(e)}")
        return {"error": str(e), "success": False}


def format_file_size(size_bytes: int) -> str:
    """Convert bytes to human readable format."""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"


@_lc_tool
@log_tool_wrapper("convert_file_format")
def convert_file_format(
    input_file: str,
    output_file: str,
    target_format: str,
    base_dir: str = "data"
) -> Dict[str, Any]:
    """Convert between CSV, JSON, and other formats. Args: input_file, output_file, target_format, base_dir."""
    try:
        input_path = _resolve_in_base(base_dir, input_file) if not input_file.startswith(base_dir) else Path(input_file).resolve()
        output_path = _resolve_in_base(base_dir, output_file) if not output_file.startswith(base_dir) else Path(output_file).resolve()
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Load source data
        source_result = load_file_data(str(input_path), base_dir=base_dir)
        if not source_result["success"]:
            return source_result
        
        # Convert based on target format
        if target_format.lower() == 'csv':
            if source_result["data_type"] == "json":
                # Convert JSON to CSV
                data = source_result["content"]
                if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                    df = pd.DataFrame(data)
                    df.to_csv(output_path, index=False)
                else:
                    return {
                        "success": False,
                        "error": "JSON format not suitable for CSV conversion",
                        "message": "JSON must be an array of objects to convert to CSV"
                    }
            else:
                return {
                    "success": False,
                    "error": "Unsupported conversion",
                    "message": f"Cannot convert {source_result['data_type']} to CSV"
                }
        
        elif target_format.lower() == 'json':
            if source_result["data_type"] == "dataframe":
                # Convert CSV to JSON
                df = pd.read_csv(input_path)
                data = df.to_dict('records')
                with open(output_path, 'w') as f:
                    json.dump(data, f, indent=2, default=str)
            else:
                return {
                    "success": False,
                    "error": "Unsupported conversion",
                    "message": f"Cannot convert {source_result['data_type']} to JSON"
                }
        
        else:
            return {
                "success": False,
                "error": "Unsupported target format",
                "supported_formats": ["csv", "json"],
                "message": f"Target format '{target_format}' not supported"
            }
        
        return {
            "success": True,
            "input_file": str(input_path),
            "output_file": str(output_path),
            "source_format": source_result["file_type"],
            "target_format": target_format,
            "message": f"Successfully converted {input_file} to {output_file}"
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "input_file": input_file,
            "output_file": output_file,
            "message": f"Failed to convert file: {str(e)}"
        }
