#!/usr/bin/env python3
"""
Tool Enhancement Script - Apply .md documentation to actual tool files

This script demonstrates the documentation-driven tool enhancement system
by reading .md specifications and updating tool files accordingly.
"""

import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.tools_tool_factory import ToolEnhancer, ToolSpecParser

def main():
    """Main enhancement workflow."""
    print("🔧 BITTENSOR TOOL ENHANCEMENT SYSTEM")
    print("====================================")
    print("Reading .md specifications and enhancing tool files...")
    print()
    
    # Initialize enhancer
    enhancer = ToolEnhancer()
    
    # Get list of documented tools
    docs_dir = project_root / "tools" / "tool_docs"
    if not docs_dir.exists():
        print("❌ Tool docs directory not found")
        return 1
    
    # Find documented tools
    md_files = list(docs_dir.glob("*.md"))
    tool_specs = [f for f in md_files if f.stem not in ['TOOL_TEMPLATE']]
    
    print(f"📋 Found {len(tool_specs)} documented tools:")
    for spec_file in tool_specs:
        print(f"   • {spec_file.stem}")
    print()
    
    # Test parser on one tool first
    if tool_specs:
        test_tool = tool_specs[0].stem
        print(f"🔍 Testing parser on {test_tool}...")
        
        parser = ToolSpecParser()
        spec = parser.parse_tool_spec(str(tool_specs[0]))
        
        if spec:
            print(f"✅ Successfully parsed {test_tool} specification:")
            print(f"   • Type: {spec.type}")
            print(f"   • Status: {spec.status}")
            print(f"   • Core Functions: {len(spec.core_functions)}")
            print(f"   • LangChain Tools: {len(spec.langchain_tools)}")
            print(f"   • Agent Integration: {len(spec.agent_integration.get('used_by', []))} agents")
            print()
        else:
            print(f"❌ Failed to parse {test_tool}")
            return 1
    
    # Demonstrate enhancement on documented tools
    if tool_specs:
        print(f"🔧 Applying enhancements to all documented tools...")
        print()
        
        success_count = 0
        total_count = len(tool_specs)
        
        for spec_file in tool_specs:
            tool_name = spec_file.stem
            print(f"🔄 Processing {tool_name}...")
            
            # Check if tool file exists
            tool_file = project_root / "tools" / f"{tool_name}.py"
            if not tool_file.exists():
                print(f"   ⚠️  Tool file not found: {tool_file}")
                continue
                
            # Apply enhancement
            if enhancer.enhance_tool_from_spec(tool_name):
                success_count += 1
                print(f"   ✅ Successfully enhanced {tool_name}")
            else:
                print(f"   ❌ Failed to enhance {tool_name}")
            print()
    
    # Show integration analysis
    print("🔗 TOOL INTEGRATION ANALYSIS")
    print("=============================")
    
    # Count tool usage across agents
    agents_dir = project_root / "agents"
    if agents_dir.exists():
        agent_files = list(agents_dir.glob("*_agent.py"))
        tool_usage = {}
        
        for spec_file in tool_specs:
            tool_name = spec_file.stem
            usage_count = 0
            
            for agent_file in agent_files:
                try:
                    with open(agent_file, 'r') as f:
                        content = f.read()
                        if tool_name in content:
                            usage_count += 1
                except:
                    continue
            
            tool_usage[tool_name] = usage_count
        
        print(f"📊 Tool Usage Across Agents:")
        for tool_name, usage in sorted(tool_usage.items(), key=lambda x: x[1], reverse=True):
            print(f"   • {tool_name}: used by {usage} agents")
        print()
    
    # Summary of capabilities
    total_functions = 0
    total_langchain_tools = 0
    
    parser = ToolSpecParser()
    for spec_file in tool_specs:
        spec = parser.parse_tool_spec(str(spec_file))
        if spec:
            total_functions += len(spec.core_functions)
            total_langchain_tools += len(spec.langchain_tools)
    
    print("📈 TOOL SYSTEM CAPABILITIES SUMMARY")
    print("===================================")
    print(f"   • Total tools documented: {len(tool_specs)}")
    print(f"   • Total core functions: {total_functions}")
    print(f"   • Total LangChain tools: {total_langchain_tools}")
    print(f"   • Average functions per tool: {total_functions/len(tool_specs):.1f}")
    print(f"   • Average LangChain tools per module: {total_langchain_tools/len(tool_specs):.1f}")
    print()
    
    print("🎉 DOCUMENTATION-DRIVEN TOOL SYSTEM READY")
    print("==========================================")
    print("The system now provides:")
    print("• Comprehensive tool documentation with standardized format")
    print("• Enhanced module docstrings with function catalogs")
    print("• Agent integration analysis and usage tracking")
    print("• Documentation-driven enhancement capabilities")
    print("• Automated synchronization between docs and implementation")
    print()
    print("Tool enhancement completed successfully!")
    print(f"Enhanced {success_count}/{total_count} documented tools")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
