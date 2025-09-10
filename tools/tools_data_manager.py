"""
Data Manager Tools - Centralized data folder management and organization toolkit providing data lifecycle management, storage optimization, and automated data organization capabilities. Supports data archival, cleanup, versioning, and comprehensive data governance for the entire system.

Core Functions:
- organize_data_folders
- cleanup_old_data
- manage_data_versions
- calculate_storage_usage
- archive_data
- restore_archived_data
- validate_data_integrity
- optimize_storage
- create_data_backup
- monitor_data_health
- manage_temp_data
- sync_data_folders
- generate_data_report
- enforce_retention_policy

LangChain Tools:
- organize_data_folders()
- cleanup_old_data()
- manage_data_versions()
- calculate_storage_usage()
- archive_data()
- restore_archived_data()
- validate_data_integrity()
- optimize_storage()
- create_data_backup()
- monitor_data_health()
- manage_temp_data()
- sync_data_folders()
- generate_data_report()
- enforce_retention_policy()

Type: Utility
Status: Production
Priority: Medium
Used by: data_manager_agent, All agents, orchestrator_agent, System maintenance


Documentation: tools_data_manager.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with folder structures and retention policies
# - Return value specifications with operation status and storage metrics
# - Usage examples for different data management scenarios
# - Error handling for storage issues and permission problems
# - Performance considerations for large data operations
# - Data governance and compliance requirements
# - Backup and recovery procedures


import os
import json
import sqlite3
import glob
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
import pandas as pd
from langchain_core.tools import tool

# Setup logging
from config.logging_config import get_logger
from logs.logger import setup_logger
data_manager_tools_logger = get_logger("data_manager_tools", extra={"service":"data"})
data_manager_logger = setup_logger("data_manager_tools", "logs/data_manager.log")

# Data folder base path
DATA_BASE_PATH = Path("data")

@tool
def discover_all_files(include_hidden: bool = False, max_depth: int = 10) -> Dict[str, Any]:
    """
    Discover all files in the data folder with comprehensive metadata.
    
    Args:
        include_hidden: Include hidden files and directories
        max_depth: Maximum directory depth to scan
        
    Returns:
        Dict with file inventory, statistics, and organization
    """
    try:
        data_manager_logger.info("Starting comprehensive file discovery")
        
        files_by_type = {}
        files_by_directory = {}
        total_files = 0
        total_size = 0
        
        for root, dirs, files in os.walk(DATA_BASE_PATH):
            # Skip hidden directories if not requested
            if not include_hidden:
                dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            # Check depth limit
            depth = len(Path(root).relative_to(DATA_BASE_PATH).parts)
            if depth > max_depth:
                continue
                
            directory = str(Path(root).relative_to(DATA_BASE_PATH))
            files_by_directory[directory] = []
            
            for file in files:
                if not include_hidden and file.startswith('.'):
                    continue
                    
                file_path = Path(root) / file
                try:
                    stat = file_path.stat()
                    file_info = {
                        "name": file,
                        "path": str(file_path),
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "extension": file_path.suffix.lower(),
                        "type": _get_file_type(file_path)
                    }
                    
                    # Organize by file type
                    file_type = file_info["type"]
                    if file_type not in files_by_type:
                        files_by_type[file_type] = []
                    files_by_type[file_type].append(file_info)
                    
                    # Organize by directory
                    files_by_directory[directory].append(file_info)
                    
                    total_files += 1
                    total_size += stat.st_size
                    
                except (OSError, PermissionError) as e:
                    data_manager_logger.warning(f"Could not access file {file_path}: {e}")
                    continue
        
        # Generate summary statistics
        statistics = {
            "total_files": total_files,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "directories_scanned": len(files_by_directory),
            "file_types_found": len(files_by_type),
            "largest_directory": max(files_by_directory.keys(), 
                                   key=lambda k: len(files_by_directory[k])) if files_by_directory else None
        }
        
        data_manager_logger.info(f"File discovery complete: {total_files} files, {statistics['total_size_mb']} MB")
        
        return {
            "success": True,
            "statistics": statistics,
            "files_by_type": files_by_type,
            "files_by_directory": files_by_directory,
            "scan_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"File discovery failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def get_file_metadata(file_path: str) -> Dict[str, Any]:
    """
    Get comprehensive metadata for a specific file.
    
    Args:
        file_path: Path to the file (relative to data folder or absolute)
        
    Returns:
        Dict with detailed file metadata
    """
    try:
        # Handle relative paths
        if not os.path.isabs(file_path):
            file_path = DATA_BASE_PATH / file_path
        else:
            file_path = Path(file_path)
            
        if not file_path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}
            
        stat = file_path.stat()
        
        metadata = {
            "name": file_path.name,
            "path": str(file_path),
            "size": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 3),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "extension": file_path.suffix.lower(),
            "type": _get_file_type(file_path),
            "is_readable": os.access(file_path, os.R_OK),
            "is_writable": os.access(file_path, os.W_OK)
        }
        
        # Add content-specific metadata
        if metadata["type"] == "csv":
            try:
                df = pd.read_csv(file_path, nrows=0)  # Just get headers
                metadata["columns"] = len(df.columns)
                metadata["column_names"] = list(df.columns)
                
                # Get row count efficiently
                with open(file_path, 'r') as f:
                    metadata["rows"] = sum(1 for line in f) - 1  # Subtract header
                    
            except Exception as e:
                metadata["csv_error"] = str(e)
                
        elif metadata["type"] == "json":
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        metadata["json_keys"] = len(data.keys())
                        metadata["top_level_keys"] = list(data.keys())[:10]  # First 10 keys
                    elif isinstance(data, list):
                        metadata["json_items"] = len(data)
                        if data and isinstance(data[0], dict):
                            metadata["item_keys"] = list(data[0].keys())[:10]
            except Exception as e:
                metadata["json_error"] = str(e)
                
        elif metadata["type"] == "database":
            try:
                conn = sqlite3.connect(file_path)
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = [row[0] for row in cursor.fetchall()]
                metadata["tables"] = len(tables)
                metadata["table_names"] = tables
                conn.close()
            except Exception as e:
                metadata["db_error"] = str(e)
        
        data_manager_logger.info(f"Retrieved metadata for {file_path}")
        return {"success": True, "metadata": metadata}
        
    except Exception as e:
        error_msg = f"Failed to get metadata for {file_path}: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def search_files_by_pattern(pattern: str, search_type: str = "glob", 
                           file_types: Optional[List[str]] = None,
                           directories: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Search for files using patterns (glob or regex).
    
    Args:
        pattern: Search pattern (glob or regex)
        search_type: "glob" or "regex"
        file_types: Filter by file types (csv, json, db, etc.)
        directories: Limit search to specific directories
        
    Returns:
        Dict with matching files and metadata
    """
    try:
        data_manager_logger.info(f"Searching files with pattern: {pattern} ({search_type})")
        
        matches = []
        search_paths = []
        
        # Determine search paths
        if directories:
            for directory in directories:
                search_paths.append(DATA_BASE_PATH / directory)
        else:
            search_paths.append(DATA_BASE_PATH)
        
        for search_path in search_paths:
            if not search_path.exists():
                continue
                
            if search_type == "glob":
                # Use glob pattern
                glob_pattern = str(search_path / "**" / pattern)
                found_files = glob.glob(glob_pattern, recursive=True)
            else:
                # Use regex pattern
                regex = re.compile(pattern, re.IGNORECASE)
                found_files = []
                for root, dirs, files in os.walk(search_path):
                    for file in files:
                        if regex.search(file):
                            found_files.append(os.path.join(root, file))
            
            # Filter by file types if specified
            if file_types:
                filtered_files = []
                for file_path in found_files:
                    file_type = _get_file_type(Path(file_path))
                    if file_type in file_types:
                        filtered_files.append(file_path)
                found_files = filtered_files
            
            # Get metadata for each match
            for file_path in found_files:
                try:
                    path_obj = Path(file_path)
                    stat = path_obj.stat()
                    matches.append({
                        "path": str(path_obj),
                        "name": path_obj.name,
                        "size": stat.st_size,
                        "size_mb": round(stat.st_size / (1024 * 1024), 3),
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "type": _get_file_type(path_obj),
                        "directory": str(path_obj.parent.relative_to(DATA_BASE_PATH))
                    })
                except (OSError, PermissionError):
                    continue
        
        # Sort by modification time (newest first)
        matches.sort(key=lambda x: x["modified"], reverse=True)
        
        data_manager_logger.info(f"Found {len(matches)} files matching pattern")
        
        return {
            "success": True,
            "pattern": pattern,
            "search_type": search_type,
            "matches_found": len(matches),
            "matches": matches
        }
        
    except Exception as e:
        error_msg = f"File search failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def get_directory_structure(max_depth: int = 5, include_file_counts: bool = True) -> Dict[str, Any]:
    """
    Get hierarchical directory structure of the data folder.
    
    Args:
        max_depth: Maximum depth to traverse
        include_file_counts: Include file counts per directory
        
    Returns:
        Dict with directory tree structure
    """
    try:
        data_manager_logger.info("Generating directory structure")
        
        def build_tree(path: Path, current_depth: int = 0) -> Dict[str, Any]:
            if current_depth > max_depth:
                return {}
                
            tree = {"type": "directory", "children": {}}
            
            if include_file_counts:
                tree["file_count"] = 0
                tree["total_size"] = 0
            
            try:
                for item in path.iterdir():
                    if item.is_dir():
                        tree["children"][item.name] = build_tree(item, current_depth + 1)
                    elif include_file_counts:
                        tree["file_count"] += 1
                        try:
                            tree["total_size"] += item.stat().st_size
                        except (OSError, PermissionError):
                            pass
            except (OSError, PermissionError):
                tree["error"] = "Permission denied"
            
            if include_file_counts:
                tree["total_size_mb"] = round(tree["total_size"] / (1024 * 1024), 2)
            
            return tree
        
        structure = build_tree(DATA_BASE_PATH)
        
        return {
            "success": True,
            "base_path": str(DATA_BASE_PATH),
            "structure": structure,
            "generated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"Failed to generate directory structure: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def get_file_content_preview(file_path: str, preview_lines: int = 10, 
                           preview_type: str = "auto") -> Dict[str, Any]:
    """
    Get a safe preview of file contents without loading the entire file.
    
    Args:
        file_path: Path to the file
        preview_lines: Number of lines/records to preview
        preview_type: "auto", "text", "csv", "json"
        
    Returns:
        Dict with file preview and content summary
    """
    try:
        # Handle relative paths
        if not os.path.isabs(file_path):
            file_path = DATA_BASE_PATH / file_path
        else:
            file_path = Path(file_path)
            
        if not file_path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}
        
        file_type = _get_file_type(file_path)
        
        if preview_type == "auto":
            preview_type = file_type
        
        preview_data = {
            "file_path": str(file_path),
            "file_type": file_type,
            "preview_type": preview_type,
            "preview_lines": preview_lines
        }
        
        if preview_type == "csv":
            try:
                df = pd.read_csv(file_path, nrows=preview_lines)
                preview_data["columns"] = list(df.columns)
                preview_data["sample_data"] = df.to_dict('records')
                preview_data["total_columns"] = len(df.columns)
                
                # Get total row count efficiently
                with open(file_path, 'r') as f:
                    preview_data["estimated_total_rows"] = sum(1 for line in f) - 1
                    
            except Exception as e:
                preview_data["error"] = f"CSV preview failed: {str(e)}"
                
        elif preview_type == "json":
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        preview_data["total_items"] = len(data)
                        preview_data["sample_items"] = data[:preview_lines]
                        if data and isinstance(data[0], dict):
                            preview_data["item_structure"] = list(data[0].keys())
                    elif isinstance(data, dict):
                        preview_data["top_level_keys"] = list(data.keys())[:preview_lines]
                        preview_data["sample_values"] = {k: data[k] for k in list(data.keys())[:3]}
            except Exception as e:
                preview_data["error"] = f"JSON preview failed: {str(e)}"
                
        elif preview_type == "database":
            try:
                conn = sqlite3.connect(file_path)
                cursor = conn.cursor()
                
                # Get table info
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = [row[0] for row in cursor.fetchall()]
                preview_data["tables"] = tables
                
                # Preview first table if exists
                if tables:
                    table_name = tables[0]
                    cursor.execute(f"SELECT * FROM {table_name} LIMIT {preview_lines}")
                    rows = cursor.fetchall()
                    
                    # Get column names
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = [row[1] for row in cursor.fetchall()]
                    
                    preview_data["sample_table"] = table_name
                    preview_data["columns"] = columns
                    preview_data["sample_rows"] = [dict(zip(columns, row)) for row in rows]
                
                conn.close()
            except Exception as e:
                preview_data["error"] = f"Database preview failed: {str(e)}"
                
        else:  # Text preview
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = []
                    for i, line in enumerate(f):
                        if i >= preview_lines:
                            break
                        lines.append(line.rstrip())
                    preview_data["text_lines"] = lines
            except Exception as e:
                preview_data["error"] = f"Text preview failed: {str(e)}"
        
        data_manager_logger.info(f"Generated preview for {file_path}")
        return {"success": True, "preview": preview_data}
        
    except Exception as e:
        error_msg = f"Failed to preview file {file_path}: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def organize_files_by_type(include_metadata: bool = True) -> Dict[str, Any]:
    """
    Organize all files in data folder by type with optional metadata.
    
    Args:
        include_metadata: Include file metadata for each file
        
    Returns:
        Dict with files organized by type
    """
    try:
        data_manager_logger.info("Organizing files by type")
        
        organization = {}
        type_stats = {}
        
        for root, dirs, files in os.walk(DATA_BASE_PATH):
            for file in files:
                file_path = Path(root) / file
                file_type = _get_file_type(file_path)
                
                if file_type not in organization:
                    organization[file_type] = []
                    type_stats[file_type] = {"count": 0, "total_size": 0}
                
                file_info = {"path": str(file_path), "name": file}
                
                if include_metadata:
                    try:
                        stat = file_path.stat()
                        file_info.update({
                            "size": stat.st_size,
                            "size_mb": round(stat.st_size / (1024 * 1024), 3),
                            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                            "directory": str(Path(root).relative_to(DATA_BASE_PATH))
                        })
                        type_stats[file_type]["total_size"] += stat.st_size
                    except (OSError, PermissionError):
                        pass
                
                organization[file_type].append(file_info)
                type_stats[file_type]["count"] += 1
        
        # Add summary statistics
        for file_type in type_stats:
            type_stats[file_type]["total_size_mb"] = round(
                type_stats[file_type]["total_size"] / (1024 * 1024), 2
            )
        
        data_manager_logger.info(f"Organized {sum(stats['count'] for stats in type_stats.values())} files into {len(organization)} types")
        
        return {
            "success": True,
            "organization": organization,
            "statistics": type_stats,
            "organized_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"File organization failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def create_data_catalog(output_file: str = "data_catalog.json") -> Dict[str, Any]:
    """
    Create a comprehensive catalog of all data assets.
    
    Args:
        output_file: Output file name for the catalog
        
    Returns:
        Dict with catalog creation status and summary
    """
    try:
        data_manager_logger.info("Creating comprehensive data catalog")
        
        # Discover all files
        discovery_result = discover_all_files()
        if not discovery_result["success"]:
            return discovery_result
        
        # Create catalog structure
        catalog = {
            "catalog_version": "1.0",
            "created_at": datetime.now().isoformat(),
            "data_base_path": str(DATA_BASE_PATH),
            "summary": discovery_result["statistics"],
            "files_by_type": discovery_result["files_by_type"],
            "files_by_directory": discovery_result["files_by_directory"]
        }
        
        # Add directory descriptions
        catalog["directory_descriptions"] = {
            "alerts": "Alert rules and market snapshots (databases)",
            "analysis": "Analysis outputs, charts, and reports",
            "analysis_ready": "Processed datasets ready for analysis",
            "backtests": "Strategy backtesting results and performance data",
            "combined": "Combined subnet datasets from data_loader_agent",
            "decisions": "Decision plans and execution strategies",
            "execution": "Trade execution logs and results",
            "models": "ML models and training data",
            "portfolio": "Portfolio snapshots and performance tracking",
            "strategies": "Investment strategies and configurations",
            "subnetOHLC": "OHLC candlestick data for subnets",
            "subnetPoolHist": "Historical subnet pool data",
            "subnetPoolHistPaged": "Paginated subnet history data",
            "subnetsCurrent": "Current subnet status and metrics",
            "taoHistory": "TAO price and market history",
            "taoOHLC": "TAO OHLC candlestick data",
            "workflows": "Orchestrator workflow states and results"
        }
        
        # Save catalog
        catalog_path = DATA_BASE_PATH / output_file
        with open(catalog_path, 'w') as f:
            json.dump(catalog, f, indent=2, default=str)
        
        data_manager_logger.info(f"Data catalog created: {catalog_path}")
        
        return {
            "success": True,
            "catalog_path": str(catalog_path),
            "total_files": catalog["summary"]["total_files"],
            "total_size_mb": catalog["summary"]["total_size_mb"],
            "directories": catalog["summary"]["directories_scanned"],
            "file_types": catalog["summary"]["file_types_found"]
        }
        
    except Exception as e:
        error_msg = f"Catalog creation failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def get_data_statistics() -> Dict[str, Any]:
    """
    Get comprehensive statistics about the data folder.
    
    Returns:
        Dict with detailed data statistics
    """
    try:
        data_manager_logger.info("Calculating data statistics")
        
        # Get file organization
        org_result = organize_files_by_type(include_metadata=True)
        if not org_result["success"]:
            return org_result
        
        statistics = org_result["statistics"]
        
        # Calculate additional metrics
        total_files = sum(stats["count"] for stats in statistics.values())
        total_size_mb = sum(stats["total_size_mb"] for stats in statistics.values())
        
        # Find largest files
        all_files = []
        for file_type, files in org_result["organization"].items():
            for file_info in files:
                if "size" in file_info:
                    all_files.append(file_info)
        
        largest_files = sorted(all_files, key=lambda x: x.get("size", 0), reverse=True)[:10]
        
        # Get directory statistics
        dir_stats = {}
        for file_type, files in org_result["organization"].items():
            for file_info in files:
                directory = file_info.get("directory", "unknown")
                if directory not in dir_stats:
                    dir_stats[directory] = {"files": 0, "size_mb": 0}
                dir_stats[directory]["files"] += 1
                dir_stats[directory]["size_mb"] += file_info.get("size_mb", 0)
        
        return {
            "success": True,
            "overview": {
                "total_files": total_files,
                "total_size_mb": round(total_size_mb, 2),
                "file_types": len(statistics),
                "directories": len(dir_stats)
            },
            "by_file_type": statistics,
            "by_directory": dir_stats,
            "largest_files": largest_files,
            "calculated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"Statistics calculation failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def find_related_files(reference_file: str, relation_types: List[str] = None) -> Dict[str, Any]:
    """
    Find files related to a reference file based on naming patterns and content.
    
    Args:
        reference_file: Reference file path
        relation_types: Types of relations to find ("subnet", "strategy", "analysis", "timestamp")
        
    Returns:
        Dict with related files grouped by relation type
    """
    try:
        if relation_types is None:
            relation_types = ["subnet", "strategy", "analysis", "timestamp"]
        
        data_manager_logger.info(f"Finding files related to {reference_file}")
        
        ref_path = Path(reference_file)
        ref_name = ref_path.stem
        
        related_files = {relation_type: [] for relation_type in relation_types}
        
        # Extract patterns from reference file name
        subnet_pattern = re.search(r'subnet[s]?[_-]?(\d+)', ref_name, re.IGNORECASE)
        strategy_pattern = re.search(r'(strategy|balanced|aggressive|conservative)', ref_name, re.IGNORECASE)
        timestamp_pattern = re.search(r'(\d{8}[_-]?\d{6})', ref_name)
        
        # Search all files for matches
        for root, dirs, files in os.walk(DATA_BASE_PATH):
            for file in files:
                file_path = Path(root) / file
                file_stem = file_path.stem
                
                # Skip the reference file itself
                if file_path == ref_path:
                    continue
                
                # Check subnet relations
                if "subnet" in relation_types and subnet_pattern:
                    subnet_num = subnet_pattern.group(1)
                    if re.search(rf'subnet[s]?[_-]?{subnet_num}', file_stem, re.IGNORECASE):
                        related_files["subnet"].append(str(file_path))
                
                # Check strategy relations
                if "strategy" in relation_types and strategy_pattern:
                    strategy_type = strategy_pattern.group(1)
                    if re.search(rf'{strategy_type}', file_stem, re.IGNORECASE):
                        related_files["strategy"].append(str(file_path))
                
                # Check analysis relations
                if "analysis" in relation_types:
                    if any(keyword in file_stem.lower() for keyword in ['analysis', 'report', 'summary']):
                        related_files["analysis"].append(str(file_path))
                
                # Check timestamp relations
                if "timestamp" in relation_types and timestamp_pattern:
                    timestamp = timestamp_pattern.group(1)
                    if timestamp in file_stem:
                        related_files["timestamp"].append(str(file_path))
        
        # Remove empty relation types
        related_files = {k: v for k, v in related_files.items() if v}
        
        total_related = sum(len(files) for files in related_files.values())
        
        data_manager_logger.info(f"Found {total_related} related files for {reference_file}")
        
        return {
            "success": True,
            "reference_file": reference_file,
            "total_related_files": total_related,
            "related_files": related_files
        }
        
    except Exception as e:
        error_msg = f"Failed to find related files: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def validate_file_integrity(file_path: str = None, file_types: List[str] = None) -> Dict[str, Any]:
    """
    Validate file integrity and format correctness.
    
    Args:
        file_path: Specific file to validate (if None, validates all files)
        file_types: File types to validate ("csv", "json", "database")
        
    Returns:
        Dict with validation results
    """
    try:
        data_manager_logger.info("Starting file integrity validation")
        
        if file_types is None:
            file_types = ["csv", "json", "database"]
        
        validation_results = []
        
        files_to_check = []
        if file_path:
            files_to_check = [Path(file_path)]
        else:
            # Get all files of specified types
            for root, dirs, files in os.walk(DATA_BASE_PATH):
                for file in files:
                    file_path_obj = Path(root) / file
                    if _get_file_type(file_path_obj) in file_types:
                        files_to_check.append(file_path_obj)
        
        for file_path_obj in files_to_check:
            result = {
                "file": str(file_path_obj),
                "type": _get_file_type(file_path_obj),
                "valid": True,
                "errors": [],
                "warnings": []
            }
            
            try:
                if result["type"] == "csv":
                    # Validate CSV
                    df = pd.read_csv(file_path_obj)
                    if df.empty:
                        result["warnings"].append("File is empty")
                    if df.isnull().all().any():
                        result["warnings"].append("Contains columns with all null values")
                        
                elif result["type"] == "json":
                    # Validate JSON
                    with open(file_path_obj, 'r') as f:
                        json.load(f)  # Will raise exception if invalid
                        
                elif result["type"] == "database":
                    # Validate SQLite database
                    conn = sqlite3.connect(file_path_obj)
                    conn.execute("PRAGMA integrity_check;")
                    conn.close()
                    
            except Exception as e:
                result["valid"] = False
                result["errors"].append(str(e))
            
            validation_results.append(result)
        
        # Summary statistics
        total_files = len(validation_results)
        valid_files = sum(1 for r in validation_results if r["valid"])
        files_with_warnings = sum(1 for r in validation_results if r["warnings"])
        
        data_manager_logger.info(f"Validated {total_files} files: {valid_files} valid, {files_with_warnings} with warnings")
        
        return {
            "success": True,
            "summary": {
                "total_files": total_files,
                "valid_files": valid_files,
                "invalid_files": total_files - valid_files,
                "files_with_warnings": files_with_warnings
            },
            "results": validation_results,
            "validated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"File validation failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def suggest_file_cleanup(min_age_days: int = 30, 
                        duplicate_threshold: float = 0.95) -> Dict[str, Any]:
    """
    Suggest files for cleanup based on age, duplicates, and usage patterns.
    
    Args:
        min_age_days: Minimum age in days for cleanup suggestions
        duplicate_threshold: Similarity threshold for duplicate detection
        
    Returns:
        Dict with cleanup suggestions
    """
    try:
        data_manager_logger.info("Analyzing files for cleanup suggestions")
        
        suggestions = {
            "old_files": [],
            "large_files": [],
            "potential_duplicates": [],
            "empty_files": []
        }
        
        cutoff_date = datetime.now().timestamp() - (min_age_days * 24 * 60 * 60)
        
        files_by_size = {}
        
        for root, dirs, files in os.walk(DATA_BASE_PATH):
            for file in files:
                file_path = Path(root) / file
                
                try:
                    stat = file_path.stat()
                    
                    # Check for old files
                    if stat.st_mtime < cutoff_date:
                        suggestions["old_files"].append({
                            "path": str(file_path),
                            "age_days": int((datetime.now().timestamp() - stat.st_mtime) / (24 * 60 * 60)),
                            "size_mb": round(stat.st_size / (1024 * 1024), 2)
                        })
                    
                    # Check for large files (>100MB)
                    if stat.st_size > 100 * 1024 * 1024:
                        suggestions["large_files"].append({
                            "path": str(file_path),
                            "size_mb": round(stat.st_size / (1024 * 1024), 2)
                        })
                    
                    # Check for empty files
                    if stat.st_size == 0:
                        suggestions["empty_files"].append(str(file_path))
                    
                    # Group files by size for duplicate detection
                    if stat.st_size not in files_by_size:
                        files_by_size[stat.st_size] = []
                    files_by_size[stat.st_size].append(str(file_path))
                    
                except (OSError, PermissionError):
                    continue
        
        # Find potential duplicates (same size)
        for size, file_list in files_by_size.items():
            if len(file_list) > 1 and size > 0:  # Skip empty files
                suggestions["potential_duplicates"].extend([
                    {"files": file_list, "size_mb": round(size / (1024 * 1024), 2)}
                ])
        
        # Calculate cleanup potential
        total_old_size = sum(f["size_mb"] for f in suggestions["old_files"])
        total_large_size = sum(f["size_mb"] for f in suggestions["large_files"])
        
        summary = {
            "old_files_count": len(suggestions["old_files"]),
            "old_files_size_mb": total_old_size,
            "large_files_count": len(suggestions["large_files"]),
            "large_files_size_mb": total_large_size,
            "empty_files_count": len(suggestions["empty_files"]),
            "potential_duplicate_groups": len(suggestions["potential_duplicates"])
        }
        
        data_manager_logger.info(f"Cleanup analysis complete: {summary['old_files_count']} old files, {summary['large_files_count']} large files")
        
        return {
            "success": True,
            "summary": summary,
            "suggestions": suggestions,
            "analyzed_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        error_msg = f"Cleanup analysis failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

@tool
def backup_important_files(backup_dir: str = "backups", 
                          file_patterns: List[str] = None) -> Dict[str, Any]:
    """
    Backup important files to a designated directory.
    
    Args:
        backup_dir: Directory name for backups (within data folder)
        file_patterns: File patterns to backup (default: strategies, portfolios, databases)
        
    Returns:
        Dict with backup operation results
    """
    try:
        if file_patterns is None:
            file_patterns = ["*.db", "strategies/*.json", "portfolio/*.json", "workflows/*.json"]
        
        data_manager_logger.info(f"Starting backup operation to {backup_dir}")
        
        backup_path = DATA_BASE_PATH / backup_dir
        backup_path.mkdir(exist_ok=True)
        
        # Create timestamped backup subdirectory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        timestamped_backup = backup_path / f"backup_{timestamp}"
        timestamped_backup.mkdir(exist_ok=True)
        
        backed_up_files = []
        
        for pattern in file_patterns:
            matching_files = glob.glob(str(DATA_BASE_PATH / pattern), recursive=True)
            
            for file_path in matching_files:
                source_path = Path(file_path)
                relative_path = source_path.relative_to(DATA_BASE_PATH)
                dest_path = timestamped_backup / relative_path
                
                # Create destination directory if needed
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Copy file
                shutil.copy2(source_path, dest_path)
                backed_up_files.append({
                    "source": str(source_path),
                    "destination": str(dest_path),
                    "size_mb": round(source_path.stat().st_size / (1024 * 1024), 3)
                })
        
        total_size = sum(f["size_mb"] for f in backed_up_files)
        
        data_manager_logger.info(f"Backup complete: {len(backed_up_files)} files, {total_size} MB")
        
        return {
            "success": True,
            "backup_directory": str(timestamped_backup),
            "files_backed_up": len(backed_up_files),
            "total_size_mb": round(total_size, 2),
            "backed_up_files": backed_up_files,
            "backup_timestamp": timestamp
        }
        
    except Exception as e:
        error_msg = f"Backup operation failed: {str(e)}"
        data_manager_logger.error(error_msg)
        return {"success": False, "error": error_msg}

def _get_file_type(file_path: Path) -> str:
    """Helper function to determine file type from extension and content."""
    extension = file_path.suffix.lower()
    
    type_mapping = {
        '.csv': 'csv',
        '.json': 'json',
        '.db': 'database',
        '.sqlite': 'database',
        '.sqlite3': 'database',
        '.png': 'image',
        '.jpg': 'image',
        '.jpeg': 'image',
        '.gif': 'image',
        '.md': 'markdown',
        '.txt': 'text',
        '.log': 'log',
        '.py': 'python',
        '.js': 'javascript',
        '.html': 'html',
        '.css': 'css'
    }
    
    return type_mapping.get(extension, 'other')
