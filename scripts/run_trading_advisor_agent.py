#!/usr/bin/env python3
"""
CLI Runner for Trading Advisor Agent
Interactive interface for getting LLM-powered trading advice
"""

import sys
import json
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from agents.trading_advisor_agent import build_trading_advisor_agent, TradingAdvisorState
from logs.logger import get_logger

logger = get_logger('trading_advisor_cli')

def main():
    parser = argparse.ArgumentParser(description="Bittensor Trading Advisor Agent CLI")
    parser.add_argument("--query", type=str, help="Trading query")
    parser.add_argument("--mode", type=str, default="manual", choices=["manual", "automated"], 
                       help="Trading mode: manual or automated")
    parser.add_argument("--interactive", action="store_true", help="Interactive mode")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    
    args = parser.parse_args()
    
    print("🤖 Bittensor Trading Advisor Agent")
    print("=" * 50)
    
    try:
        agent = build_trading_advisor_agent()
        logger.info("Trading advisor agent built successfully")
        
        if args.interactive:
            run_interactive_mode(agent)
        else:
            query = args.query or "What should I trade today based on current market conditions?"
            run_single_query(agent, query, args.mode, args.json)
            
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.error(f"Error in main: {e}")
        sys.exit(1)

def run_interactive_mode(agent):
    """Run in interactive mode"""
    print("Interactive Trading Advisor Mode")
    print("Type 'exit' to quit, 'mode' to change trading mode")
    print("-" * 50)
    
    trading_mode = "manual"
    
    while True:
        try:
            user_input = input(f"\n[{trading_mode.upper()}] Enter your trading question: ").strip()
            
            if user_input.lower() == 'exit':
                print("👋 Goodbye!")
                break
            elif user_input.lower() == 'mode':
                trading_mode = "automated" if trading_mode == "manual" else "manual"
                print(f"🔄 Switched to {trading_mode.upper()} mode")
                continue
            elif not user_input:
                continue
                
            print(f"\n🤖 Analyzing '{user_input}' in {trading_mode} mode...")
            result = run_single_query(agent, user_input, trading_mode, json_output=False)
            
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")
            logger.error(f"Error in interactive mode: {e}")

def run_single_query(agent, query: str, mode: str, json_output: bool = False):
    """Run a single trading query"""
    
    initial_state = TradingAdvisorState(
        query=query,
        trading_mode=mode,
        market_data={},
        portfolio_data={},
        risk_profile={},
        advice={},
        confidence_score=0.0,
        risk_assessment={},
        recommended_actions=[],
        execution_plan=None,
        workflow_context={},
        messages=[]
    )
    
    try:
        print("📊 Fetching market data...")
        result = agent.invoke(initial_state)
        
        if json_output:
            print(json.dumps(result['advice'], indent=2))
            return result
            
        # Format human-readable output
        advice = result['advice']
        risk_assessment = result.get('risk_assessment', {})
        
        print("\n" + "=" * 60)
        print("📈 TRADING ADVICE REPORT")
        print("=" * 60)
        
        print(f"🎯 Query: {query}")
        print(f"🤖 Mode: {advice.get('trading_mode', 'manual').upper()}")
        print(f"⏰ Generated: {advice.get('timestamp', 'N/A')}")
        print(f"🎲 Confidence: {advice.get('confidence_score', 0):.1f}%")
        print(f"⚠️  Risk Level: {risk_assessment.get('risk_level', 'UNKNOWN')}")
        
        print("\n📊 MARKET ANALYSIS:")
        print("-" * 30)
        market_analysis = advice.get('market_analysis', 'No analysis available')
        if isinstance(market_analysis, dict):
            market_analysis = market_analysis.get('raw_advice', 'No analysis available')
        
        # Format the analysis nicely
        lines = market_analysis.split('\n')
        for line in lines[:10]:  # Show first 10 lines
            if line.strip():
                print(f"  {line.strip()}")
        
        if len(lines) > 10:
            print("  ... (analysis continues)")
        
        print("\n🎯 RECOMMENDED ACTIONS:")
        print("-" * 30)
        actions = advice.get('recommended_actions', [])
        if actions:
            for i, action in enumerate(actions, 1):
                action_type = action.get('action', 'HOLD')
                subnet = action.get('subnet', 'N/A')
                reasoning = action.get('reasoning', 'No reasoning provided')
                print(f"  {i}. {action_type} Subnet {subnet}")
                print(f"     Reasoning: {reasoning[:100]}..." if len(reasoning) > 100 else f"     Reasoning: {reasoning}")
        else:
            print("  No specific actions recommended at this time")
        
        print(f"\n⚠️  RISK ASSESSMENT:")
        print("-" * 30)
        print(f"  Overall Risk Score: {risk_assessment.get('overall_risk_score', 0):.1f}/100")
        print(f"  Risk Level: {risk_assessment.get('risk_level', 'UNKNOWN')}")
        
        warnings = risk_assessment.get('warnings', [])
        if warnings:
            print("  Warnings:")
            for warning in warnings:
                print(f"    • {warning}")
        
        print(f"\n📋 EXECUTION PLAN ({mode.upper()}):")
        print("-" * 30)
        execution_plan = advice.get('execution_plan', {})
        steps = execution_plan.get('steps', [])
        for i, step in enumerate(steps, 1):
            print(f"  {i}. {step}")
        
        if mode == 'automated':
            print(f"  🤖 Auto-execution: {'✅ Enabled' if execution_plan.get('auto_execute') else '❌ Disabled'}")
            print(f"  🛡️  Risk checks: {'✅ Enabled' if execution_plan.get('risk_checks') else '❌ Disabled'}")
        
        print(f"\n📝 NEXT STEPS:")
        print("-" * 30)
        next_steps = advice.get('next_steps', [])
        for i, step in enumerate(next_steps, 1):
            print(f"  {i}. {step}")
        
        print("\n" + "=" * 60)
        
        # Save advice to file
        save_advice_to_file(advice)
        
        return result
        
    except Exception as e:
        print(f"❌ Error getting trading advice: {e}")
        logger.error(f"Error in run_single_query: {e}")
        return None

def save_advice_to_file(advice):
    """Save trading advice to file"""
    try:
        advice_dir = project_root / "data" / "trading_advice"
        advice_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = advice.get('timestamp', '').replace(':', '-').replace('.', '-')
        filename = f"trading_advice_{timestamp}.json"
        filepath = advice_dir / filename
        
        with open(filepath, 'w') as f:
            json.dump(advice, f, indent=2)
        
        print(f"💾 Advice saved to: {filepath}")
        
    except Exception as e:
        logger.error(f"Error saving advice to file: {e}")

if __name__ == "__main__":
    main()
