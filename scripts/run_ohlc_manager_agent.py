#!/usr/bin/env python3
"""
OHLC Manager Agent CLI Runner
Interactive command-line interface for OHLC data management operations.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
from agents.ohlc_manager_agent import ohlc_manager_agent, OhlcManagerState
from config.logging_config import get_logger
ohlc_logger = get_logger("ohlc_manager_agent_script", extra={"service":"ohlc"})

def run_interactive_mode():
    """Run the OHLC manager in interactive mode"""
    print("\n🔧 OHLC Data Manager - Interactive Mode")
    print("=" * 50)
    print("Available commands:")
    print("• 'status' or 'analyze' - Show folder statistics")
    print("• 'cleanup empty files' - Remove empty CSV files")
    print("• 'cleanup old files X days' - Remove files older than X days")
    print("• 'combine subnets 1,27,83,55' - Combine specific subnets")
    print("• 'combine subnets 1,27,83,55 from past 24 hours' - Time-filtered combine")
    print("• 'load subnets 35,82 into dataframe' - Load into memory")
    print("• 'find files subnet 21 past 6 hours' - Find specific files")
    print("• 'suggestions' - Get cleanup recommendations")
    print("• 'quit' or 'exit' - Exit the program")
    print("=" * 50)
    
    # Initialize agent state
    state = OhlcManagerState(
        messages=[],
        current_operation="",
        last_result={},
        workflow_context={},
        active_workflow_id="cli_session",
        ohlc_results={},
        execution_history=[]
    )
    
    while True:
        try:
            user_input = input("\n💡 OHLC Manager> ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("👋 Goodbye!")
                break
            
            if not user_input:
                continue
            
            # Add user message to state
            state["messages"].append({"role": "user", "content": user_input})
            
            # Process the request
            print("\n🔄 Processing...")
            result = ohlc_manager_agent.invoke(state)
            
            # Update state with result
            state.update(result)
            
            # Display the response
            if result.get("messages"):
                last_message = result["messages"][-1]
                if last_message.get("role") == "assistant":
                    print(f"\n{last_message['content']}")
            
            # Show operation summary
            if result.get("current_operation") and result.get("last_result"):
                operation = result["current_operation"]
                last_result = result["last_result"]
                
                if "error" not in last_result:
                    print(f"\n✅ Operation '{operation}' completed successfully")
                else:
                    print(f"\n❌ Operation '{operation}' failed: {last_result['error']}")
        
        except KeyboardInterrupt:
            print("\n\n👋 Interrupted by user. Goodbye!")
            break
        except Exception as e:
            ohlc_logger.error(f"Error in interactive mode: {str(e)}")
            print(f"\n❌ Error: {str(e)}")
            continue

def run_single_command(command: str):
    """Run a single OHLC management command"""
    print(f"\n🔧 OHLC Manager - Running: {command}")
    
    # Initialize agent state
    state = OhlcManagerState(
        messages=[{"role": "user", "content": command}],
        current_operation="",
        last_result={},
        workflow_context={},
        active_workflow_id="single_command",
        ohlc_results={},
        execution_history=[]
    )
    
    try:
        # Process the request
        result = ohlc_manager_agent.invoke(state)
        
        # Display the response
        if result.get("messages"):
            last_message = result["messages"][-1]
            if last_message.get("role") == "assistant":
                print(f"\n{last_message['content']}")
        
        # Return success status
        return "error" not in result.get("last_result", {})
        
    except Exception as e:
        ohlc_logger.error(f"Error running single command: {str(e)}")
        print(f"\n❌ Error: {str(e)}")
        return False

def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(description="OHLC Data Manager Agent CLI")
    parser.add_argument("--command", "-c", help="Run a single command")
    parser.add_argument("--status", action="store_true", help="Show OHLC folder status")
    parser.add_argument("--cleanup-empty", action="store_true", help="Clean up empty files")
    parser.add_argument("--cleanup-old", type=int, metavar="DAYS", help="Clean up files older than X days")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without doing it")
    parser.add_argument("--suggestions", action="store_true", help="Get cleanup suggestions")
    
    args = parser.parse_args()
    
    # Handle specific arguments
    if args.status:
        success = run_single_command("analyze folder status")
        sys.exit(0 if success else 1)
    
    elif args.cleanup_empty:
        command = "cleanup empty files"
        if args.dry_run:
            command += " dry run"
        success = run_single_command(command)
        sys.exit(0 if success else 1)
    
    elif args.cleanup_old:
        command = f"cleanup old files {args.cleanup_old} days"
        if args.dry_run:
            command += " dry run"
        success = run_single_command(command)
        sys.exit(0 if success else 1)
    
    elif args.suggestions:
        success = run_single_command("give me cleanup suggestions")
        sys.exit(0 if success else 1)
    
    elif args.command:
        success = run_single_command(args.command)
        sys.exit(0 if success else 1)
    
    else:
        # Default to interactive mode
        run_interactive_mode()

if __name__ == "__main__":
    main()
