#!/usr/bin/env python3
"""
Data Manager Agent CLI Runner
Interactive interface for centralized data folder management
"""

import sys
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def main():
    parser = argparse.ArgumentParser(description="Data Manager Agent - Centralized Data Folder Management")
    parser.add_argument("--discover", action="store_true", help="Discover all files in data folder")
    parser.add_argument("--catalog", action="store_true", help="Create comprehensive data catalog")
    parser.add_argument("--stats", action="store_true", help="Show data folder statistics")
    parser.add_argument("--validate", action="store_true", help="Validate file integrity")
    parser.add_argument("--cleanup", action="store_true", help="Suggest file cleanup")
    parser.add_argument("--backup", action="store_true", help="Backup important files")
    
    args = parser.parse_args()
    
    # Import after path setup
    from agents.data_manager_agent import run_data_manager_agent
    from tools.tools_data_manager import (
        discover_all_files, create_data_catalog, get_data_statistics,
        validate_file_integrity, suggest_file_cleanup, backup_important_files
    )
    
    if args.discover:
        print("🔍 Discovering all files in data folder...")
        result = discover_all_files.invoke({})
        if result["success"]:
            stats = result["statistics"]
            print(f"✅ Found {stats['total_files']} files ({stats['total_size_mb']} MB)")
            print(f"📁 {stats['directories_scanned']} directories, {stats['file_types_found']} file types")
        else:
            print(f"❌ Discovery failed: {result['error']}")
        return
    
    if args.catalog:
        print("📚 Creating comprehensive data catalog...")
        result = create_data_catalog.invoke({})
        if result["success"]:
            print(f"✅ Catalog created: {result['catalog_path']}")
            print(f"📊 {result['total_files']} files, {result['total_size_mb']} MB")
        else:
            print(f"❌ Catalog creation failed: {result['error']}")
        return
    
    if args.stats:
        print("📊 Calculating data folder statistics...")
        result = get_data_statistics.invoke({})
        if result["success"]:
            overview = result["overview"]
            print(f"✅ Statistics calculated:")
            print(f"   📁 Total files: {overview['total_files']}")
            print(f"   💾 Total size: {overview['total_size_mb']} MB")
            print(f"   🗂️ File types: {overview['file_types']}")
            print(f"   📂 Directories: {overview['directories']}")
        else:
            print(f"❌ Statistics calculation failed: {result['error']}")
        return
    
    if args.validate:
        print("🔍 Validating file integrity...")
        result = validate_file_integrity.invoke({})
        if result["success"]:
            summary = result["summary"]
            print(f"✅ Validation complete:")
            print(f"   ✅ Valid files: {summary['valid_files']}")
            print(f"   ❌ Invalid files: {summary['invalid_files']}")
            print(f"   ⚠️ Files with warnings: {summary['files_with_warnings']}")
        else:
            print(f"❌ Validation failed: {result['error']}")
        return
    
    if args.cleanup:
        print("🧹 Analyzing files for cleanup suggestions...")
        result = suggest_file_cleanup.invoke({})
        if result["success"]:
            summary = result["summary"]
            print(f"✅ Cleanup analysis complete:")
            print(f"   📅 Old files: {summary['old_files_count']} ({summary['old_files_size_mb']} MB)")
            print(f"   📦 Large files: {summary['large_files_count']} ({summary['large_files_size_mb']} MB)")
            print(f"   📄 Empty files: {summary['empty_files_count']}")
            print(f"   🔄 Potential duplicates: {summary['potential_duplicate_groups']} groups")
        else:
            print(f"❌ Cleanup analysis failed: {result['error']}")
        return
    
    if args.backup:
        print("💾 Backing up important files...")
        result = backup_important_files.invoke({})
        if result["success"]:
            print(f"✅ Backup complete:")
            print(f"   📁 Backup directory: {result['backup_directory']}")
            print(f"   📄 Files backed up: {result['files_backed_up']}")
            print(f"   💾 Total size: {result['total_size_mb']} MB")
        else:
            print(f"❌ Backup failed: {result['error']}")
        return
    
    # Run interactive mode if no specific command
    run_data_manager_agent()

if __name__ == "__main__":
    main()
