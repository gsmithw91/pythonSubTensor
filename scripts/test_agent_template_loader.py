#!/usr/bin/env python3
"""
Test script for the Agent Template Loader
=========================================
Demonstrates how to use the agent template loader to extract system templates
from agent documentation files.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.agent_template_loader import AgentTemplateLoader, get_system_template, list_available_agents

def main():
    print("🎯 AGENT TEMPLATE LOADER TEST")
    print("=" * 50)
    
    # Initialize the loader
    loader = AgentTemplateLoader()
    
    # List available agents
    agents = loader.list_available_agents()
    print(f"📋 Found {len(agents)} documented agents:")
    for agent in agents:
        print(f"   • {agent}")
    
    print("\n" + "=" * 50)
    
    # Test loading a specific agent template
    test_agent = "stake_agent"
    print(f"🔍 Loading template for {test_agent}...")
    
    try:
        template = loader.load_agent_template(test_agent)
        
        print(f"\n📊 Template Analysis for {test_agent}:")
        print(f"   • Agent Name: {template['agent_name']}")
        print(f"   • Type: {template['metadata'].get('type', 'Unknown')}")
        print(f"   • Status: {template['metadata'].get('status', 'Unknown')}")
        print(f"   • Priority: {template['metadata'].get('priority', 'Unknown')}")
        print(f"   • Capabilities: {len(template['capabilities'])}")
        print(f"   • Tools: {len(template['tools'])}")
        print(f"   • Guidelines: {len(template['system_prompt_guidelines'])}")
        
        print(f"\n🎯 Core Capabilities:")
        for i, capability in enumerate(template['capabilities'][:3], 1):
            print(f"   {i}. {capability}")
        if len(template['capabilities']) > 3:
            print(f"   ... and {len(template['capabilities']) - 3} more")
        
        print(f"\n🔧 Available Tools:")
        for i, tool in enumerate(template['tools'][:3], 1):
            print(f"   {i}. {tool['name']}: {tool['description']}")
        if len(template['tools']) > 3:
            print(f"   ... and {len(template['tools']) - 3} more")
        
        print(f"\n📝 System Template Preview:")
        print("-" * 50)
        print(template['system_template'][:800] + "...")
        print("-" * 50)
        
    except Exception as e:
        print(f"❌ Error loading template: {e}")
    
    print("\n" + "=" * 50)
    
    # Test convenience functions
    print("🚀 Testing convenience functions...")
    
    try:
        # Test get_system_template function
        system_template = get_system_template("analysis_agent")
        print(f"✅ get_system_template() - Generated {len(system_template)} character template")
        
        # Test list_available_agents function
        available_agents = list_available_agents()
        print(f"✅ list_available_agents() - Found {len(available_agents)} agents")
        
        # Test capabilities extraction
        capabilities = loader.get_agent_capabilities("strategy_agent")
        print(f"✅ get_agent_capabilities() - Found {len(capabilities)} capabilities")
        
        # Test tools extraction
        tools = loader.get_agent_tools("orchestrator_agent")
        print(f"✅ get_agent_tools() - Found {len(tools)} tools")
        
    except Exception as e:
        print(f"❌ Error testing convenience functions: {e}")
    
    print("\n🎉 Agent Template Loader Test Complete!")
    print("Ready to use .md files as system templates for agents.")

if __name__ == "__main__":
    main()
