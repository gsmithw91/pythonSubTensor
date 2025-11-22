#!/usr/bin/env python3
"""
Tool Validator - Comprehensive validation and testing framework for all tools

Ensures all tools follow standards, have proper documentation, error handling,
and are correctly integrated with LangChain.
"""

from __future__ import annotations
import importlib
import inspect
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable, Tuple
from dataclasses import dataclass
from enum import Enum

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config.logging_config import get_logger

logger = get_logger("tool_validator")

class ToolStatus(Enum):
    """Tool validation status"""
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"
    MISSING = "missing"

@dataclass
class ToolValidationResult:
    """Result of tool validation"""
    name: str
    module: str
    status: ToolStatus
    has_langchain: bool
    has_documentation: bool
    has_error_handling: bool
    has_logging: bool
    has_tests: bool
    functions: List[str]
    langchain_tools: List[str]
    issues: List[str]
    warnings: List[str]
    metadata: Dict[str, Any]

class ToolValidator:
    """Validates and tests tool implementations"""
    
    def __init__(self):
        self.tools_dir = Path(__file__).parent
        self.required_patterns = {
            "documentation": ["\"\"\"", "Core Functions:", "LangChain Tools:"],
            "error_handling": ["try:", "except", "raise"],
            "logging": ["logger", "log_", "get_logger"],
            "langchain": ["@_lc_tool", "from langchain_core.tools import tool"]
        }
        self.validation_results: Dict[str, ToolValidationResult] = {}
    
    def validate_all_tools(self) -> Dict[str, ToolValidationResult]:
        """Validate all tools in the tools directory"""
        tool_files = sorted(self.tools_dir.glob("tools_*.py"))
        
        for tool_file in tool_files:
            if tool_file.name == "tool_validator.py":
                continue
            
            result = self.validate_tool(tool_file)
            self.validation_results[result.name] = result
        
        return self.validation_results
    
    def validate_tool(self, tool_path: Path) -> ToolValidationResult:
        """Validate a single tool file"""
        module_name = tool_path.stem
        
        result = ToolValidationResult(
            name=module_name,
            module=f"tools.{module_name}",
            status=ToolStatus.VALID,
            has_langchain=False,
            has_documentation=False,
            has_error_handling=False,
            has_logging=False,
            has_tests=False,
            functions=[],
            langchain_tools=[],
            issues=[],
            warnings=[],
            metadata={}
        )
        
        try:
            # Read file content
            content = tool_path.read_text()
            
            # Check documentation
            result.has_documentation = self._check_documentation(content)
            if not result.has_documentation:
                result.warnings.append("Missing or incomplete documentation")
            
            # Check error handling
            result.has_error_handling = self._check_error_handling(content)
            if not result.has_error_handling:
                result.warnings.append("Limited error handling detected")
            
            # Check logging
            result.has_logging = self._check_logging(content)
            if not result.has_logging:
                result.warnings.append("No logging implementation found")
            
            # Check LangChain integration
            result.has_langchain = self._check_langchain(content)
            
            # Import and inspect module
            try:
                module = importlib.import_module(f"tools.{module_name}")
                result.functions = self._get_public_functions(module)
                result.langchain_tools = self._get_langchain_tools(module)
                result.metadata = self._extract_metadata(module)
                
                # Validate function signatures
                self._validate_functions(module, result)
                
            except ImportError as e:
                result.issues.append(f"Failed to import: {e}")
                result.status = ToolStatus.ERROR
            
            # Check for tests
            test_file = project_root / "tests" / f"test_{module_name}.py"
            result.has_tests = test_file.exists()
            if not result.has_tests:
                result.warnings.append("No test file found")
            
            # Determine overall status
            if result.issues:
                result.status = ToolStatus.ERROR
            elif result.warnings:
                result.status = ToolStatus.WARNING
            else:
                result.status = ToolStatus.VALID
                
        except Exception as e:
            result.issues.append(f"Validation error: {e}")
            result.status = ToolStatus.ERROR
        
        return result
    
    def _check_documentation(self, content: str) -> bool:
        """Check if tool has proper documentation"""
        for pattern in self.required_patterns["documentation"]:
            if pattern not in content:
                return False
        return True
    
    def _check_error_handling(self, content: str) -> bool:
        """Check if tool has error handling"""
        error_patterns = self.required_patterns["error_handling"]
        return sum(1 for p in error_patterns if p in content) >= 2
    
    def _check_logging(self, content: str) -> bool:
        """Check if tool has logging"""
        for pattern in self.required_patterns["logging"]:
            if pattern in content:
                return True
        return False
    
    def _check_langchain(self, content: str) -> bool:
        """Check if tool has LangChain integration"""
        for pattern in self.required_patterns["langchain"]:
            if pattern in content:
                return True
        return False
    
    def _get_public_functions(self, module: Any) -> List[str]:
        """Get all public functions from module"""
        functions = []
        for name, obj in inspect.getmembers(module):
            if (inspect.isfunction(obj) and 
                not name.startswith("_") and 
                obj.__module__ == module.__name__):
                functions.append(name)
        return sorted(functions)
    
    def _get_langchain_tools(self, module: Any) -> List[str]:
        """Get LangChain tool functions from module"""
        tools = []
        for name, obj in inspect.getmembers(module):
            if (inspect.isfunction(obj) and 
                hasattr(obj, "__wrapped__") and
                hasattr(obj, "name")):
                tools.append(name)
        return sorted(tools)
    
    def _extract_metadata(self, module: Any) -> Dict[str, Any]:
        """Extract metadata from module docstring"""
        metadata = {}
        if module.__doc__:
            doc = module.__doc__
            
            # Extract Type, Status, Priority, Used by
            for line in doc.split("\n"):
                if "Type:" in line:
                    metadata["type"] = line.split("Type:")[1].strip()
                elif "Status:" in line:
                    metadata["status"] = line.split("Status:")[1].strip()
                elif "Priority:" in line:
                    metadata["priority"] = line.split("Priority:")[1].strip()
                elif "Used by:" in line:
                    metadata["used_by"] = [x.strip() for x in line.split("Used by:")[1].split(",")]
        
        return metadata
    
    def _validate_functions(self, module: Any, result: ToolValidationResult):
        """Validate function signatures and implementations"""
        for func_name in result.functions:
            try:
                func = getattr(module, func_name)
                sig = inspect.signature(func)
                
                # Check for type hints
                if not sig.return_annotation or sig.return_annotation == inspect._empty:
                    result.warnings.append(f"{func_name}: Missing return type hint")
                
                for param_name, param in sig.parameters.items():
                    if param.annotation == inspect._empty and param_name != "self":
                        result.warnings.append(f"{func_name}: Parameter '{param_name}' missing type hint")
                
                # Check docstring
                if not func.__doc__:
                    result.warnings.append(f"{func_name}: Missing docstring")
                    
            except Exception as e:
                result.issues.append(f"{func_name}: Validation failed - {e}")
    
    def generate_report(self) -> str:
        """Generate validation report"""
        if not self.validation_results:
            return "No validation results available. Run validate_all_tools() first."
        
        report = []
        report.append("=" * 80)
        report.append("TOOL VALIDATION REPORT")
        report.append("=" * 80)
        report.append("")
        
        # Summary
        total = len(self.validation_results)
        valid = sum(1 for r in self.validation_results.values() if r.status == ToolStatus.VALID)
        warnings = sum(1 for r in self.validation_results.values() if r.status == ToolStatus.WARNING)
        errors = sum(1 for r in self.validation_results.values() if r.status == ToolStatus.ERROR)
        
        report.append("SUMMARY")
        report.append("-" * 40)
        report.append(f"Total Tools: {total}")
        report.append(f"✅ Valid: {valid}")
        report.append(f"⚠️  Warnings: {warnings}")
        report.append(f"❌ Errors: {errors}")
        report.append("")
        
        # Detailed results
        report.append("DETAILED RESULTS")
        report.append("-" * 40)
        
        for name, result in sorted(self.validation_results.items()):
            status_icon = {
                ToolStatus.VALID: "✅",
                ToolStatus.WARNING: "⚠️",
                ToolStatus.ERROR: "❌",
                ToolStatus.MISSING: "❓"
            }[result.status]
            
            report.append(f"\n{status_icon} {name}")
            report.append(f"   Status: {result.status.value}")
            report.append(f"   Functions: {len(result.functions)}")
            report.append(f"   LangChain Tools: {len(result.langchain_tools)}")
            
            # Checklist
            checks = []
            checks.append("✓ Documentation" if result.has_documentation else "✗ Documentation")
            checks.append("✓ Error Handling" if result.has_error_handling else "✗ Error Handling")
            checks.append("✓ Logging" if result.has_logging else "✗ Logging")
            checks.append("✓ LangChain" if result.has_langchain else "✗ LangChain")
            checks.append("✓ Tests" if result.has_tests else "✗ Tests")
            report.append(f"   Checks: {', '.join(checks)}")
            
            if result.metadata:
                report.append(f"   Metadata: {result.metadata}")
            
            if result.issues:
                report.append("   Issues:")
                for issue in result.issues:
                    report.append(f"      - {issue}")
            
            if result.warnings:
                report.append("   Warnings:")
                for warning in result.warnings:
                    report.append(f"      - {warning}")
        
        report.append("")
        report.append("=" * 80)
        
        return "\n".join(report)
    
    def export_results(self, output_path: Optional[Path] = None) -> Path:
        """Export validation results to JSON"""
        if not output_path:
            output_path = Path("tool_validation_results.json")
        
        results_dict = {}
        for name, result in self.validation_results.items():
            results_dict[name] = {
                "module": result.module,
                "status": result.status.value,
                "has_langchain": result.has_langchain,
                "has_documentation": result.has_documentation,
                "has_error_handling": result.has_error_handling,
                "has_logging": result.has_logging,
                "has_tests": result.has_tests,
                "functions_count": len(result.functions),
                "langchain_tools_count": len(result.langchain_tools),
                "issues": result.issues,
                "warnings": result.warnings,
                "metadata": result.metadata
            }
        
        with open(output_path, "w") as f:
            json.dump(results_dict, f, indent=2)
        
        return output_path
    
    def fix_common_issues(self, tool_name: str, dry_run: bool = True) -> List[str]:
        """Suggest or apply fixes for common issues"""
        fixes = []
        
        if tool_name not in self.validation_results:
            return ["Tool not found in validation results"]
        
        result = self.validation_results[tool_name]
        tool_path = self.tools_dir / f"{tool_name}.py"
        
        if not tool_path.exists():
            return ["Tool file not found"]
        
        # Suggest fixes
        if not result.has_documentation:
            fixes.append("Add comprehensive documentation with Core Functions and LangChain Tools lists")
        
        if not result.has_error_handling:
            fixes.append("Add try-except blocks around critical operations")
        
        if not result.has_logging:
            fixes.append("Add logging with get_logger() and log important operations")
        
        if not result.has_langchain and result.functions:
            fixes.append("Add @_lc_tool decorators to expose functions as LangChain tools")
        
        if not result.has_tests:
            fixes.append(f"Create tests/test_{tool_name}.py with unit tests")
        
        if not dry_run:
            # Apply automatic fixes where possible
            # This would require more complex code modification logic
            fixes.append("(Automatic fixes not implemented - manual intervention required)")
        
        return fixes


def main():
    """Run tool validation"""
    validator = ToolValidator()
    
    print("Validating all tools...")
    results = validator.validate_all_tools()
    
    print("\n" + validator.generate_report())
    
    # Export results
    output_path = validator.export_results()
    print(f"\nResults exported to: {output_path}")
    
    # Show tools needing attention
    tools_with_issues = [name for name, r in results.items() 
                        if r.status in [ToolStatus.ERROR, ToolStatus.WARNING]]
    
    if tools_with_issues:
        print("\nTools needing attention:")
        for tool_name in tools_with_issues:
            print(f"  - {tool_name}")
            fixes = validator.fix_common_issues(tool_name)
            for fix in fixes:
                print(f"      → {fix}")


if __name__ == "__main__":
    main()
