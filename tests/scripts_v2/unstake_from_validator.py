#!/usr/bin/env python3
"""
Unstake from Validator Script

Automated unstaking from specific validators with adaptive tolerance and alpha conversion.
Key differences from staking:
- Unstaking uses ALPHA amounts, not TAO
- Must convert desired TAO → alpha before unstaking
- Adaptive approach: starts small with low tolerance, scales up
- Gets current stake info to validate available alpha

Usage:
    python3 unstake_from_validator.py \\
        --netuid 119 \\
        --wallet STSCryptoVid \\
        --include-hotkeys VALIDATOR_HOTKEY \\
        --total-amount-tao 0.30 \\
        --tolerance 0.10 \\
        --adaptive-tolerance \\
        --auto-adjust
"""

import argparse
import sys
import os
import time
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.logging_config import get_logger
from tests.scripts_v2.stake_config_manager import StakeConfigManager
from tools.stakeTools import _run_capture, stake_list_json

logger = get_logger("unstake_from_validator", extra={"service": "unstake"})

# Get the btcli path from the virtual environment
BTCLI_PATH = Path(__file__).parent.parent.parent / '.venv' / 'bin' / 'btcli'


def get_current_stake_info(wallet_name: str, netuid: int, validator_hotkey: Optional[str] = None) -> Dict[str, Any]:
    """
    Get current stake information for a wallet on a specific subnet.
    
    Returns:
        Dict with 'success', 'alpha_staked', 'rate', 'tao_equivalent', 'validator_hotkey'
    """
    result = {
        "success": False,
        "alpha_staked": 0.0,
        "rate": None,
        "tao_equivalent": 0.0,
        "validator_hotkey": None,
        "error": None
    }
    
    try:
        stake_info = stake_list_json(wallet_name=wallet_name)
        
        if not stake_info or 'stake_info' not in stake_info:
            result["error"] = "No stake information found"
            return result
        
        # Parse the new JSON structure: {"stake_info": {"hotkey": [{netuid, value, stake_value, rate}]}}
        stake_data = stake_info['stake_info']
        
        # Iterate through hotkeys
        for hotkey, stakes in stake_data.items():
            # If validator_hotkey specified, check if it matches
            if validator_hotkey and hotkey != validator_hotkey:
                continue
            
            # Check each subnet stake
            for stake in stakes:
                if not isinstance(stake, dict):
                    continue
                
                # Check if this is the right netuid
                if stake.get('netuid') == netuid:
                    # Extract stake information
                    tao_value = stake.get('value', 0.0)  # TAO staked
                    alpha_staked = stake.get('stake_value', 0.0)  # Alpha staked
                    rate = stake.get('rate', 0.0)  # Alpha per TAO
                    
                    # Calculate rate as Ⲃ/τ (inverse of what's stored)
                    if rate and rate > 0:
                        rate_alpha_per_tao = 1.0 / rate  # Convert TAO/alpha to alpha/TAO
                    else:
                        rate_alpha_per_tao = None
                    
                    result["success"] = True
                    result["alpha_staked"] = alpha_staked
                    result["rate"] = rate_alpha_per_tao
                    result["tao_equivalent"] = tao_value
                    result["validator_hotkey"] = hotkey
                    
                    rate_display = f"{rate_alpha_per_tao:.2f}" if rate_alpha_per_tao else "N/A"
                    logger.info(f"Found stake on netuid {netuid}: {alpha_staked:.4f} Ⲃ (≈{tao_value:.6f} τ) at rate {rate_display}")
                    return result
        
        result["error"] = f"No stake found on netuid {netuid}"
        if validator_hotkey:
            result["error"] += f" for validator {validator_hotkey}"
        
    except Exception as e:
        result["error"] = f"Error getting stake info: {str(e)}"
        logger.error(result["error"])
    
    return result


def convert_tao_to_alpha(tao_amount: float, rate: float) -> float:
    """Convert TAO amount to alpha using current rate."""
    if not rate or rate <= 0:
        raise ValueError(f"Invalid rate: {rate}")
    
    alpha = tao_amount * rate
    logger.debug(f"Converting {tao_amount:.6f} τ → {alpha:.4f} Ⲃ at rate {rate:.2f}")
    return alpha


def execute_unstake_command(
    netuid: int,
    alpha_amount: float,
    wallet_name: str,
    validator_hotkey: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    tolerance: Optional[float] = None,
    partial: bool = False,
    extra_args: Optional[List[str]] = None,
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Execute btcli stake remove command.
    
    Args:
        netuid: Subnet ID
        alpha_amount: Amount in ALPHA to unstake
        wallet_name: Wallet name
        validator_hotkey: Validator hotkey to unstake from
        wallet_hotkey: Wallet hotkey (if needed)
        tolerance: Rate tolerance (optional)
        partial: Enable partial unstaking
        extra_args: Additional btcli arguments
        dry_run: If True, only print command without executing
    
    Returns:
        Dict with execution results
    """
    # Build the command
    cmd = [str(BTCLI_PATH), "stake", "remove"]
    cmd += ["--netuid", str(netuid)]
    cmd += ["--amount", str(alpha_amount)]  # ALPHA amount, not TAO!
    cmd += ["--wallet.name", wallet_name]
    
    # If no validator specified, use default wallet hotkey
    if not validator_hotkey:
        default_hotkey = wallet_hotkey or "TestHotKey"
        cmd += ["--wallet.hotkey", default_hotkey]
        logger.info(f"No validator specified, using wallet hotkey: {default_hotkey}")
    elif wallet_hotkey:
        cmd += ["--wallet.hotkey", wallet_hotkey]
    
    if validator_hotkey:
        cmd += ["--hotkey-ss58-address", validator_hotkey]
    
    if tolerance is not None:
        cmd += ["--tolerance", str(tolerance)]
    
    if partial:
        cmd += ["--partial"]
    
    # Always add --yes for non-interactive execution
    cmd += ["--yes"]
    
    # Add any extra arguments
    if extra_args:
        cmd += extra_args
    
    logger.info(f"Constructed command: {' '.join(cmd)}")
    
    if dry_run:
        print("\n" + "="*80)
        print("DRY RUN MODE - Command that would be executed:")
        print("="*80)
        print(" ".join(cmd))
        print("="*80 + "\n")
        return {
            "success": True,
            "dry_run": True,
            "command": " ".join(cmd),
            "message": "Dry run completed - no actual execution"
        }
    
    # Password should already be set by adaptive_unstake_loop
    # Just verify it's there
    if not os.getenv('BTCLI_PASSWORD'):
        logger.error("BTCLI_PASSWORD not set - should have been prompted earlier")
        return {
            "success": False,
            "error": "Password not available",
            "command": " ".join(cmd)
        }
    
    # Execute the command
    start_time = time.time()
    logger.info("Executing stake remove command...")
    
    try:
        returncode, stdout, stderr = _run_capture(cmd)
        execution_time = time.time() - start_time
        
        logger.info(f"Command completed in {execution_time:.2f}s with return code: {returncode}")
        
        # Parse success/failure
        success = returncode == 0 and "Finalized" in stdout
        
        print("\n" + "="*80)
        print("TRANSACTION SUMMARY")
        print("="*80)
        if success:
            print("✅ Status: SUCCESS - Stake removed successfully")
        else:
            print("❌ Status: FAILED - Transaction did not complete")
        print(f"📡 Subnet: {netuid}")
        if validator_hotkey:
            print(f"🔑 Validator: {validator_hotkey[:15]}...{validator_hotkey[-8:]}")
        print("="*80 + "\n")
        
        return {
            "success": success,
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "execution_time": execution_time,
            "command": " ".join(cmd)
        }
        
    except Exception as e:
        logger.error(f"Error executing unstake command: {e}")
        return {
            "success": False,
            "error": str(e),
            "command": " ".join(cmd)
        }


def adaptive_unstake_loop(args):
    """
    Adaptive unstaking loop with smart tolerance and amount scaling.
    
    Strategy:
    1. Get current stake info and rate
    2. Convert target TAO → alpha
    3. Start with FULL remaining amount at LOW tolerance
    4. If failed, increase tolerance up to max
    5. If still failing at max tolerance, reduce amount
    6. Repeat until target reached or max iterations
    """
    # Prompt for password ONCE at the beginning if not set
    btcli_password = os.getenv('BTCLI_PASSWORD')
    if not btcli_password and not args.dry_run:
        print("\n" + "="*80)
        print("🔐 Wallet Password Required")
        print("="*80)
        print("\nYour password will be hidden as you type.")
        print()
        try:
            import getpass
            btcli_password = getpass.getpass("Enter wallet password: ")
            if not btcli_password:
                print("\n❌ Error: Password cannot be empty")
                return
            # Set it in environment for all iterations
            os.environ['BTCLI_PASSWORD'] = btcli_password
            print("✅ Password received\n")
        except KeyboardInterrupt:
            print("\n\n❌ Operation cancelled by user")
            return
        except Exception as e:
            print(f"\n❌ Error reading password: {e}")
            return
    
    wallet_name = args.wallet_name
    netuid = args.netuid
    validator_hotkey = args.include_hotkeys[0] if args.include_hotkeys else None
    target_tao = args.total_amount_tao
    max_tolerance = args.tolerance
    min_tolerance = args.min_tolerance
    tolerance_step = args.tolerance_step
    max_iterations = args.max_iterations
    iteration_delay = args.iteration_delay
    
    # Adaptive settings - START VERY LOW (0.5%) for best rates
    current_tolerance = 0.005  # Start at 0.5% for best possible rate
    consecutive_successes = 0
    consecutive_failures = 0
    tolerance_at_max = False
    phase = "tolerance"  # phases: 'tolerance' (discover working tol), 'amount' (optimize toward min tol)
    
    # Amount scaling settings
    min_alpha_per_iteration = args.min_alpha_amount  # Minimum to try
    max_alpha_per_iteration = args.max_alpha_amount  # Cap per iteration
    amount_scale_factor = 1.0  # Start at 100% of remaining
    
    print(f"\n{'='*80}")
    print(f"ADAPTIVE UNSTAKE CONFIGURATION")
    print(f"{'='*80}")
    print(f"Target TAO to Unstake: {target_tao:.6f} τ")
    print(f"Tolerance Range: {min_tolerance} ({min_tolerance*100:.1f}%) → {max_tolerance} ({max_tolerance*100:.1f}%)")
    print(f"Tolerance Step: {tolerance_step} ({tolerance_step*100:.1f}%)")
    print(f"Strategy: Start with FULL amount at 0.5% tolerance (best rate)")
    print(f"          → Increase tolerance up to {max_tolerance*100:.0f}% if needed")
    print(f"          → Then reduce amount if still not filling")
    print(f"Max Iterations: {max_iterations}")
    print(f"Iteration Delay: {iteration_delay}s")
    print(f"{'='*80}\n")
    
    total_tao_unstaked = 0.0
    total_alpha_unstaked = 0.0
    
    for iteration in range(1, max_iterations + 1):
        print(f"\n{'='*80}")
        print(f"ITERATION {iteration}/{max_iterations}")
        print(f"{'='*80}")
        print(f"   Total TAO Unstaked: {total_tao_unstaked:.6f} τ")
        print(f"   Remaining: {(target_tao - total_tao_unstaked):.6f} τ")
        print(f"   Current Tolerance: {current_tolerance} ({current_tolerance*100:.1f}%)")
        print(f"   Phase: {phase.capitalize()} optimization")
        print(f"   Amount Scale: {amount_scale_factor*100:.0f}%")
        print(f"{'='*80}\n")
        
        # Get current stake info
        print("📊 Getting current stake information...")
        stake_info = get_current_stake_info(wallet_name, netuid, validator_hotkey)
        
        if not stake_info["success"]:
            print(f"❌ Error: {stake_info['error']}")
            break
        
        available_alpha = stake_info["alpha_staked"]
        rate = stake_info["rate"]
        available_tao = stake_info["tao_equivalent"]
        
        print(f"   Available: {available_alpha:.4f} Ⲃ (≈{available_tao:.6f} τ)")
        print(f"   Rate: {rate:.2f} Ⲃ/τ")
        
        if available_alpha <= 0:
            print("✅ No more stake available to unstake")
            break
        
        # Calculate remaining TAO needed
        remaining_tao = target_tao - total_tao_unstaked
        if remaining_tao <= 0:
            print("🎉 TARGET REACHED!")
            break
        
        # Determine alpha amount for this iteration
        # Strategy: Try full remaining amount scaled by amount_scale_factor
        remaining_alpha_needed = remaining_tao * rate
        target_alpha_this_iteration = remaining_alpha_needed * amount_scale_factor
        
        # Cap at available and optional max per iteration (<=0 means unlimited)
        if max_alpha_per_iteration and max_alpha_per_iteration > 0:
            iteration_alpha = min(
                target_alpha_this_iteration,
                available_alpha,
                max_alpha_per_iteration
            )
        else:
            iteration_alpha = min(
                target_alpha_this_iteration,
                available_alpha
            )
        
        # Don't go below minimum
        iteration_alpha = max(iteration_alpha, min_alpha_per_iteration)
        
        print(f"\n   Attempting: {iteration_alpha:.2f} Ⲃ (≈{(iteration_alpha/rate):.6f} τ)")
        print(f"   ({amount_scale_factor*100:.0f}% of remaining {remaining_alpha_needed:.2f} Ⲃ)")
        
        # Get balance and stake before
        balance_before_result = get_wallet_balance(wallet_name)
        balance_before = balance_before_result.get("free_balance", 0) if balance_before_result.get("success") else 0
        
        # Get stake before to track actual unstaked amount
        stake_before_info = get_current_stake_info(wallet_name, netuid, validator_hotkey)
        stake_before_alpha = stake_before_info.get("alpha_staked", 0) if stake_before_info.get("success") else 0
        
        # Execute unstake
        result = execute_unstake_command(
            netuid=netuid,
            alpha_amount=iteration_alpha,
            wallet_name=wallet_name,
            validator_hotkey=validator_hotkey,
            wallet_hotkey=args.wallet_hotkey,
            tolerance=current_tolerance,
            partial=True,  # Always enable partial
            extra_args=args.extra_args,
            dry_run=args.dry_run
        )
        
        if args.dry_run:
            break
        
        # Get balance and stake after
        balance_after_result = get_wallet_balance(wallet_name)
        balance_after = balance_after_result.get("free_balance", 0) if balance_after_result.get("success") else 0
        
        # Get stake after to track actual unstaked amount
        stake_after_info = get_current_stake_info(wallet_name, netuid, validator_hotkey)
        stake_after_alpha = stake_after_info.get("alpha_staked", 0) if stake_after_info.get("success") else 0
        stake_after_rate = stake_after_info.get("rate", rate) if stake_after_info.get("success") else rate
        
        if not result.get("success"):
            print(f"\n⚠️  Iteration {iteration} failed")
            consecutive_failures += 1
            consecutive_successes = 0
            
            # Strategy: Increase tolerance to get a fill
            if current_tolerance < max_tolerance:
                old_tolerance = current_tolerance
                # Dynamic increase: larger jumps on repeated failures
                tol_jump = tolerance_step * (2 if consecutive_failures >= 2 else 1)
                current_tolerance = min(old_tolerance + tol_jump, max_tolerance)
                print(f"   🔺 Increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
                tolerance_at_max = (current_tolerance >= max_tolerance)
                phase = "tolerance"
            
            # If tolerance is at max and still failing, reduce amount
            elif tolerance_at_max or consecutive_failures >= 2:
                tolerance_at_max = True
                old_scale = amount_scale_factor
                amount_scale_factor = max(amount_scale_factor * 0.5, 0.1)  # Reduce by 50%, min 10%
                print(f"   ⚠️  At max tolerance ({max_tolerance*100:.1f}%) and still failing")
                print(f"   🔻 Reducing amount: {old_scale*100:.0f}% → {amount_scale_factor*100:.0f}%")
                
                # Reset tolerance to start low again with smaller amount
                current_tolerance = 0.005  # Back to 0.5%
                tolerance_at_max = False
                consecutive_failures = 0
                phase = "tolerance"
            
            continue
        
        # Calculate actual unstaked from STAKE change (not just wallet balance)
        actual_alpha_unstaked = stake_before_alpha - stake_after_alpha
        
        if actual_alpha_unstaked > 0:
            # Convert alpha to TAO using the rate
            actual_tao_unstaked = actual_alpha_unstaked / stake_after_rate
            
            # Also check wallet balance change
            wallet_balance_change = balance_after - balance_before
            
            print(f"   📊 Stake change: {stake_before_alpha:.4f} Ⲃ → {stake_after_alpha:.4f} Ⲃ")
            print(f"   📊 Alpha unstaked: {actual_alpha_unstaked:.4f} Ⲃ")
            print(f"   📊 TAO unstaked: {actual_tao_unstaked:.6f} τ (at rate {stake_after_rate:.2f})")
            print(f"   📊 Wallet balance: {balance_before:.6f} τ → {balance_after:.6f} τ (change: {wallet_balance_change:+.6f} τ)")
            
            total_tao_unstaked += actual_tao_unstaked
            total_alpha_unstaked += actual_alpha_unstaked
            
            consecutive_successes += 1
            consecutive_failures = 0
            
            # Calculate fill ratio
            expected_tao = iteration_alpha / rate
            fill_ratio = actual_tao_unstaked / expected_tao if expected_tao > 0 else 1.0
            
            print(f"   Fill ratio: {fill_ratio*100:.1f}%")
            
            # On success, switch to amount phase: keep full amount and try to reduce tolerance toward min
            if fill_ratio >= 0.50:  # Good-or-better fill
                amount_scale_factor = 1.0  # Keep/restore to full amount
                phase = "amount"
            
            # Adaptive adjustments based on success
            if fill_ratio >= 0.95:  # Excellent fill
                print(f"   ✅ Excellent fill - lowering tolerance toward minimum")
                if current_tolerance > min_tolerance:
                    old_tolerance = current_tolerance
                    current_tolerance = max(current_tolerance - (tolerance_step / 2), min_tolerance)
                    print(f"   🔻 Reducing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
            
            elif fill_ratio >= 0.50:  # Good fill
                print(f"   🟢 Good fill - maintaining settings")
                # Stay at full amount, keep tolerance steady here (adjustments happen on excellent fills)
            
            else:  # Poor fill
                print(f"   🟡 Low fill - increasing tolerance")
                # Increase tolerance
                old_tolerance = current_tolerance
                # If we're still in tolerance discovery, jump faster; otherwise small bump
                tol_jump = (tolerance_step if phase == "amount" else tolerance_step * 1.5)
                current_tolerance = min(current_tolerance + tol_jump, max_tolerance)
                if current_tolerance != old_tolerance:
                    print(f"   🔺 Increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
        
        else:
            # No stake change - transaction succeeded but nothing was actually unstaked
            print(f"   ⚠️  No stake change detected (tolerance too restrictive)")
            print(f"   📊 Stake: {stake_before_alpha:.4f} Ⲃ → {stake_after_alpha:.4f} Ⲃ (no change)")
            
            # Treat as failure - increase tolerance
            consecutive_failures += 1
            if current_tolerance < max_tolerance:
                old_tolerance = current_tolerance
                current_tolerance = min(current_tolerance + tolerance_step, max_tolerance)
                print(f"   🔺 Increasing tolerance: {old_tolerance} ({old_tolerance*100:.1f}%) → {current_tolerance} ({current_tolerance*100:.1f}%)")
        
        print(f"\n✅ Iteration {iteration} completed")
        print(f"   Total unstaked: {total_tao_unstaked:.6f} τ / {target_tao:.6f} τ ({(total_tao_unstaked/target_tao*100):.1f}%)")
        
        # Check if target reached
        if total_tao_unstaked >= target_tao:
            print(f"\n🎉 TARGET REACHED!")
            break
        
        # Delay before next iteration
        if iteration < max_iterations:
            print(f"\n⏳ Waiting {iteration_delay}s before next iteration...")
            time.sleep(iteration_delay)
    
    # Final summary
    print(f"\n{'='*80}")
    print(f"UNSTAKE SUMMARY")
    print(f"{'='*80}")
    print(f"   Iterations: {iteration}")
    print(f"   Total Unstaked: {total_tao_unstaked:.6f} τ ({total_alpha_unstaked:.2f} Ⲃ)")
    print(f"   Target: {target_tao:.6f} τ")
    print(f"   Success Rate: {(total_tao_unstaked/target_tao*100):.1f}%")
    print(f"   Final Tolerance: {current_tolerance} ({current_tolerance*100:.1f}%)")
    print(f"{'='*80}\n")
    
    if total_tao_unstaked >= target_tao:
        logger.info(f"Unstake completed successfully: {total_tao_unstaked:.6f} τ")
        sys.exit(0)
    else:
        logger.warning(f"Unstake incomplete: {total_tao_unstaked:.6f} τ / {target_tao:.6f} τ")
        sys.exit(1)


def get_wallet_balance(wallet_name: str) -> Dict[str, Any]:
    """Get wallet balance using btcli wallet balance --json-output."""
    try:
        cmd = [str(BTCLI_PATH), "wallet", "balance", "--wallet.name", wallet_name, "--json-output"]
        returncode, stdout, stderr = _run_capture(cmd)
        
        if returncode != 0:
            return {"success": False, "error": f"Command failed: {stderr}"}
        
        # Parse JSON output
        import json
        try:
            data = json.loads(stdout)
            if isinstance(data, dict) and wallet_name in data:
                balance_str = data[wallet_name].get('free_balance', '0')
                # Remove τ symbol and convert
                balance = float(balance_str.replace('τ', '').replace(',', '').strip())
                return {"success": True, "free_balance": balance}
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"Could not parse JSON balance: {e}")
        
        # Fallback: parse text output
        balance_match = re.search(r'(\d+\.?\d*)\s*[τt]', stdout)
        if balance_match:
            balance = float(balance_match.group(1))
            return {"success": True, "free_balance": balance}
        
        return {"success": False, "error": "Could not parse balance"}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="Unstake from validators with adaptive tolerance and alpha conversion",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Unstake 0.30 TAO with adaptive tolerance
  python3 unstake_from_validator.py \\
      --netuid 119 \\
      --wallet STSCryptoVid \\
      --include-hotkeys VALIDATOR_HOTKEY \\
      --total-amount-tao 0.30 \\
      --tolerance 0.10 \\
      --adaptive-tolerance

  # Dry run
  python3 unstake_from_validator.py \\
      --netuid 119 \\
      --wallet STSCryptoVid \\
      --include-hotkeys VALIDATOR_HOTKEY \\
      --total-amount-tao 0.10 \\
      --dry-run
        """
    )
    
    # Required arguments
    parser.add_argument("--netuid", type=int, required=True, help="Subnet ID")
    parser.add_argument("--wallet", "--wallet-name", dest="wallet_name", required=True, help="Wallet name")
    parser.add_argument("--include-hotkeys", nargs="+", help="Validator hotkey(s) to unstake from")
    parser.add_argument("--config", type=str, help="Path to YAML config to load defaults (validators, tolerance, iterations, etc.)")
    
    # Amount arguments
    parser.add_argument("--total-amount-tao", type=float, help="Total TAO amount to unstake (enables adaptive loop)")
    parser.add_argument("--alpha-amount", type=float, help="Fixed alpha amount per iteration")
    
    # Tolerance arguments
    parser.add_argument("--tolerance", type=float, default=0.10, help="Maximum rate tolerance (default: 0.10)")
    parser.add_argument("--min-tolerance", type=float, default=0.01, help="Starting tolerance (default: 0.01)")
    parser.add_argument("--tolerance-step", type=float, default=0.02, help="Tolerance increase per adjustment (default: 0.02)")
    parser.add_argument("--adaptive-tolerance", action="store_true", help="Enable adaptive tolerance adjustment")
    
    # Amount scaling arguments
    parser.add_argument("--min-alpha-amount", type=float, default=10.0, help="Minimum alpha per iteration (default: 10.0)")
    parser.add_argument("--max-alpha-amount", type=float, default=0.0, help="Maximum alpha per iteration (<=0 means unlimited)")
    
    # Loop arguments
    parser.add_argument("--max-iterations", type=int, default=10, help="Maximum iterations (default: 10)")
    parser.add_argument("--iteration-delay", type=float, default=2.0, help="Delay between iterations in seconds (default: 2.0)")
    
    # Optional arguments
    parser.add_argument("--wallet-hotkey", help="Wallet hotkey (if needed)")
    parser.add_argument("--partial", action="store_true", help="Enable partial unstaking")
    parser.add_argument("--dry-run", action="store_true", help="Preview command without executing")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("--extra-args", nargs="*", help="Additional btcli arguments")
    
    args = parser.parse_args()
    
    # Set logging level
    if args.verbose:
        logger.setLevel("DEBUG")
    
    # Helper to check if a flag was explicitly passed
    argv = sys.argv[1:]
    def flag_passed(*names: str) -> bool:
        return any(n in argv for n in names)

    # Load config if provided and apply defaults
    config_mgr = None
    if hasattr(args, 'config') and args.config:
        try:
            config_mgr = StakeConfigManager.from_yaml(args.config)
        except Exception as e:
            logger.warning(f"Failed to load config '{args.config}': {e}")
            config_mgr = None

    # Apply wallet default from config if not passed
    if config_mgr and not flag_passed("--wallet", "--wallet-name"):
        args.wallet_name = config_mgr.wallet_config.name

    # Determine include-hotkeys (validator) with config fallback
    if (not args.include_hotkeys) and config_mgr:
        cfg_validator = config_mgr.get_validator(args.netuid)
        if cfg_validator:
            args.include_hotkeys = [cfg_validator]
            logger.info(f"Using validator from config for netuid {args.netuid}: {cfg_validator[:16]}...")

    # Apply subnet settings defaults unless user passed flags
    if config_mgr:
        settings = config_mgr.get_subnet_settings(args.netuid)
        if not flag_passed("--tolerance") and (args.tolerance is None or args.tolerance == 0.10):
            args.tolerance = settings.tolerance
        if not flag_passed("--min-tolerance") and (args.min_tolerance is None or args.min_tolerance == 0.01):
            args.min_tolerance = settings.min_tolerance
        if not flag_passed("--tolerance-step"):
            args.tolerance_step = settings.tolerance_step
        if not flag_passed("--max-iterations"):
            args.max_iterations = settings.max_iterations
        if not flag_passed("--iteration-delay"):
            args.iteration_delay = settings.iteration_delay
        if not flag_passed("--partial") and settings.partial:
            args.partial = True

    # Validate arguments
    if not args.total_amount_tao and not args.alpha_amount:
        parser.error("Either --total-amount-tao or --alpha-amount is required")
    
    if args.total_amount_tao:
        # Adaptive loop mode
        if not args.adaptive_tolerance:
            print("⚠️  Warning: --total-amount-tao specified without --adaptive-tolerance")
            print("   Adaptive tolerance is recommended for loop mode")
        
        adaptive_unstake_loop(args)
    else:
        # Single unstake
        print("❌ Single unstake mode not yet implemented")
        print("   Use --total-amount-tao for adaptive loop mode")
        sys.exit(1)


if __name__ == "__main__":
    main()
