#!/usr/bin/env python3
"""
Automated Validator Staking Script

This script automates btcli stake add operations with support for staking to specific validators
using the --include-hotkeys flag. It handles password automation, partial staking, tolerance settings,
and provides detailed transaction feedback.

Usage Examples:
    # Stake to a specific validator
    python stake_to_validator.py --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
        --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118

    # Stake with tolerance and partial staking enabled
    python stake_to_validator.py --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
        --tolerance 0.10 --partial --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118

    # Stake to multiple validators (comma-separated)
    python stake_to_validator.py --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
        --include-hotkeys "validator1,validator2,validator3"

    # Dry run (show command without executing)
    python stake_to_validator.py --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
        --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118 --dry-run

Requirements:
    - btcli must be installed in the virtual environment
    - expect must be installed on the system (for password automation)
    - BTCLI_PASSWORD environment variable (optional - will prompt if not set)
"""

import argparse
import getpass
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.logging_config import get_logger
from stake_config_manager import StakeConfigManager
from tools.stakeTools import _run_capture

logger = get_logger("stake_to_validator", extra={"service": "stake"})

# Get the btcli path from the virtual environment
BTCLI_PATH = Path(__file__).parent.parent.parent / '.venv' / 'bin' / 'btcli'


def parse_transaction_output(stdout: str) -> Dict[str, Any]:
    """
    Parse the btcli stake add output to extract transaction details.
    
    Args:
        stdout: The stdout from btcli stake add command
        
    Returns:
        Dict containing parsed transaction information
    """
    result = {
        "success": False,
        "balance_before": None,
        "balance_after": None,
        "amount_requested": None,
        "amount_staked": None,
        "stake_before": None,
        "stake_after": None,
        "netuid": None,
        "hotkey": None,
        "rate": None,
        "received_alpha": None,
        "fee": None,
        "partial_stake": False,
        "raw_output": stdout
    }
    
    try:
        # Check for success indicator
        if "✅ Finalized" in stdout or "Stake added" in stdout:
            result["success"] = True
        
        # Extract netuid
        netuid_match = re.search(r'Netuid.*?(\d+)', stdout, re.IGNORECASE)
        if netuid_match:
            result["netuid"] = int(netuid_match.group(1))
        
        # Extract hotkey
        hotkey_match = re.search(r'Hotkey.*?([A-Za-z0-9]{48,})', stdout)
        if hotkey_match:
            result["hotkey"] = hotkey_match.group(1)
        
        # Extract balance changes (τ format)
        # Note: btcli uses invisible Unicode characters around numbers, so we use \s* to handle them
        balance_match = re.search(r'Balance:.*?([\d.]+)\s*τ.*?➡.*?([\d.]+)\s*τ', stdout, re.DOTALL)
        if balance_match:
            result["balance_before"] = float(balance_match.group(1))
            result["balance_after"] = float(balance_match.group(2))
            logger.debug(f"Parsed balance: {result['balance_before']} → {result['balance_after']}")
        
        # Extract stake changes (Ⲃ format - note: btcli uses Ⲃ not ⲁ)
        stake_match = re.search(r'Stake:.*?([\d.]+)\s*Ⲃ.*?➡.*?([\d.]+)\s*Ⲃ', stdout, re.DOTALL)
        if stake_match:
            result["stake_before"] = float(stake_match.group(1))
            result["stake_after"] = float(stake_match.group(2))
            logger.debug(f"Parsed stake: {result['stake_before']} Ⲃ → {result['stake_after']} Ⲃ")
        
        # Extract partial stake information
        partial_match = re.search(r'Partial stake transaction\. Staked:.*?([\d.]+)\s*τ.*?instead of.*?([\d.]+)\s*τ', stdout, re.DOTALL)
        if partial_match:
            result["partial_stake"] = True
            result["amount_staked"] = float(partial_match.group(1))
            result["amount_requested"] = float(partial_match.group(2))
            logger.debug(f"Parsed partial stake: {result['amount_staked']} τ instead of {result['amount_requested']} τ")
        
        # Extract rate information
        rate_match = re.search(r'Rate.*?([\d.]+)\s*ⲁ/Τ', stdout)
        if rate_match:
            result["rate"] = float(rate_match.group(1))
        
        # Extract received alpha
        received_match = re.search(r'Est\. Received.*?‎([\d.]+)\s*ⲁ‎', stdout)
        if received_match:
            result["received_alpha"] = float(received_match.group(1))
        
        # Extract fee
        fee_match = re.search(r'Fee.*?‎([\d.]+)\s*τ‎', stdout)
        if fee_match:
            result["fee"] = float(fee_match.group(1))
            
    except Exception as e:
        logger.warning(f"Error parsing transaction output: {e}")
    
    return result


def format_transaction_summary(parsed: Dict[str, Any]) -> str:
    """
    Format parsed transaction data into a human-readable summary.
    
    Args:
        parsed: Parsed transaction dictionary
        
    Returns:
        Formatted summary string
    """
    lines = []
    lines.append("\n" + "="*80)
    lines.append("TRANSACTION SUMMARY")
    lines.append("="*80)
    
    if parsed["success"]:
        lines.append("✅ Status: SUCCESS - Stake added successfully")
    else:
        lines.append("❌ Status: FAILED - Transaction did not complete")
    
    if parsed["netuid"]:
        lines.append(f"📡 Subnet: {parsed['netuid']}")
    
    if parsed["hotkey"]:
        lines.append(f"🔑 Validator: {parsed['hotkey'][:16]}...{parsed['hotkey'][-8:]}")
    
    if parsed["balance_before"] is not None and parsed["balance_after"] is not None:
        balance_change = parsed["balance_before"] - parsed["balance_after"]
        lines.append(f"💰 Balance: {parsed['balance_before']:.4f} τ → {parsed['balance_after']:.4f} τ (−{balance_change:.4f} τ)")
    
    if parsed["partial_stake"]:
        lines.append(f"⚠️  Partial Stake: Requested {parsed['amount_requested']:.4f} τ, Staked {parsed['amount_staked']:.4f} τ")
    
    if parsed["stake_before"] is not None and parsed["stake_after"] is not None:
        stake_increase = parsed["stake_after"] - parsed["stake_before"]
        lines.append(f"📊 Stake: {parsed['stake_before']:.4f} ⲁ → {parsed['stake_after']:.4f} ⲁ (+{stake_increase:.4f} ⲁ)")
    
    if parsed["rate"]:
        lines.append(f"📈 Exchange Rate: {parsed['rate']:.2f} ⲁ/τ")
    
    if parsed["received_alpha"]:
        lines.append(f"🎯 Alpha Received: {parsed['received_alpha']:.4f} ⲁ")
    
    if parsed["fee"]:
        lines.append(f"💸 Transaction Fee: {parsed['fee']:.6f} τ")
    
    lines.append("="*80 + "\n")
    
    return "\n".join(lines)


def get_wallet_balance(wallet_name: str) -> Dict[str, Any]:
    """
    Get wallet balance using the existing stakeTools function.
    
    Args:
        wallet_name: Wallet name to check
        
    Returns:
        Dict with balance information
    """
    try:
        # Import the existing wallet balance function from stakeTools
        from tools.stakeTools import wallet_balance_json
        
        # Use the existing function which properly parses btcli output
        balance_data = wallet_balance_json(wallet_name=wallet_name)
        
        if not balance_data or not isinstance(balance_data, dict):
            return {"success": False, "error": "Failed to get wallet balance"}
        
        # Extract free balance from the parsed data
        # The wallet_balance_json returns: {"totals": {"free_tao": X, ...}}
        free_balance = 0.0
        if "totals" in balance_data:
            totals = balance_data["totals"]
            free_balance = float(totals.get("free_tao", 0.0) or 0.0)
        
        return {
            "success": True,
            "free_balance": free_balance,
            "raw_output": balance_data
        }
    except Exception as e:
        logger.error(f"Error getting wallet balance: {e}")
        return {"success": False, "error": str(e)}


def execute_stake_command(
    netuid: int,
    amount: float,
    wallet_name: str,
    include_hotkeys: Optional[List[str]] = None,
    tolerance: Optional[float] = None,
    partial: bool = False,
    wallet_hotkey: Optional[str] = None,
    extra_args: Optional[List[str]] = None,
    dry_run: bool = False,
    check_balance: bool = True,
    reserve_amount: float = 0.01
) -> Dict[str, Any]:
    """
    Execute btcli stake add command with validator hotkey support.
    
    Args:
        netuid: Subnet ID to stake to
        amount: Amount of TAO to stake
        wallet_name: Wallet name (coldkey)
        include_hotkeys: List of validator hotkeys to stake to
        tolerance: Rate tolerance (e.g., 0.10 for 10%)
        partial: Enable partial staking
        wallet_hotkey: Wallet hotkey (optional)
        extra_args: Additional command line arguments
        dry_run: If True, only show the command without executing
        check_balance: If True, check wallet balance before staking
        reserve_amount: Minimum TAO to keep in wallet (default: 0.01)
        
    Returns:
        Dict with execution results
    """
    original_amount = amount
    adjusted = False
    
    # Check wallet balance before executing (unless dry run)
    if check_balance and not dry_run:
        logger.info(f"Checking wallet balance for {wallet_name}...")
        balance_info = get_wallet_balance(wallet_name)
        
        if balance_info["success"]:
            free_balance = balance_info["free_balance"]
            logger.info(f"Free balance: {free_balance} τ")
            
            # Calculate maximum stakeable amount (leaving reserve)
            max_stakeable = max(0, free_balance - reserve_amount)
            
            print(f"\n💰 Wallet Balance Check:")
            print(f"   Free Balance: {free_balance:.6f} τ")
            print(f"   Reserve Amount: {reserve_amount:.6f} τ")
            print(f"   Max Stakeable: {max_stakeable:.6f} τ")
            print(f"   Requested: {amount:.6f} τ")
            
            if amount > max_stakeable:
                if max_stakeable <= 0:
                    print(f"\n❌ ERROR: Insufficient balance!")
                    print(f"   Free balance ({free_balance:.6f} τ) is less than reserve ({reserve_amount:.6f} τ)")
                    return {
                        "success": False,
                        "error": "Insufficient balance",
                        "free_balance": free_balance,
                        "requested_amount": amount,
                        "reserve_amount": reserve_amount
                    }
                
                # Adjust amount to maximum stakeable
                amount = max_stakeable
                adjusted = True
                print(f"\n⚠️  AMOUNT ADJUSTED:")
                print(f"   Original: {original_amount:.6f} τ")
                print(f"   Adjusted: {amount:.6f} τ")
                print(f"   Reason: Insufficient balance (keeping {reserve_amount:.6f} τ reserve)")
                print()
                
                # Ask for confirmation if not in automated mode
                if not os.getenv('AUTO_CONFIRM_ADJUSTMENTS'):
                    response = input("Continue with adjusted amount? (y/N): ")
                    if response.lower() != 'y':
                        print("\nOperation cancelled by user.")
                        return {
                            "success": False,
                            "cancelled": True,
                            "message": "User cancelled after amount adjustment"
                        }
            else:
                print(f"   ✅ Sufficient balance available\n")
        else:
            logger.warning(f"Could not check balance: {balance_info.get('error')}")
            print(f"\n⚠️  Warning: Could not verify wallet balance")
            print(f"   Proceeding with requested amount: {amount:.6f} τ\n")
    # Build the command
    cmd = [str(BTCLI_PATH), "stake", "add"]
    cmd += ["--netuid", str(netuid)]
    cmd += ["--amount", str(amount)]
    cmd += ["--wallet.name", wallet_name]
    
    # If no validator specified via --include-hotkeys, use default wallet hotkey
    if not include_hotkeys:
        default_hotkey = wallet_hotkey or "TestHotKey"
        cmd += ["--wallet.hotkey", default_hotkey]
        logger.info(f"No validator specified, using wallet hotkey: {default_hotkey}")
    elif wallet_hotkey:
        cmd += ["--wallet.hotkey", wallet_hotkey]
    
    if tolerance is not None:
        cmd += ["--tolerance", str(tolerance)]
    
    if partial:
        cmd += ["--partial"]
    
    if include_hotkeys:
        # Join multiple hotkeys with commas if provided as a list
        hotkeys_str = ",".join(include_hotkeys) if isinstance(include_hotkeys, list) else include_hotkeys
        cmd += ["--include-hotkeys", hotkeys_str]
    
    # Always add --yes for non-interactive execution
    cmd += ["--yes"]
    
    # Add any extra arguments
    if extra_args:
        cmd += extra_args
    
    logger.info(f"Constructed command: {' '.join(cmd)}")
    
    # Log if amount was adjusted
    if adjusted:
        logger.info(f"Amount adjusted from {original_amount} to {amount} due to insufficient balance")
    
    if dry_run:
        print("\n" + "="*80)
        print("DRY RUN MODE - Command that would be executed:")
        print("="*80)
        print(" ".join(cmd))
        if adjusted:
            print(f"\nNote: Amount adjusted from {original_amount} to {amount} τ")
        print("="*80 + "\n")
        return {
            "success": True,
            "dry_run": True,
            "command": " ".join(cmd),
            "original_amount": original_amount,
            "adjusted_amount": amount if adjusted else None,
            "message": "Dry run completed - no actual execution"
        }
    
    # Check for password - prompt if not in environment
    btcli_password = os.getenv('BTCLI_PASSWORD')
    if not btcli_password:
        print("\n" + "="*80)
        print("🔐 Wallet Password Required")
        print("="*80)
        print("\nYour password will be hidden as you type.")
        print("(Or set BTCLI_PASSWORD environment variable to skip this prompt)")
        print()
        try:
            import getpass
            btcli_password = getpass.getpass("Enter wallet password: ")
            if not btcli_password:
                print("\n❌ Error: Password cannot be empty")
                return {
                    "success": False,
                    "error": "Password required but not provided",
                    "command": " ".join(cmd)
                }
            # Set it in environment for the expect script
            os.environ['BTCLI_PASSWORD'] = btcli_password
            print("✅ Password received\n")
        except KeyboardInterrupt:
            print("\n\n❌ Operation cancelled by user")
            return {
                "success": False,
                "cancelled": True,
                "error": "User cancelled password input"
            }
        except Exception as e:
            print(f"\n❌ Error reading password: {e}")
            return {
                "success": False,
                "error": f"Failed to read password: {e}"
            }
    
    # Execute the command
    start_time = time.time()
    logger.info("Executing stake add command...")
    
    try:
        # Use the existing _run_capture function which handles expect script automation
        returncode, stdout, stderr = _run_capture(cmd)
        execution_time = time.time() - start_time
        
        logger.info(f"Command completed in {execution_time:.2f}s with return code: {returncode}")
        
        # Parse the output
        parsed = parse_transaction_output(stdout)
        
        # Print formatted summary
        print(format_transaction_summary(parsed))
        
        # Print raw output if verbose or if there were errors
        import logging
        show_raw = returncode != 0 or stderr or logger.isEnabledFor(logging.DEBUG)
        
        if show_raw:
            print("\n" + "="*80)
            print("RAW BTCLI OUTPUT")
            print("="*80)
            if stdout:
                print("STDOUT:")
                print(stdout)
            if stderr:
                print("\nSTDERR:")
                print(stderr)
            print("="*80 + "\n")
        
        return {
            "success": returncode == 0 and parsed["success"],
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "execution_time": execution_time,
            "parsed": parsed,
            "command": " ".join(cmd),
            "amount_adjusted": adjusted,
            "original_amount": original_amount if adjusted else None,
            "final_amount": amount
        }
        
    except Exception as e:
        logger.error(f"Error executing stake command: {e}")
        return {
            "success": False,
            "error": str(e),
            "command": " ".join(cmd)
        }


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description="Automated validator staking script with hotkey support",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Stake to a specific validator
  %(prog)s --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
      --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118

  # Stake with tolerance and partial staking
  %(prog)s --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
      --tolerance 0.10 --partial \\
      --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118

  # Dry run to see the command
  %(prog)s --netuid 118 --amount 0.20 --wallet STSCryptoVid \\
      --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118 --dry-run

Environment Variables:
  BTCLI_PASSWORD    Password for wallet (required for automated execution)
        """
    )
    
    # Required arguments
    parser.add_argument(
        "--netuid",
        type=int,
        required=True,
        help="Subnet ID to stake to (e.g., 118)"
    )
    
    parser.add_argument(
        "--amount",
        type=float,
        help="Amount of TAO to stake per iteration (optional in loop mode with tolerance)"
    )
    
    parser.add_argument(
        "--wallet",
        "--wallet-name",
        dest="wallet_name",
        required=True,
        help="Wallet name (coldkey) to use (e.g., STSCryptoVid)"
    )
    
    # Optional arguments
    parser.add_argument(
        "--include-hotkeys",
        "--hotkeys",
        dest="include_hotkeys",
        help="Validator hotkey(s) to stake to (comma-separated for multiple)"
    )

    parser.add_argument(
        "--config",
        type=str,
        help="Path to YAML config to load defaults (validators, tolerance, iterations, etc.)"
    )
    
    parser.add_argument(
        "--tolerance",
        type=float,
        help="Rate tolerance (e.g., 0.10 for 10%). In loop mode, this is the maximum tolerance."
    )
    
    parser.add_argument(
        "--min-tolerance",
        type=float,
        help="Starting tolerance for adaptive mode (default: 0.01 or 1%)"
    )
    
    parser.add_argument(
        "--tolerance-step",
        type=float,
        default=0.02,
        help="Amount to increase tolerance after failed iteration (default: 0.02 or 2%)"
    )
    
    parser.add_argument(
        "--adaptive-tolerance",
        action="store_true",
        help="Enable adaptive tolerance (starts low, increases on failures)"
    )

    parser.add_argument(
        "--tolerance-aggressive",
        action="store_true",
        help="Make tolerance jumps 1.5x larger in adaptive mode"
    )

    parser.add_argument(
        "--tolerance-faststart",
        action="store_true",
        help="Start at 3% instead of 1% when total target ≥ 1.0 TAO"
    )
    
    parser.add_argument(
        "--partial",
        action="store_true",
        help="Enable partial staking (stake up to tolerance limit)"
    )
    
    parser.add_argument(
        "--wallet-hotkey",
        "--hotkey",
        dest="wallet_hotkey",
        help="Wallet hotkey name (optional)"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the command that would be executed without running it"
    )
    
    parser.add_argument(
        "--extra-args",
        nargs="+",
        help="Additional arguments to pass to btcli (e.g., --unsafe)"
    )
    
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output"
    )
    
    parser.add_argument(
        "--no-balance-check",
        action="store_true",
        help="Skip wallet balance check before staking"
    )
    
    parser.add_argument(
        "--reserve",
        type=float,
        default=0.01,
        help="Minimum TAO to keep in wallet as reserve (default: 0.01)"
    )
    
    parser.add_argument(
        "--auto-adjust",
        action="store_true",
        help="Automatically adjust amount without confirmation if insufficient balance"
    )
    
    parser.add_argument(
        "--total-amount",
        type=float,
        help="Total amount to stake across multiple attempts (loops until target reached)"
    )
    
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=10,
        help="Maximum number of staking attempts when using --total-amount (default: 10)"
    )
    
    parser.add_argument(
        "--iteration-delay",
        type=float,
        default=2.0,
        help="Delay in seconds between staking iterations (default: 2.0)"
    )

    parser.add_argument(
        "--no-post-balance-check",
        action="store_true",
        help="Skip wallet balance check AFTER each stake (use parsed tx fallback)"
    )
    
    args = parser.parse_args()
    argv = sys.argv[1:]
    def flag_passed(*names: str) -> bool:
        return any(n in argv for n in names)
    
    # Defer full validation until after config defaults are applied
    
    # Configure logging level
    if args.verbose:
        logger.setLevel("DEBUG")
    
    # Load config if provided and apply defaults
    config_mgr = None
    if args.config:
        try:
            config_mgr = StakeConfigManager.from_yaml(args.config)
        except Exception as e:
            logger.warning(f"Failed to load config '{args.config}': {e}")
            config_mgr = None

    # Apply wallet default from config if not passed
    if config_mgr and not flag_passed("--wallet", "--wallet-name"):
        args.wallet_name = config_mgr.wallet_config.name

    # Determine include_hotkeys (validator) with config fallback
    include_hotkeys = None
    if args.include_hotkeys:
        include_hotkeys = [hk.strip() for hk in args.include_hotkeys.split(",")]
        logger.info(f"Staking to {len(include_hotkeys)} validator(s)")
    elif config_mgr:
        cfg_validator = config_mgr.get_validator(args.netuid)
        if cfg_validator:
            include_hotkeys = [cfg_validator]
            logger.info(f"Using validator from config for netuid {args.netuid}: {cfg_validator[:16]}...")
    
    # After applying config defaults, validate arguments now that tolerance may be present from YAML
    use_loop = args.total_amount is not None
    if not use_loop and not args.amount:
        parser.error("--amount is required when not using --total-amount")
    if use_loop and (args.tolerance is None) and (args.amount is None):
        parser.error("When using --total-amount without --amount, you must specify --tolerance (CLI or config)")

    # Print configuration
    print("\n" + "="*80)
    print("STAKE CONFIGURATION")
    print("="*80)
    print(f"Subnet ID: {args.netuid}")
    print(f"Amount: {args.amount} τ")
    print(f"Wallet: {args.wallet_name}")
    if args.wallet_hotkey:
        print(f"Wallet Hotkey: {args.wallet_hotkey}")
    if include_hotkeys:
        print(f"Validator Hotkeys: {len(include_hotkeys)}")
        for i, hk in enumerate(include_hotkeys, 1):
            print(f"  {i}. {hk[:16]}...{hk[-8:] if len(hk) > 24 else ''}")
    if args.tolerance:
        print(f"Tolerance: {args.tolerance} ({args.tolerance*100:.1f}%)")
    if args.partial:
        print(f"Partial Staking: Enabled")
    if args.extra_args:
        print(f"Extra Args: {' '.join(args.extra_args)}")
    print("="*80 + "\n")
    
    # Set auto-confirm environment variable if requested
    if args.auto_adjust:
        os.environ['AUTO_CONFIRM_ADJUSTMENTS'] = '1'
    
    # If config provided, inject subnet settings as defaults unless user passed flags
    if config_mgr:
        settings = config_mgr.get_subnet_settings(args.netuid)
        if not flag_passed("--tolerance") and args.tolerance is None:
            args.tolerance = settings.tolerance
        if not flag_passed("--min-tolerance") and (args.min_tolerance is None):
            args.min_tolerance = settings.min_tolerance
        if not flag_passed("--tolerance-step"):
            args.tolerance_step = settings.tolerance_step
        if not flag_passed("--max-iterations"):
            args.max_iterations = settings.max_iterations
        if not flag_passed("--iteration-delay"):
            args.iteration_delay = settings.iteration_delay
        if not flag_passed("--reserve"):
            args.reserve = settings.reserve_amount
        if not flag_passed("--partial") and settings.partial:
            args.partial = True
        if not flag_passed("--adaptive-tolerance") and settings.adaptive:
            args.adaptive_tolerance = True

    # Determine if we're using loop mode
    use_loop = args.total_amount is not None
    
    if use_loop:
        # Loop mode: stake until total amount is reached
        total_target = args.total_amount
        total_staked = 0.0
        iteration = 0
        max_iterations = args.max_iterations
        
        # Adaptive tolerance setup
        adaptive_mode = args.adaptive_tolerance
        if adaptive_mode:
            # Start with minimum tolerance, scale up to maximum
            min_tolerance = args.min_tolerance if args.min_tolerance is not None else 0.01
            max_tolerance = args.tolerance if args.tolerance is not None else 0.10
            # Fast start if requested and target large
            if args.tolerance_faststart and total_target is not None and total_target >= 1.0:
                current_tolerance = max(min_tolerance, 0.03)
            else:
                current_tolerance = min_tolerance
            tolerance_step = args.tolerance_step
            consecutive_failures = 0
            consecutive_no_change = 0
            consecutive_very_low = 0
            tol_mult = 1.5 if args.tolerance_aggressive else 1.0
        else:
            # Fixed tolerance mode
            current_tolerance = args.tolerance if args.tolerance is not None else 0.10
            max_tolerance = current_tolerance
            min_tolerance = current_tolerance
            tolerance_step = 0
        
        print(f"\n🔄 LOOP MODE ENABLED")
        print(f"   Target Total: {total_target:.6f} τ")
        print(f"   Max Iterations: {max_iterations}")
        if adaptive_mode:
            print(f"   🎯 Adaptive Tolerance: {min_tolerance} ({min_tolerance*100:.1f}%) → {max_tolerance} ({max_tolerance*100:.1f}%)")
            print(f"   Step Size: {tolerance_step} ({tolerance_step*100:.1f}%) per failure")
        else:
            print(f"   Tolerance: {current_tolerance} ({current_tolerance*100:.1f}%)")
        if args.amount:
            print(f"   Max Per-Iteration: {args.amount:.6f} τ (user specified)")
        else:
            print(f"   Per-Iteration: Dynamic (based on tolerance and remaining)")
        print(f"="*80 + "\n")
        
        while total_staked < total_target and iteration < max_iterations:
            iteration += 1
            remaining = total_target - total_staked
            
            # Calculate iteration amount:
            # If user specified --amount, use min(amount, remaining)
            # Otherwise, use remaining (let tolerance control the actual stake)
            if args.amount:
                iteration_amount = min(args.amount, remaining)
            else:
                # Dynamic mode: try to stake all remaining
                # The tolerance will control how much actually gets staked
                iteration_amount = remaining
            
            print(f"\n{'='*80}")
            print(f"ITERATION {iteration}/{max_iterations}")
            print(f"{'='*80}")
            print(f"   Total Staked So Far: {total_staked:.6f} τ")
            print(f"   Remaining to Stake: {remaining:.6f} τ")
            print(f"   This Iteration: {iteration_amount:.6f} τ")
            if adaptive_mode:
                print(f"   Current Tolerance: {current_tolerance} ({current_tolerance*100:.1f}%)")
            print(f"{'='*80}\n")
            
            # Get balance BEFORE staking
            balance_before_result = get_wallet_balance(args.wallet_name)
            balance_before = balance_before_result.get("free_balance", 0) if balance_before_result.get("success") else 0
            
            result = execute_stake_command(
                netuid=args.netuid,
                amount=iteration_amount,
                wallet_name=args.wallet_name,
                include_hotkeys=include_hotkeys,
                tolerance=current_tolerance,  # Use current (possibly adaptive) tolerance
                partial=True,  # Always enable partial in loop mode
                wallet_hotkey=args.wallet_hotkey,
                extra_args=args.extra_args,
                dry_run=args.dry_run,
                check_balance=not args.no_balance_check,
                reserve_amount=args.reserve
            )
            
            # Get balance AFTER staking to calculate actual amount (optional)
            has_after_balance = False
            balance_after = None
            if not args.no_post_balance_check:
                balance_after_result = get_wallet_balance(args.wallet_name)
                has_after_balance = bool(balance_after_result.get("success"))
                balance_after = balance_after_result.get("free_balance", 0) if has_after_balance else None
            
            if not result.get("success"):
                print(f"\n⚠️  Iteration {iteration} failed: {result.get('error')}")
                if result.get('error') == 'Insufficient balance':
                    print(f"   Stopping loop - insufficient balance")
                    break
                
                # Adaptive tolerance: increase on failure
                if adaptive_mode:
                    consecutive_failures += 1
                    old_tolerance = current_tolerance
                    # Regular failure: bump by 1x step (scaled by aggressiveness)
                    jump = tolerance_step * tol_mult
                    current_tolerance = min(current_tolerance + jump, max_tolerance)
                    if current_tolerance != old_tolerance:
                        print(f"   🔺 Increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                    else:
                        print(f"   ⚠️  Already at maximum tolerance ({max_tolerance*100:.1f}%)")
                
                # Continue to next iteration for other errors
                continue
            
            # Calculate actual staked amount
            # Primary method: wallet balance delta if both reads succeeded
            actual_staked = None
            if has_after_balance and balance_before_result.get("success"):
                actual_staked = max(0.0, balance_before - balance_after)
            else:
                # Fallback: use parsed transaction data from execute_stake_command
                parsed = result.get("parsed", {}) if isinstance(result, dict) else {}
                if parsed and parsed.get("partial_stake") and parsed.get("amount_staked") is not None:
                    actual_staked = float(parsed.get("amount_staked") or 0.0)
                elif parsed and parsed.get("balance_before") is not None and parsed.get("balance_after") is not None:
                    try:
                        actual_staked = max(0.0, float(parsed["balance_before"]) - float(parsed["balance_after"]))
                    except Exception:
                        actual_staked = None
            
            if actual_staked is not None and actual_staked > 0:
                logger.info(f"Actual staked from wallet balance: {balance_before:.6f} → {balance_after:.6f} = {actual_staked:.6f} τ")
                if has_after_balance:
                    print(f"   📊 Wallet balance: {balance_before:.6f} τ → {balance_after:.6f} τ")
                else:
                    print(f"   📊 Wallet balance delta (parsed fallback): −{actual_staked:.6f} τ (post-balance read failed)")
                print(f"   📊 Actual staked: {actual_staked:.6f} τ")
                
                total_staked += actual_staked
                # Reset no-change streak on real stake
                consecutive_no_change = 0
            else:
                # No balance change - transaction succeeded but nothing was actually staked
                logger.warning(f"No balance change detected (tolerance too restrictive)")
                print(f"   ⚠️  No balance change detected (tolerance too restrictive)")
                if has_after_balance:
                    print(f"   📊 Wallet balance: {balance_before:.6f} τ → {balance_after:.6f} τ (no change)")
                else:
                    print(f"   ⚠️  Post-balance read failed; unable to confirm stake delta. Skipping credit this iteration.")
                
                # Treat as failure - increase tolerance
                if adaptive_mode:
                    consecutive_failures += 1
                    consecutive_no_change += 1
                    old_tolerance = current_tolerance
                    # Immediate large jump for no-change
                    jump = min(3 * tolerance_step, 0.07) * tol_mult
                    if consecutive_no_change >= 2:
                        # Escalate aggressively
                        target = max(current_tolerance + 0.05, min_tolerance + 0.10)
                        current_tolerance = min(max_tolerance, max(target, current_tolerance + jump))
                    else:
                        current_tolerance = min(current_tolerance + jump, max_tolerance)
                    if current_tolerance != old_tolerance:
                        print(f"   🔺 No-change: increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                
                # Don't add to total_staked if nothing was actually staked
                # Continue to next iteration
                continue
            
            # Adaptive tolerance: adjust based on fill ratio
            if adaptive_mode and actual_staked > 0:
                # Calculate fill ratio
                fill_ratio = actual_staked / iteration_amount if iteration_amount > 0 else 1.0
                
                if fill_ratio < 0.05:  # Very low
                    consecutive_very_low += 1
                    old_tolerance = current_tolerance
                    jump = min(3 * tolerance_step, 0.05) * tol_mult
                    if consecutive_very_low >= 2:
                        current_tolerance = min(current_tolerance + 0.08, max_tolerance)
                        print(f"   🔺 Very low fill streak ({fill_ratio*100:.1f}%) - jumping tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                    else:
                        current_tolerance = min(current_tolerance + jump, max_tolerance)
                        print(f"   🔺 Very low fill ({fill_ratio*100:.1f}%) - increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                elif fill_ratio < 0.15:  # Low
                    consecutive_very_low = 0
                    old_tolerance = current_tolerance
                    jump = min(2 * tolerance_step, 0.04) * tol_mult
                    current_tolerance = min(current_tolerance + jump, max_tolerance)
                    if current_tolerance != old_tolerance:
                        print(f"   🔺 Low fill ({fill_ratio*100:.1f}%) - increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                elif fill_ratio < 0.50:  # Moderate
                    consecutive_very_low = 0
                    old_tolerance = current_tolerance
                    jump = tolerance_step * tol_mult
                    current_tolerance = min(current_tolerance + jump, max_tolerance)
                    if current_tolerance != old_tolerance:
                        print(f"   🔺 Moderate fill ({fill_ratio*100:.1f}%) - increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                elif fill_ratio < 0.95:  # Good (maintain)
                    consecutive_very_low = 0
                    print(f"   🟡 Partial stake ({fill_ratio*100:.1f}% filled) - maintaining tolerance at {current_tolerance} ({current_tolerance*100:.1f}%)")
                else:  # Excellent
                    consecutive_very_low = 0
                    if current_tolerance > min_tolerance:
                        old_tolerance = current_tolerance
                        current_tolerance = max(current_tolerance - (tolerance_step / 2), min_tolerance)
                        print(f"   🔻 Excellent fill ({fill_ratio*100:.1f}%) - reducing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                    else:
                        print(f"   ✅ Excellent fill ({fill_ratio*100:.1f}%) - at minimum tolerance ({min_tolerance*100:.1f}%)")
                
                consecutive_failures = 0
            
            print(f"\n✅ Iteration {iteration} completed")
            print(f"   Requested: {iteration_amount:.6f} τ")
            print(f"   Actually staked: {actual_staked:.6f} τ ({(actual_staked/iteration_amount*100):.1f}% of requested)")
            print(f"   Total staked: {total_staked:.6f} τ / {total_target:.6f} τ ({(total_staked/total_target*100):.1f}%)")
            
            if actual_staked < iteration_amount * 0.5:
                print(f"   ⚠️  WARNING: Only {(actual_staked/iteration_amount*100):.1f}% of requested amount was staked!")
                print(f"   This suggests the tolerance ({current_tolerance*100:.1f}%) may be too restrictive.")
            
            # Check if we've reached the target
            if total_staked >= total_target:
                print(f"\n🎉 TARGET REACHED!")
                print(f"   Total staked: {total_staked:.6f} τ")
                print(f"   Target: {total_target:.6f} τ")
                break
            
            # Delay before next iteration (except on last iteration)
            if iteration < max_iterations and total_staked < total_target:
                print(f"\n⏳ Waiting {args.iteration_delay}s before next iteration...")
                time.sleep(args.iteration_delay)
        
        # Final summary
        print(f"\n{'='*80}")
        print(f"LOOP SUMMARY")
        print(f"{'='*80}")
        print(f"   Iterations: {iteration}")
        print(f"   Total Staked: {total_staked:.6f} τ")
        print(f"   Target: {total_target:.6f} τ")
        print(f"   Success Rate: {(total_staked/total_target*100):.1f}%")
        if adaptive_mode:
            print(f"   Final Tolerance: {current_tolerance} ({current_tolerance*100:.1f}%)")
            print(f"   Tolerance Range: {min_tolerance} - {max_tolerance}")
        
        # Show efficiency metrics
        if total_staked > 0:
            avg_per_iteration = total_staked / iteration if iteration > 0 else 0
            print(f"   Avg per iteration: {avg_per_iteration:.6f} τ")
        
        print(f"{'='*80}\n")
        
        if total_staked >= total_target:
            logger.info(f"Loop completed successfully: {total_staked:.6f} τ staked")
            sys.exit(0)
        else:
            logger.warning(f"Loop incomplete: {total_staked:.6f} τ / {total_target:.6f} τ staked")
            sys.exit(1)
    
    else:
        # Single execution mode
        result = execute_stake_command(
            netuid=args.netuid,
            amount=args.amount,
            wallet_name=args.wallet_name,
            include_hotkeys=include_hotkeys,
            tolerance=args.tolerance,
            partial=args.partial,
            wallet_hotkey=args.wallet_hotkey,
            extra_args=args.extra_args,
            dry_run=args.dry_run,
            check_balance=not args.no_balance_check,
            reserve_amount=args.reserve
        )
        
        # Exit with appropriate code
        if result.get("success"):
            logger.info("Stake operation completed successfully")
            sys.exit(0)
        else:
            logger.error("Stake operation failed")
            if result.get("error"):
                print(f"\n❌ Error: {result['error']}\n")
            sys.exit(1)


if __name__ == "__main__":
    main()
