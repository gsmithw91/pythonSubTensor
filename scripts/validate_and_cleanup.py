#!/usr/bin/env python3
"""
Validate and Cleanup Script - Run validation and cleanup operations for the codebase
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.tool_validator import ToolValidator
from typing import List, Dict, Any
import argparse
import json

def run_tool_validation(export_json: bool = True, fix_issues: bool = False) -> Dict[str, Any]:
    """Run comprehensive tool validation"""
    print("🔍 Starting Tool Validation...")
    print("=" * 60)
    
    validator = ToolValidator()
    results = validator.validate_all_tools()
    
    # Print report
    print(validator.generate_report())
    
    # Export results if requested
    if export_json:
        output_path = validator.export_results(Path("validation_results.json"))
        print(f"\n📄 Results exported to: {output_path}")
    
    # Show summary
    total = len(results)
    valid = sum(1 for r in results.values() if r.status.value == "valid")
    warnings = sum(1 for r in results.values() if r.status.value == "warning")
    errors = sum(1 for r in results.values() if r.status.value == "error")
    
    print("\n📊 Summary:")
    print(f"  Total Tools: {total}")
    print(f"  ✅ Valid: {valid} ({valid/total*100:.1f}%)")
    print(f"  ⚠️  Warnings: {warnings} ({warnings/total*100:.1f}%)")
    print(f"  ❌ Errors: {errors} ({errors/total*100:.1f}%)")
    
    # Show tools needing attention
    tools_with_issues = [(name, r) for name, r in results.items() 
                        if r.status.value in ["error", "warning"]]
    
    if tools_with_issues:
        print("\n🔧 Tools Needing Attention:")
        for tool_name, result in tools_with_issues:
            status_icon = "❌" if result.status.value == "error" else "⚠️"
            print(f"\n  {status_icon} {tool_name}")
            
            if fix_issues:
                fixes = validator.fix_common_issues(tool_name, dry_run=True)
                for fix in fixes:
                    print(f"      → {fix}")
    
    return {
        "total": total,
        "valid": valid,
        "warnings": warnings,
        "errors": errors,
        "tools_with_issues": [name for name, _ in tools_with_issues]
    }

def find_duplicate_files() -> List[tuple]:
    """Find duplicate and legacy files that should be consolidated"""
    print("\n🔍 Finding Duplicate Files...")
    print("=" * 60)
    
    duplicates = []
    tools_dir = project_root / "tools"
    
    # Known duplicates to check
    duplicate_patterns = [
        ("dataloader.py", "tools_dataloader.py"),
        ("tools_db_generic.py", "tools_database.py"),
        ("stakeTools.py", "tools_stake_enhanced.py"),
        ("subnetTools.py", "tools_subnet.py"),
        ("taoTools.py", "tools_tao.py"),
    ]
    
    for old_name, new_name in duplicate_patterns:
        old_path = tools_dir / old_name
        new_path = tools_dir / new_name
        
        if old_path.exists() and new_path.exists():
            duplicates.append((old_name, new_name, "Both exist - consolidate"))
            print(f"  ⚠️  {old_name} → {new_name} (consolidate)")
        elif old_path.exists() and not new_path.exists():
            duplicates.append((old_name, new_name, "Rename to new pattern"))
            print(f"  📝 {old_name} → {new_name} (rename)")
    
    # Check for service duplicates
    services_dir = project_root / "services"
    service_duplicates = [
        ("discord/discord_bot_service.py", "discord/discord_bot_service_enhanced.py"),
    ]
    
    for old_name, new_name in service_duplicates:
        old_path = services_dir / old_name
        new_path = services_dir / new_name
        
        if old_path.exists() and new_path.exists():
            duplicates.append((old_name, new_name, "Service duplicate"))
            print(f"  ⚠️  services/{old_name} → services/{new_name} (consolidate)")
    
    if not duplicates:
        print("  ✅ No duplicate files found!")
    
    return duplicates

def check_service_implementations() -> Dict[str, List[str]]:
    """Check which services implement BaseService interface"""
    print("\n🔍 Checking Service Implementations...")
    print("=" * 60)
    
    from services.service_registry import get_service_registry
    
    registry = get_service_registry()
    all_services = registry.get_all_services()
    
    results = {
        "compliant": [],
        "partial": [],
        "missing": []
    }
    
    for service_name, service_info in all_services.items():
        try:
            # Try to import the service
            import importlib
            module = importlib.import_module(service_info.module_path)
            service_class = getattr(module, service_info.class_name, None)
            
            if service_class:
                # Check for BaseService methods
                has_start = hasattr(service_class, 'start')
                has_stop = hasattr(service_class, 'stop')
                has_health = hasattr(service_class, 'health_check')
                has_metrics = hasattr(service_class, 'get_metrics')
                
                if all([has_start, has_stop, has_health, has_metrics]):
                    results["compliant"].append(service_name)
                    print(f"  ✅ {service_name}: Fully compliant")
                elif any([has_start, has_stop, has_health, has_metrics]):
                    results["partial"].append(service_name)
                    missing = []
                    if not has_start: missing.append("start")
                    if not has_stop: missing.append("stop")
                    if not has_health: missing.append("health_check")
                    if not has_metrics: missing.append("get_metrics")
                    print(f"  ⚠️  {service_name}: Missing {', '.join(missing)}")
                else:
                    results["missing"].append(service_name)
                    print(f"  ❌ {service_name}: No BaseService methods")
            else:
                results["missing"].append(service_name)
                print(f"  ❌ {service_name}: Class not found")
                
        except Exception as e:
            results["missing"].append(service_name)
            print(f"  ❌ {service_name}: Import failed - {e}")
    
    print(f"\n📊 Service Summary:")
    print(f"  Compliant: {len(results['compliant'])}/{len(all_services)}")
    print(f"  Partial: {len(results['partial'])}/{len(all_services)}")
    print(f"  Missing: {len(results['missing'])}/{len(all_services)}")
    
    return results

def generate_cleanup_tasks() -> List[Dict[str, str]]:
    """Generate specific cleanup tasks based on validation results"""
    print("\n📝 Generating Cleanup Tasks...")
    print("=" * 60)
    
    tasks = []
    
    # Run validation
    validator = ToolValidator()
    results = validator.validate_all_tools()
    
    # Find duplicates
    duplicates = find_duplicate_files()
    
    # Check services
    service_results = check_service_implementations()
    
    # Generate tasks for tools
    for name, result in results.items():
        if result.status.value == "error":
            tasks.append({
                "priority": "high",
                "type": "tool",
                "target": name,
                "action": f"Fix errors in {name}",
                "issues": result.issues
            })
        elif result.status.value == "warning":
            tasks.append({
                "priority": "medium",
                "type": "tool",
                "target": name,
                "action": f"Address warnings in {name}",
                "issues": result.warnings
            })
    
    # Generate tasks for duplicates
    for old_name, new_name, action in duplicates:
        tasks.append({
            "priority": "high",
            "type": "duplicate",
            "target": old_name,
            "action": f"Consolidate {old_name} into {new_name}",
            "issues": [action]
        })
    
    # Generate tasks for services
    for service_name in service_results["missing"]:
        tasks.append({
            "priority": "high",
            "type": "service",
            "target": service_name,
            "action": f"Implement BaseService interface for {service_name}",
            "issues": ["Missing BaseService implementation"]
        })
    
    for service_name in service_results["partial"]:
        tasks.append({
            "priority": "medium",
            "type": "service",
            "target": service_name,
            "action": f"Complete BaseService implementation for {service_name}",
            "issues": ["Partial BaseService implementation"]
        })
    
    # Sort by priority
    priority_order = {"high": 0, "medium": 1, "low": 2}
    tasks.sort(key=lambda x: priority_order.get(x["priority"], 3))
    
    # Print tasks
    print(f"\n📋 Generated {len(tasks)} Cleanup Tasks:\n")
    
    for i, task in enumerate(tasks, 1):
        priority_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(task["priority"], "⚪")
        print(f"{i}. {priority_icon} [{task['type'].upper()}] {task['action']}")
        for issue in task["issues"][:3]:  # Show first 3 issues
            print(f"     - {issue}")
        if len(task["issues"]) > 3:
            print(f"     ... and {len(task['issues']) - 3} more issues")
    
    return tasks

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Validate and cleanup Bittensor codebase")
    parser.add_argument("--validate", action="store_true", help="Run tool validation")
    parser.add_argument("--duplicates", action="store_true", help="Find duplicate files")
    parser.add_argument("--services", action="store_true", help="Check service implementations")
    parser.add_argument("--tasks", action="store_true", help="Generate cleanup tasks")
    parser.add_argument("--all", action="store_true", help="Run all checks")
    parser.add_argument("--export", action="store_true", help="Export results to JSON")
    parser.add_argument("--fix", action="store_true", help="Show fix suggestions")
    
    args = parser.parse_args()
    
    # Default to all if no specific option
    if not any([args.validate, args.duplicates, args.services, args.tasks, args.all]):
        args.all = True
    
    print("\n🧹 Bittensor Codebase Validation & Cleanup")
    print("=" * 60)
    
    results = {}
    
    if args.validate or args.all:
        results["validation"] = run_tool_validation(args.export, args.fix)
    
    if args.duplicates or args.all:
        results["duplicates"] = find_duplicate_files()
    
    if args.services or args.all:
        results["services"] = check_service_implementations()
    
    if args.tasks or args.all:
        results["tasks"] = generate_cleanup_tasks()
    
    # Export comprehensive results if requested
    if args.export and args.all:
        with open("cleanup_analysis.json", "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\n📄 Complete analysis exported to: cleanup_analysis.json")
    
    print("\n✨ Validation and analysis complete!")
    print("\nNext steps:")
    print("1. Review the CLEANUP_PLAN.md for detailed implementation guide")
    print("2. Start with high-priority tasks identified above")
    print("3. Run this script regularly to track progress")
    print("\nFor service management, the new endpoints are ready at:")
    print("  /api/services/lifecycle/*")

if __name__ == "__main__":
    main()
