"""
Fast Data Folder Tools - Optimized file discovery using system commands
Replaces slow recursive Python operations with fast system commands like tree, find, ls
"""

import os
import subprocess
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
from langchain_core.tools import tool

# Setup logging
from config.logging_config import get_logger
data_fast_logger = get_logger("data_fast_tools", extra={"service":"data"})

# Data folder base path
DATA_BASE_PATH = Path("data")

@tool
def fast_directory_tree(max_depth: int = 3, show_files: bool = True) -> Dict[str, Any]:
    """
    Get directory structure using fast tree command.
    
    Args:
        max_depth: Maximum directory depth to show
        show_files: Whether to show files or just directories
        
    Returns:
        Dict with directory tree and statistics
    """
    try:
        data_fast_logger.info(f"Getting fast directory tree (depth={max_depth}, files={show_files})")
        
        # Build tree command
        cmd = ["tree", str(DATA_BASE_PATH)]
        
        if not show_files:
            cmd.append("-d")  # Directories only
            
        cmd.extend(["-L", str(max_depth)])  # Limit depth
        cmd.extend(["-a", "-I", ".git"])  # Show hidden, ignore .git
        
        # Execute tree command
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            tree_output = result.stdout
            
            # Parse summary from tree output (last line usually contains counts)
            lines = tree_output.strip().split('\n')
            summary_line = lines[-1] if lines else ""
            
            # Extract counts from summary
            directories = 0
            files = 0
            
            if "directories" in summary_line:
                try:
                    parts = summary_line.split(',')
                    for part in parts:
                        if "directory" in part or "directories" in part:
                            directories = int(''.join(filter(str.isdigit, part)))
                        elif "file" in part or "files" in part:
                            files = int(''.join(filter(str.isdigit, part)))
                except:
                    pass
            
            data_fast_logger.info(f"Tree command completed: {directories} dirs, {files} files")
            
            return {
                "success": True,
                "tree_output": tree_output,
                "statistics": {
                    "directories": directories,
                    "files": files,
                    "max_depth": max_depth,
                    "show_files": show_files
                },
                "generated_at": datetime.now().isoformat()
            }
        else:
            # Fallback to ls if tree not available
            return _fallback_directory_listing(max_depth)
            
    except subprocess.TimeoutExpired:
        data_fast_logger.warning("Tree command timed out, using fallback")
        return _fallback_directory_listing(max_depth)
    except Exception as e:
        data_fast_logger.error(f"Fast directory tree failed: {str(e)}")
        return _fallback_directory_listing(max_depth)

@tool
def fast_file_count() -> Dict[str, Any]:
    """
    Get fast file counts using find command.
    
    Returns:
        Dict with file counts by type and directory
    """
    try:
        data_fast_logger.info("Getting fast file counts")
        
        # Count total files
        result = subprocess.run(
            ["find", str(DATA_BASE_PATH), "-type", "f", "-not", "-path", "*/.*"],
            capture_output=True, text=True, timeout=5
        )
        
        if result.returncode == 0:
            all_files = result.stdout.strip().split('\n')
            all_files = [f for f in all_files if f]  # Remove empty lines
            
            # Count by extension
            extensions = {}
            directories = {}
            
            for file_path in all_files:
                path_obj = Path(file_path)
                
                # Count by extension
                ext = path_obj.suffix.lower() or "no_extension"
                extensions[ext] = extensions.get(ext, 0) + 1
                
                # Count by directory
                dir_name = path_obj.parent.name
                directories[dir_name] = directories.get(dir_name, 0) + 1
            
            data_fast_logger.info(f"Fast count completed: {len(all_files)} files")
            
            return {
                "success": True,
                "total_files": len(all_files),
                "by_extension": extensions,
                "by_directory": directories,
                "counted_at": datetime.now().isoformat()
            }
        else:
            return {"success": False, "error": f"Find command failed: {result.stderr}"}
            
    except Exception as e:
        data_fast_logger.error(f"Fast file count failed: {str(e)}")
        return {"success": False, "error": str(e)}

@tool
def fast_file_search(pattern: str, file_type: str = "all") -> Dict[str, Any]:
    """
    Fast file search using find command with patterns.
    
    Args:
        pattern: Search pattern (filename pattern)
        file_type: File type filter (csv, json, db, all)
        
    Returns:
        Dict with matching files
    """
    try:
        data_fast_logger.info(f"Fast file search: pattern='{pattern}', type='{file_type}'")
        
        # Build find command
        cmd = ["find", str(DATA_BASE_PATH), "-type", "f", "-not", "-path", "*/.*"]
        
        # Add file type filter
        if file_type != "all":
            if file_type == "csv":
                cmd.extend(["-name", "*.csv"])
            elif file_type == "json":
                cmd.extend(["-name", "*.json"])
            elif file_type == "db":
                cmd.extend(["-name", "*.db", "-o", "-name", "*.sqlite", "-o", "-name", "*.sqlite3"])
            elif file_type == "image":
                cmd.extend(["-name", "*.png", "-o", "-name", "*.jpg", "-o", "-name", "*.jpeg"])
        
        # Add pattern search
        if pattern and pattern != "*":
            cmd.extend(["-name", f"*{pattern}*"])
        
        # Execute find
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            files = result.stdout.strip().split('\n')
            files = [f for f in files if f]  # Remove empty lines
            
            # Get file info quickly
            file_info = []
            for file_path in files[:50]:  # Limit to first 50 results
                try:
                    path_obj = Path(file_path)
                    stat = path_obj.stat()
                    file_info.append({
                        "path": file_path,
                        "name": path_obj.name,
                        "size": stat.st_size,
                        "size_mb": round(stat.st_size / (1024 * 1024), 3),
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "directory": str(path_obj.parent.relative_to(DATA_BASE_PATH))
                    })
                except:
                    continue
            
            data_fast_logger.info(f"Fast search found {len(files)} files")
            
            return {
                "success": True,
                "pattern": pattern,
                "file_type": file_type,
                "total_matches": len(files),
                "files": file_info,
                "searched_at": datetime.now().isoformat()
            }
        else:
            return {"success": False, "error": f"Find command failed: {result.stderr}"}
            
    except Exception as e:
        data_fast_logger.error(f"Fast file search failed: {str(e)}")
        return {"success": False, "error": str(e)}

@tool
def fast_directory_summary(base_path: str = "data") -> Dict[str, Any]:
    """
    Get fast summary of data directory using optimized commands.
    
    Returns:
        Dict with directory summary and key statistics
    """
    try:
        # Handle both relative and absolute paths
        if base_path.startswith('/'):
            scan_path = Path(base_path)
        else:
            scan_path = Path(base_path) if base_path != "data" else DATA_BASE_PATH
            
        data_fast_logger.info(f"Getting fast directory summary for: {scan_path}")
        
        summary = {
            "success": True,
            "base_path": str(scan_path),
            "directories": {},
            "file_types": {},
            "total_files": 0,
            "total_size_mb": 0,
            "generated_at": datetime.now().isoformat()
        }
        
        # Get direct file count in the target directory
        try:
            direct_files_result = subprocess.run(
                ["find", str(scan_path), "-maxdepth", "1", "-type", "f", "-not", "-path", "*/.*"],
                capture_output=True, text=True, timeout=2
            )
            if direct_files_result.returncode == 0:
                files = direct_files_result.stdout.strip().split('\n')
                direct_count = len([f for f in files if f])
                summary["total_files"] += direct_count
                if direct_count > 0:
                    summary["directories"][Path(scan_path).name] = {"files": direct_count}
        except:
            pass
        
        # Get subdirectory list and their file counts
        try:
            result = subprocess.run(
                ["find", str(scan_path), "-maxdepth", "1", "-type", "d", "-not", "-path", str(scan_path)],
                capture_output=True, text=True, timeout=5
            )
            
            if result.returncode == 0:
                dirs = result.stdout.strip().split('\n')
                dirs = [Path(d).name for d in dirs if d]
                
                # Get file count for each subdirectory
                for dir_name in dirs:
                    dir_path = scan_path / dir_name
                    try:
                        file_count_result = subprocess.run(
                            ["find", str(dir_path), "-type", "f", "-not", "-path", "*/.*"],
                            capture_output=True, text=True, timeout=2
                        )
                        if file_count_result.returncode == 0:
                            subdir_files = file_count_result.stdout.strip().split('\n')
                            count = len([f for f in subdir_files if f])
                            summary["directories"][dir_name] = {"files": count}
                            summary["total_files"] += count
                    except:
                        summary["directories"][dir_name] = {"files": "unknown"}
        except:
            pass
        
        # Get file type summary
        try:
            for ext in [".csv", ".json", ".db", ".png", ".log"]:
                result = subprocess.run(
                    ["find", str(scan_path), "-name", f"*{ext}", "-type", "f"],
                    capture_output=True, text=True, timeout=2
                )
                if result.returncode == 0:
                    type_files = result.stdout.strip().split('\n')
                    count = len([f for f in type_files if f])
                    if count > 0:
                        summary["file_types"][ext] = count
        except:
            pass
        
        # Get total size quickly
        try:
            result = subprocess.run(
                ["du", "-sm", str(scan_path)],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                size_mb = int(result.stdout.split()[0])
                summary["total_size_mb"] = size_mb
        except:
            pass
        
        data_fast_logger.info(f"Fast summary completed: {summary['total_files']} files, {summary['total_size_mb']} MB")
        
        return summary
        
    except Exception as e:
        data_fast_logger.error(f"Fast directory summary failed: {str(e)}")
        return {"success": False, "error": str(e)}

@tool
def fast_recent_files(hours: int = 24, limit: int = 20) -> Dict[str, Any]:
    """
    Get recently modified files using find command.
    
    Args:
        hours: Hours back to search
        limit: Maximum number of files to return
        
    Returns:
        Dict with recently modified files
    """
    try:
        data_fast_logger.info(f"Getting files modified in last {hours} hours")
        
        # Use find with -mtime for recent files
        result = subprocess.run([
            "find", str(DATA_BASE_PATH), 
            "-type", "f", 
            "-mtime", f"-{hours/24:.1f}",
            "-not", "-path", "*/.*",
            "-exec", "ls", "-lt", "{}", "+"
        ], capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')[:limit]
            
            recent_files = []
            for line in lines:
                if line and not line.startswith('total'):
                    parts = line.split()
                    if len(parts) >= 9:
                        file_path = ' '.join(parts[8:])  # Handle spaces in filenames
                        try:
                            path_obj = Path(file_path)
                            recent_files.append({
                                "path": file_path,
                                "name": path_obj.name,
                                "size": int(parts[4]) if parts[4].isdigit() else 0,
                                "modified": f"{parts[5]} {parts[6]} {parts[7]}",
                                "directory": str(path_obj.parent.relative_to(DATA_BASE_PATH))
                            })
                        except:
                            continue
            
            data_fast_logger.info(f"Found {len(recent_files)} recent files")
            
            return {
                "success": True,
                "hours": hours,
                "files_found": len(recent_files),
                "files": recent_files,
                "searched_at": datetime.now().isoformat()
            }
        else:
            return {"success": False, "error": f"Find command failed: {result.stderr}"}
            
    except Exception as e:
        data_fast_logger.error(f"Fast recent files failed: {str(e)}")
        return {"success": False, "error": str(e)}

def _fallback_directory_listing(max_depth: int) -> Dict[str, Any]:
    """Fallback directory listing using Python when tree command fails"""
    try:
        data_fast_logger.info("Using fallback directory listing")
        
        directories = []
        files = []
        
        def scan_directory(path: Path, current_depth: int):
            if current_depth > max_depth:
                return
                
            try:
                for item in path.iterdir():
                    if item.name.startswith('.'):
                        continue
                        
                    if item.is_dir():
                        directories.append(str(item.relative_to(DATA_BASE_PATH)))
                        scan_directory(item, current_depth + 1)
                    else:
                        files.append(str(item.relative_to(DATA_BASE_PATH)))
            except PermissionError:
                pass
        
        scan_directory(DATA_BASE_PATH, 0)
        
        # Create simple tree output
        tree_output = f"data/\n"
        for directory in sorted(directories):
            depth = directory.count('/')
            indent = "│   " * depth + "├── "
            tree_output += f"{indent}{Path(directory).name}/\n"
        
        tree_output += f"\n{len(directories)} directories, {len(files)} files"
        
        return {
            "success": True,
            "tree_output": tree_output,
            "statistics": {
                "directories": len(directories),
                "files": len(files),
                "max_depth": max_depth,
                "method": "fallback"
            },
            "generated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        data_fast_logger.error(f"Fallback directory listing failed: {str(e)}")
        return {"success": False, "error": str(e)}
