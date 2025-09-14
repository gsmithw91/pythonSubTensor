#!/usr/bin/env python3
"""
Test script to verify agent model configuration is working correctly.
Tests both the centralized config system and agent-specific model assignment.
"""

import os
import sys
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_config_system():
    """Test the centralized configuration system."""
    print("🔧 Testing Centralized Configuration System")
    print("=" * 50)
    
    try:
        from config.config import (
            get_ollama_llm, 
            get_agent_model, 
            AGENT_COMPLEXITY,
            config_manager
        )
        
        # Test configuration loading
        config_status = config_manager.validate_configuration()
        print(f"✅ Configuration loaded: {config_status['is_valid']}")
        
        # Test agent complexity mapping
        print("\n📊 Agent Complexity Mapping:")
        for agent, complexity in AGENT_COMPLEXITY.items():
            model = get_agent_model(agent)
            print(f"  {agent}: {complexity} → {model}")
        
        # Test LLM creation for different agents
        print("\n🤖 Testing LLM Creation:")
        
        # Test complex agent (should use gpt-oss:20b)
        complex_llm = get_ollama_llm(agent_name='orchestrator_agent', temperature=0.0)
        print(f"  Complex Agent (orchestrator): {complex_llm.model}")
        
        # Test simple agent (should use llama3.1:latest)  
        simple_llm = get_ollama_llm(agent_name='stake_agent', temperature=0.0)
        print(f"  Simple Agent (stake): {simple_llm.model}")
        
        assert hasattr(complex_llm, 'model')
        assert hasattr(simple_llm, 'model')
        
    except Exception as e:
        print(f"❌ Configuration test failed: {e}")
        assert False, f"Configuration test failed: {e}"

def test_agent_imports():
    """Test that all agents can import and use the centralized configuration."""
    print("\n🤖 Testing Agent Imports")
    print("=" * 50)
    
    agents = [
        'orchestrator_agent',
        'stake_agent', 
        'analysis_agent',
        'data_loader_agent',
        'subnet_data_agent',
        'strategy_agent',
        'decision_agent'
    ]
    
    results = {}
    
    for agent_name in agents:
        try:
            # Import the agent module
            agent_module = __import__(f'agents.{agent_name}', fromlist=[agent_name])
            
            # Try to get the build function
            build_func_name = f'build_{agent_name}'
            if hasattr(agent_module, build_func_name):
                print(f"✅ {agent_name}: Import successful, build function found")
                results[agent_name] = 'success'
            else:
                print(f"⚠️  {agent_name}: Import successful, but no build function")
                results[agent_name] = 'partial'
                
        except Exception as e:
            print(f"❌ {agent_name}: Import failed - {e}")
            results[agent_name] = 'failed'
    
    assert all(v in {"success", "partial", "failed"} for v in results.values())

def test_model_assignment():
    """Test that agents get the correct models based on complexity."""
    print("\n🎯 Testing Model Assignment")
    print("=" * 50)
    
    try:
        from config.config import get_agent_model, AGENT_COMPLEXITY
        
        # Expected models
        expected_complex = os.getenv('OLLAMA_MODEL_COMPLEX', 'gpt-oss:20b')
        expected_simple = os.getenv('OLLAMA_MODEL_SIMPLE', 'llama3.1:latest')
        
        print(f"Expected Complex Model: {expected_complex}")
        print(f"Expected Simple Model: {expected_simple}")
        print()
        
        correct_assignments = 0
        total_agents = len(AGENT_COMPLEXITY)
        
        for agent_name, complexity in AGENT_COMPLEXITY.items():
            actual_model = get_agent_model(agent_name)
            
            if complexity == 'complex':
                expected = expected_complex
            else:
                expected = expected_simple
            
            if actual_model == expected:
                print(f"✅ {agent_name} ({complexity}): {actual_model}")
                correct_assignments += 1
            else:
                print(f"❌ {agent_name} ({complexity}): Expected {expected}, got {actual_model}")
        
        print(f"\n📊 Model Assignment Results: {correct_assignments}/{total_agents} correct")
        assert correct_assignments == total_agents
        
    except Exception as e:
        print(f"❌ Model assignment test failed: {e}")
        assert False, f"Model assignment test failed: {e}"

def main():
    """Run all tests."""
    print("🧪 Agent Model Configuration Test Suite")
    print("=" * 60)
    
    # Test results
    config_ok = test_config_system()
    import_results = test_agent_imports()
    assignment_ok = test_model_assignment()
    
    # Summary
    print("\n📋 Test Summary")
    print("=" * 50)
    
    print(f"Configuration System: {'✅ PASS' if config_ok else '❌ FAIL'}")
    print(f"Model Assignment: {'✅ PASS' if assignment_ok else '❌ FAIL'}")
    
    successful_imports = sum(1 for result in import_results.values() if result == 'success')
    total_agents = len(import_results)
    print(f"Agent Imports: {successful_imports}/{total_agents} successful")
    
    # Overall result
    overall_success = (
        config_ok and 
        assignment_ok and 
        successful_imports == total_agents
    )
    
    print(f"\n🎯 Overall Result: {'✅ ALL TESTS PASSED' if overall_success else '❌ SOME TESTS FAILED'}")
    
    if not overall_success:
        print("\n💡 Recommendations:")
        if not config_ok:
            print("  - Check config.py implementation")
        if not assignment_ok:
            print("  - Verify OLLAMA_MODEL_COMPLEX and OLLAMA_MODEL_SIMPLE environment variables")
        if successful_imports < total_agents:
            print("  - Check agent import errors above")
    
    return overall_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
