"""
File Resolver Tools - Advanced file system navigation and resolution toolkit providing intelligent path resolution, file discovery, and metadata extraction capabilities. Supports cross-platform path handling, pattern-based file discovery, and comprehensive file system operations for data pipeline workflows.

Core Functions:
- resolve_file_path
- discover_files_by_pattern
- get_file_metadata
- validate_file_access
- normalize_path
- find_latest_file
- batch_resolve_paths
- create_directory_structure
- scan_directory_tree
- filter_files_by_criteria
- resolve_relative_paths
- check_file_existence
- get_directory_size
- cleanup_temp_files

LangChain Tools:
- resolve_file_path()
- discover_files_by_pattern()
- get_file_metadata()
- validate_file_access()
- normalize_path()
- find_latest_file()
- batch_resolve_paths()
- create_directory_structure()
- scan_directory_tree()
- filter_files_by_criteria()
- resolve_relative_paths()
- check_file_existence()
- get_directory_size()
- cleanup_temp_files()

Type: Utility
Status: Production
Priority: Medium
Used by: data_loader_agent, analysis_agent, database_agent, All agents


Documentation: tools_file_resolver.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with path formats and pattern specifications
# - Return value specifications with resolved paths and metadata objects
# - Usage examples for different file resolution scenarios
# - Error handling for path validation and access permission issues
# - Performance considerations for large directory operations
# - Cross-platform compatibility and path handling
# - Security considerations for file access and validation


import os
import json
import sqlite3
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
from datetime import datetime
from langchain_core.tools import tool

# Database aliases mapping
DATABASE_ALIASES = {
    # Friendly name -> (actual_path, description)
    "alerts": ("data/alerts/alerts.db", "Alert rules and market snapshots"),
    "alerts_db": ("data/alerts/alerts.db", "Alert rules and market snapshots"),
    "alerts_database": ("data/alerts/alerts.db", "Alert rules and market snapshots"),
    "api_usage": ("data/api_rate_manager.db", "API rate limiting and usage tracking"),
    "api_db": ("data/api_rate_manager.db", "API rate limiting and usage tracking"),
    "rate_manager": ("data/api_rate_manager.db", "API rate limiting and usage tracking"),
    "market_data": ("data/market_data.db", "Market data and trading information"),
    "market_db": ("data/market_data.db", "Market data and trading information"),
    "analysis": ("data/analysis/analysis.db", "Analysis results and insights"),
    "analysis_db": ("data/analysis/analysis.db", "Analysis results and insights"),
    "main": ("data/main.db", "Main application database"),
    "default": ("data/main.db", "Main application database")
}

# File type patterns for discovery
FILE_PATTERNS = {
    "strategies": {
        "directory": "data/strategies",
        "extensions": [".json"],
        "description": "Investment strategies"
    },
    "portfolio_snapshots": {
        "directory": "data/portfolioSnapshots", 
        "extensions": [".json"],
        "description": "Portfolio snapshots"
    },
    "subnet_data": {
        "directory": "data/subnetsCurrent",
        "extensions": [".csv"],
        "description": "Current subnet data"
    },
    "subnet_history": {
        "directory": "data/subnetPoolHistPaged",
        "extensions": [".csv"], 
        "description": "Historical subnet data"
    },
    "analysis_data": {
        "directory": "data/analysis",
        "extensions": [".csv", ".json"],
        "description": "Analysis datasets and results"
    },
    "combined_data": {
        "directory": "data/analysis_ready",
        "extensions": [".csv"],
        "description": "Combined and processed datasets"
    },
    "tao_data": {
        "directory": "data/taoHistory",
        "extensions": [".csv"],
        "description": "TAO price history data"
    }
}


@tool
def resolve_database_reference(database_ref: str) -> Dict[str, Any]:
    """
    Resolve a user-friendly database reference to actual database path and info.
    
    Args:
        database_ref: User-friendly database reference (e.g., "alerts", "api usage", "market data")
        
    Returns:
        Dict with resolved database information
    """
    # Normalize the reference
    normalized_ref = database_ref.lower().strip().replace(" ", "_").replace("-", "_")
    
    # Try direct alias match first
    if normalized_ref in DATABASE_ALIASES:
        db_path, description = DATABASE_ALIASES[normalized_ref]
        return {
            "success": True,
            "database_path": db_path,
            "friendly_name": database_ref,
            "description": description,
            "exists": Path(db_path).exists(),
            "alias_used": normalized_ref
        }
    
    # Try partial matching
    for alias, (db_path, description) in DATABASE_ALIASES.items():
        if normalized_ref in alias or alias in normalized_ref:
            return {
                "success": True,
                "database_path": db_path,
                "friendly_name": database_ref,
                "description": description,
                "exists": Path(db_path).exists(),
                "alias_used": alias,
                "match_type": "partial"
            }
    
    # If no match found, return available options
    return {
        "success": False,
        "error": f"Database reference '{database_ref}' not found",
        "available_databases": list(DATABASE_ALIASES.keys()),
        "suggestion": "Try: 'alerts', 'api_usage', 'market_data', 'analysis'"
    }


@tool
def list_available_databases() -> Dict[str, Any]:
    """
    List all available databases with their friendly names and status.
    
    Returns:
        Dict with database information
    """
    databases = []
    
    for alias, (db_path, description) in DATABASE_ALIASES.items():
        path_obj = Path(db_path)
        db_info = {
            "alias": alias,
            "path": db_path,
            "description": description,
            "exists": path_obj.exists(),
            "size_mb": 0,
            "tables": []
        }
        
        if path_obj.exists():
            try:
                db_info["size_mb"] = round(path_obj.stat().st_size / (1024 * 1024), 2)
                # Get table count
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = [row[0] for row in cursor.fetchall()]
                db_info["tables"] = tables
                conn.close()
            except Exception as e:
                db_info["error"] = str(e)
        
        databases.append(db_info)
    
    return {
        "success": True,
        "databases": databases,
        "total_count": len(databases),
        "existing_count": sum(1 for db in databases if db["exists"])
    }


@tool
def resolve_file_reference(file_ref: str, file_type: Optional[str] = None) -> Dict[str, Any]:
    """
    Resolve a user-friendly file reference to actual file path.
    
    Args:
        file_ref: User-friendly file reference (e.g., "latest strategy", "combined data", "portfolio snapshot")
        file_type: Optional file type hint (e.g., "strategies", "portfolio_snapshots")
        
    Returns:
        Dict with resolved file information
    """
    normalized_ref = file_ref.lower().strip()
    
    # Determine file type from reference if not provided
    if not file_type:
        if any(word in normalized_ref for word in ["strategy", "strategies"]):
            file_type = "strategies"
        elif any(word in normalized_ref for word in ["portfolio", "snapshot"]):
            file_type = "portfolio_snapshots"
        elif any(word in normalized_ref for word in ["subnet", "network"]):
            if "history" in normalized_ref or "historical" in normalized_ref:
                file_type = "subnet_history"
            else:
                file_type = "subnet_data"
        elif any(word in normalized_ref for word in ["analysis", "analyze"]):
            file_type = "analysis_data"
        elif any(word in normalized_ref for word in ["combined", "merge"]):
            file_type = "combined_data"
        elif any(word in normalized_ref for word in ["tao", "price"]):
            file_type = "tao_data"
    
    if not file_type or file_type not in FILE_PATTERNS:
        return {
            "success": False,
            "error": f"Could not determine file type for '{file_ref}'",
            "available_types": list(FILE_PATTERNS.keys())
        }
    
    pattern_info = FILE_PATTERNS[file_type]
    directory = Path(pattern_info["directory"])
    
    if not directory.exists():
        return {
            "success": False,
            "error": f"Directory {directory} does not exist",
            "file_type": file_type
        }
    
    # Find matching files
    files = []
    for ext in pattern_info["extensions"]:
        files.extend(directory.glob(f"*{ext}"))
    
    if not files:
        return {
            "success": False,
            "error": f"No {file_type} files found in {directory}",
            "file_type": file_type
        }
    
    # Sort files by modification time (newest first)
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    
    # Handle specific references
    selected_file = None
    if any(word in normalized_ref for word in ["latest", "newest", "recent"]):
        selected_file = files[0]
    elif any(word in normalized_ref for word in ["oldest", "first"]):
        selected_file = files[-1]
    elif len(files) == 1:
        selected_file = files[0]
    else:
        # Try to match filename
        for file in files:
            if any(word in file.stem.lower() for word in normalized_ref.split()):
                selected_file = file
                break
        
        # If no specific match, return the latest
        if not selected_file:
            selected_file = files[0]
    
    return {
        "success": True,
        "file_path": str(selected_file),
        "friendly_name": file_ref,
        "file_type": file_type,
        "description": pattern_info["description"],
        "size_mb": round(selected_file.stat().st_size / (1024 * 1024), 2),
        "modified": datetime.fromtimestamp(selected_file.stat().st_mtime).isoformat(),
        "available_files": [str(f) for f in files[:5]],  # Show first 5 options
        "total_files": len(files)
    }


@tool
def list_files_by_type(file_type: str, limit: int = 10) -> Dict[str, Any]:
    """
    List files of a specific type with friendly information.
    
    Args:
        file_type: Type of files to list (e.g., "strategies", "portfolio_snapshots")
        limit: Maximum number of files to return
        
    Returns:
        Dict with file listing
    """
    if file_type not in FILE_PATTERNS:
        return {
            "success": False,
            "error": f"Unknown file type '{file_type}'",
            "available_types": list(FILE_PATTERNS.keys())
        }
    
    pattern_info = FILE_PATTERNS[file_type]
    directory = Path(pattern_info["directory"])
    
    if not directory.exists():
        return {
            "success": False,
            "error": f"Directory {directory} does not exist",
            "file_type": file_type
        }
    
    # Find all matching files
    files = []
    for ext in pattern_info["extensions"]:
        files.extend(directory.glob(f"*{ext}"))
    
    # Sort by modification time (newest first)
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    
    # Prepare file information
    file_list = []
    for file in files[:limit]:
        file_info = {
            "path": str(file),
            "name": file.name,
            "size_mb": round(file.stat().st_size / (1024 * 1024), 2),
            "modified": datetime.fromtimestamp(file.stat().st_mtime).isoformat(),
            "friendly_name": _generate_friendly_name(file, file_type)
        }
        file_list.append(file_info)
    
    return {
        "success": True,
        "file_type": file_type,
        "description": pattern_info["description"],
        "files": file_list,
        "total_files": len(files),
        "showing": len(file_list)
    }


def _generate_friendly_name(file_path: Path, file_type: str) -> str:
    """Generate a user-friendly name for a file based on its path and type."""
    name = file_path.stem
    
    if file_type == "strategies":
        # Extract strategy type and timestamp if present
        parts = name.split("_")
        if len(parts) >= 3:
            strategy_type = parts[-1]
            return f"{strategy_type.title()} Strategy"
        return "Investment Strategy"
    
    elif file_type == "portfolio_snapshots":
        # Extract date from snapshot name
        if "snapshot" in name:
            parts = name.split("_")
            if len(parts) >= 3:
                date_part = parts[-2] if parts[-2].isdigit() else parts[-1]
                return f"Portfolio Snapshot ({date_part})"
        return "Portfolio Snapshot"
    
    elif file_type in ["subnet_data", "subnet_history"]:
        # Extract subnet number if present
        if "subnet" in name:
            parts = name.split("_")
            for part in parts:
                if part.isdigit():
                    return f"Subnet {part} Data"
        return "Subnet Data"
    
    elif file_type == "combined_data":
        return "Combined Dataset"
    
    elif file_type == "tao_data":
        return "TAO Price Data"
    
    return name.replace("_", " ").title()


@tool
def get_database_suggestions(query: str) -> Dict[str, Any]:
    """
    Get database suggestions based on user query context.
    
    Args:
        query: User's query or context
        
    Returns:
        Dict with suggested databases
    """
    query_lower = query.lower()
    suggestions = []
    
    # Context-based suggestions
    if any(word in query_lower for word in ["alert", "notification", "market", "snapshot"]):
        suggestions.append({
            "alias": "alerts",
            "reason": "Contains alert rules and market snapshots",
            "confidence": "high"
        })
    
    if any(word in query_lower for word in ["api", "rate", "limit", "usage", "call"]):
        suggestions.append({
            "alias": "api_usage", 
            "reason": "Tracks API usage and rate limiting",
            "confidence": "high"
        })
    
    if any(word in query_lower for word in ["market", "trading", "price", "data"]):
        suggestions.append({
            "alias": "market_data",
            "reason": "Contains market and trading data",
            "confidence": "medium"
        })
    
    if any(word in query_lower for word in ["analysis", "analyze", "insight", "report"]):
        suggestions.append({
            "alias": "analysis",
            "reason": "Stores analysis results and insights", 
            "confidence": "medium"
        })
    
    # If no specific context, suggest most commonly used
    if not suggestions:
        suggestions = [
            {"alias": "alerts", "reason": "Most commonly accessed database", "confidence": "low"},
            {"alias": "api_usage", "reason": "Contains system metrics", "confidence": "low"}
        ]
    
    return {
        "success": True,
        "query": query,
        "suggestions": suggestions,
        "all_available": list(DATABASE_ALIASES.keys())
    }


@tool
def suggest_files_for_query(query: str, file_type: str = "all") -> Dict[str, Any]:
    """
    Suggest files based on a natural language query.
    
    Args:
        query: Natural language description of what files are needed
        file_type: Type of files to suggest (csv, json, db, all)
        
    Returns:
        Dict with suggested files and reasoning
    """
    try:
        from pathlib import Path
        
        # Common file patterns based on query keywords
        query_lower = query.lower()
        suggestions = []
        
        # Map query keywords to likely file patterns
        keyword_patterns = {
            'subnet': ['subnet*', '*subnet*'],
            'ohlc': ['*ohlc*', '*OHLC*'],
            'tao': ['*tao*', '*TAO*'],
            'price': ['*price*', '*ohlc*'],
            'history': ['*history*', '*hist*'],
            'current': ['*current*', '*live*'],
            'pool': ['*pool*'],
            'analysis': ['*analysis*', '*analyze*'],
            'combined': ['*combined*', '*merge*'],
            'strategy': ['*strategy*', '*strat*']
        }
        
        # Find matching patterns
        patterns = []
        for keyword, file_patterns in keyword_patterns.items():
            if keyword in query_lower:
                patterns.extend(file_patterns)
        
        # Search for files matching patterns
        data_path = Path("data")
        if data_path.exists():
            for pattern in patterns:
                for file_path in data_path.rglob(pattern):
                    if file_path.is_file():
                        # Filter by file type if specified
                        if file_type != "all":
                            if not file_path.suffix.lower().endswith(f".{file_type}"):
                                continue
                        
                        suggestions.append({
                            "path": str(file_path),
                            "name": file_path.name,
                            "size_mb": round(file_path.stat().st_size / (1024 * 1024), 3),
                            "type": file_path.suffix.lower(),
                            "reason": f"Matches pattern '{pattern}' from query keywords"
                        })
        
        # Remove duplicates and limit results
        seen_paths = set()
        unique_suggestions = []
        for suggestion in suggestions[:20]:  # Limit to 20 results
            if suggestion["path"] not in seen_paths:
                seen_paths.add(suggestion["path"])
                unique_suggestions.append(suggestion)
        
        return {
            "success": True,
            "query": query,
            "file_type": file_type,
            "suggestions": unique_suggestions,
            "total_found": len(unique_suggestions)
        }
        
    except Exception as e:
        return {
            "success": False,
            "query": query,
            "error": str(e)
        }


@tool
def discover_available_files(base_dir: str = "data", include_subdirs: bool = True, file_types: Optional[List[str]] = None, limit: int = 200) -> Dict[str, Any]:
    """Discover files under a base directory with simple metadata.

    Args:
        base_dir: Root directory to scan (default 'data')
        include_subdirs: Recurse into subdirectories
        file_types: Optional list of extensions without dot, e.g. ['csv','json']
        limit: Max files to return
    """
    try:
        file_types = [ft.lower().lstrip('.') for ft in (file_types or ['csv','json'])]
        base = Path(base_dir)
        if not base.exists():
            return {"success": False, "error": f"Base dir not found: {base_dir}"}
        paths = []
        it = base.rglob('*') if include_subdirs else base.glob('*')
        for p in it:
            if p.is_file() and p.suffix.lower().lstrip('.') in file_types:
                paths.append(p)
                if len(paths) >= limit:
                    break
        files = [
            {
                "path": str(p),
                "name": p.name,
                "ext": p.suffix.lstrip('.').lower(),
                "size_kb": round(p.stat().st_size/1024, 2),
                "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(),
                "directory": str(p.parent)
            }
            for p in paths
        ]
        return {"success": True, "files": files, "count": len(files), "base_dir": str(base)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def smart_file_selector(query: str, base_dir: str = "data", include_subdirs: bool = True, top_k: int = 5) -> Dict[str, Any]:
    """Select top-k files matching a natural language query using simple keyword scoring.

    Scoring considers filename and directory keywords, preferring recent files.
    """
    try:
        disc = discover_available_files.invoke({
            "base_dir": base_dir,
            "include_subdirs": include_subdirs,
            "file_types": ["csv","json"],
            "limit": 1000,
        }) if hasattr(discover_available_files, 'invoke') else discover_available_files(base_dir, include_subdirs, ["csv","json"], 1000)
        if not isinstance(disc, dict) or not disc.get("success"):
            return {"success": False, "error": "discovery failed", "details": disc}

        q = query.lower()
        keywords = [w for w in q.replace(',', ' ').replace('-', ' ').split() if len(w) >= 2]

        def score(item: Dict[str, Any]) -> float:
            name = item.get("name", "").lower()
            directory = item.get("directory", "").lower()
            s = 0.0
            for kw in keywords:
                if kw in name:
                    s += 2.0
                if kw in directory:
                    s += 1.0
            # Boost recency
            try:
                ts = datetime.fromisoformat(item.get("modified"))
                age_days = max(0.0, (datetime.now() - ts).total_seconds() / 86400.0)
                s += max(0.0, 2.0 - min(2.0, age_days/7.0))  # up to +2 for recent within ~2 weeks
            except Exception:
                pass
            # Prefer combined/analysis keywords
            if any(k in name for k in ["combined", "analysis", "summary", "ohlc", "subnet"]):
                s += 0.5
            return s

        ranked = sorted(disc.get("files", []), key=score, reverse=True)[:top_k]
        return {"success": True, "query": query, "recommendations": ranked}
    except Exception as e:
        return {"success": False, "error": str(e)}
