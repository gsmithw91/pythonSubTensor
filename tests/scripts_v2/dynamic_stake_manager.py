#!/usr/bin/env python3
"""
Dynamic Stake Manager

Unified class for automated staking and unstaking with adaptive tolerance.
Supports rebalancing, automated position management, and dynamic adjustments.

Usage:
    from dynamic_stake_manager import DynamicStakeManager
    
    manager = DynamicStakeManager(
        wallet_name="STSCryptoVid",
        wallet_hotkey="TestHotKey"
    )
    
    # Stake with adaptive tolerance
    manager.stake(
        netuid=119,
        target_tao=0.30,
        validator_hotkey="VALIDATOR_HOTKEY",
        adaptive=True
    )
    
    # Unstake with adaptive tolerance
    manager.unstake(
        netuid=119,
        target_tao=0.10,
        validator_hotkey="VALIDATOR_HOTKEY",
        adaptive=True
    )
    
    # Rebalance between validators
    manager.rebalance(
        netuid=119,
        from_validator="VALIDATOR_A",
        to_validator="VALIDATOR_B",
        amount_tao=0.50
    )
"""

import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.logging_config import get_logger
from tools.stakeTools import _run_capture, stake_list_json, wallet_balance_json

# Import configuration manager
try:
    from tests.scripts_v2.stake_config_manager import StakeConfigManager
except ImportError:
    StakeConfigManager = None

logger = get_logger("dynamic_stake_manager", extra={"service": "stake_manager"})

# Get the btcli path from the virtual environment
BTCLI_PATH = Path(__file__).parent.parent.parent / '.venv' / 'bin' / 'btcli'


@dataclass
class StakeConfig:
    """Configuration for staking operations."""
    min_tolerance: float = 0.01
    max_tolerance: float = 0.10
    tolerance_step: float = 0.02
    max_iterations: int = 10
    iteration_delay: float = 2.0
    reserve_amount: float = 0.01
    auto_adjust: bool = True
    partial: bool = True


@dataclass
class UnstakeConfig:
    """Configuration for unstaking operations."""
    min_tolerance: float = 0.01
    max_tolerance: float = 0.10
    tolerance_step: float = 0.02
    min_alpha_amount: float = 10.0
    max_alpha_amount: float = 1000.0
    max_iterations: int = 10
    iteration_delay: float = 2.0
    partial: bool = True


@dataclass
class OperationResult:
    """Result of a stake/unstake operation."""
    success: bool
    operation: str  # "stake" or "unstake"
    netuid: int
    target_amount: float
    actual_amount: float
    iterations: int
    final_tolerance: float
    validator_hotkey: Optional[str] = None
    error: Optional[str] = None
    execution_time: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)


class DynamicStakeManager:
    """
    Unified manager for dynamic staking and unstaking operations.
    
    Features:
    - Adaptive tolerance for both staking and unstaking
    - Automatic balance management
    - Rebalancing between validators
    - Position sizing and risk management
    - Comprehensive logging and error handling
    """
    
    def __init__(
        self,
        wallet_name: str = None,
        wallet_hotkey: str = "TestHotKey",
        stake_config: Optional[StakeConfig] = None,
        unstake_config: Optional[UnstakeConfig] = None,
        config_manager: Optional['StakeConfigManager'] = None,
        config_file: Optional[str] = None,
        dry_run: bool = False,
        verbose: bool = False
    ):
        """
        Initialize the Dynamic Stake Manager.
        
        Args:
            wallet_name: Wallet name (coldkey) - if None, loads from config
            wallet_hotkey: Default wallet hotkey
            stake_config: Configuration for staking operations
            unstake_config: Configuration for unstaking operations
            config_manager: StakeConfigManager instance (takes precedence over config_file)
            config_file: Path to YAML config file (default: stake_config.yaml)
            dry_run: If True, preview commands without executing
            verbose: Enable verbose logging
        """
        # Load configuration if provided
        if config_manager:
            self.config_manager = config_manager
        elif config_file or StakeConfigManager:
            config_path = config_file or str(Path(__file__).parent / "stake_config.yaml")
            if StakeConfigManager:
                self.config_manager = StakeConfigManager.from_yaml(config_path)
            else:
                self.config_manager = None
        else:
            self.config_manager = None
        
        # Set wallet info from config or parameters
        if self.config_manager:
            self.wallet_name = wallet_name or self.config_manager.wallet_config.name
            self.wallet_hotkey = self.config_manager.wallet_config.hotkey
        else:
            self.wallet_name = wallet_name or "STSCryptoVid"
            self.wallet_hotkey = wallet_hotkey
        
        self.stake_config = stake_config or StakeConfig()
        self.unstake_config = unstake_config or UnstakeConfig()
        self.dry_run = dry_run
        self.verbose = verbose
        
        if verbose:
            logger.setLevel("DEBUG")
        
        if self.config_manager:
            logger.info(f"Initialized DynamicStakeManager with config for wallet: {self.wallet_name}")
        else:
            logger.info(f"Initialized DynamicStakeManager for wallet: {self.wallet_name}")
    
    def get_wallet_balance(self) -> Dict[str, Any]:
        """Get current wallet balance."""
        try:
            balance_data = wallet_balance_json(wallet_name=self.wallet_name)
            
            if not balance_data or not isinstance(balance_data, dict):
                return {"success": False, "error": "Failed to get wallet balance"}
            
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
    
    def get_stake_info(self, netuid: int, validator_hotkey: Optional[str] = None) -> Dict[str, Any]:
        """
        Get current stake information for a subnet.
        
        Args:
            netuid: Subnet ID
            validator_hotkey: Optional validator hotkey to filter
        
        Returns:
            Dict with stake information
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
            stake_info = stake_list_json(wallet_name=self.wallet_name)
            
            if not stake_info or 'stake_info' not in stake_info:
                result["error"] = "No stake information found"
                return result
            
            stake_data = stake_info['stake_info']
            
            for hotkey, stakes in stake_data.items():
                if validator_hotkey and hotkey != validator_hotkey:
                    continue
                
                for stake in stakes:
                    if not isinstance(stake, dict):
                        continue
                    
                    if stake.get('netuid') == netuid:
                        tao_value = stake.get('value', 0.0)
                        alpha_staked = stake.get('stake_value', 0.0)
                        rate = stake.get('rate', 0.0)
                        
                        # Convert rate to alpha/TAO
                        if rate and rate > 0:
                            rate_alpha_per_tao = 1.0 / rate
                        else:
                            rate_alpha_per_tao = None
                        
                        result["success"] = True
                        result["alpha_staked"] = alpha_staked
                        result["rate"] = rate_alpha_per_tao
                        result["tao_equivalent"] = tao_value
                        result["validator_hotkey"] = hotkey
                        
                        logger.info(f"Found stake on netuid {netuid}: {alpha_staked:.4f} Ⲃ (≈{tao_value:.6f} τ)")
                        return result
            
            result["error"] = f"No stake found on netuid {netuid}"
            if validator_hotkey:
                result["error"] += f" for validator {validator_hotkey}"
        
        except Exception as e:
            result["error"] = f"Error getting stake info: {str(e)}"
            logger.error(result["error"])
        
        return result
    
    def stake(
        self,
        netuid: int,
        target_tao: float,
        validator_hotkey: Optional[str] = None,
        adaptive: bool = True,
        tolerance: Optional[float] = None
    ) -> OperationResult:
        """
        Stake TAO with adaptive tolerance.
        
        Args:
            netuid: Subnet ID
            target_tao: Target amount to stake in TAO
            validator_hotkey: Validator hotkey (if None, uses config or wallet hotkey)
            adaptive: Enable adaptive tolerance
            tolerance: Fixed tolerance (overrides adaptive and config)
        
        Returns:
            OperationResult with execution details
        """
        start_time = time.time()
        
        # Get validator from config if not specified
        if validator_hotkey is None and self.config_manager:
            validator_hotkey = self.config_manager.get_validator(netuid)
            if validator_hotkey:
                logger.info(f"Using configured validator for netuid {netuid}: {validator_hotkey[:15]}...")
            else:
                logger.info(f"Using self-staking for netuid {netuid}")
        
        logger.info(f"Starting stake operation: {target_tao} τ on netuid {netuid}")
        
        # Get configuration (from config manager or defaults)
        if self.config_manager:
            subnet_settings = self.config_manager.get_subnet_settings(netuid)
            current_tolerance = tolerance or subnet_settings.min_tolerance
            max_tolerance = subnet_settings.tolerance
            tolerance_step = subnet_settings.tolerance_step
        else:
            current_tolerance = tolerance or self.stake_config.min_tolerance
            max_tolerance = self.stake_config.max_tolerance
            tolerance_step = self.stake_config.tolerance_step
        
        total_staked = 0.0
        iterations = 0
        
        for iteration in range(1, self.stake_config.max_iterations + 1):
            iterations = iteration
            
            # Check balance
            balance_info = self.get_wallet_balance()
            if not balance_info["success"]:
                return OperationResult(
                    success=False,
                    operation="stake",
                    netuid=netuid,
                    target_amount=target_tao,
                    actual_amount=total_staked,
                    iterations=iterations,
                    final_tolerance=current_tolerance,
                    validator_hotkey=validator_hotkey,
                    error=f"Failed to get balance: {balance_info.get('error')}"
                )
            
            free_balance = balance_info["free_balance"]
            remaining = target_tao - total_staked
            
            if remaining <= 0:
                break
            
            # Calculate amount for this iteration
            max_stakeable = max(0, free_balance - self.stake_config.reserve_amount)
            amount = min(remaining, max_stakeable)
            
            if amount <= 0:
                logger.warning("Insufficient balance to continue staking")
                break
            
            logger.info(f"Iteration {iteration}: Staking {amount:.6f} τ at {current_tolerance*100:.1f}% tolerance")
            
            # Get balance before
            balance_before = free_balance
            
            # Execute stake command
            result = self._execute_stake_command(
                netuid=netuid,
                amount=amount,
                validator_hotkey=validator_hotkey,
                tolerance=current_tolerance
            )
            
            if self.dry_run:
                break
            
            if not result.get("success"):
                logger.warning(f"Iteration {iteration} failed")
                # Increase tolerance on failure
                if adaptive:
                    current_tolerance = min(current_tolerance + tolerance_step, max_tolerance)
                continue
            
            # Get balance after
            balance_after_info = self.get_wallet_balance()
            if balance_after_info["success"]:
                balance_after = balance_after_info["free_balance"]
                actual_staked = balance_before - balance_after
                
                if actual_staked > 0:
                    total_staked += actual_staked
                    fill_ratio = actual_staked / amount if amount > 0 else 1.0
                    
                    logger.info(f"Staked {actual_staked:.6f} τ (fill: {fill_ratio*100:.1f}%)")
                    
                    # Adaptive adjustments
                    if adaptive:
                        if fill_ratio >= 0.95:
                            current_tolerance = max(current_tolerance - (tolerance_step / 2), self.stake_config.min_tolerance)
                        elif fill_ratio < 0.50:
                            current_tolerance = min(current_tolerance + (tolerance_step / 2), max_tolerance)
            
            # Delay before next iteration
            if iteration < self.stake_config.max_iterations:
                time.sleep(self.stake_config.iteration_delay)
        
        execution_time = time.time() - start_time
        success = total_staked >= target_tao * 0.95  # 95% threshold
        
        return OperationResult(
            success=success,
            operation="stake",
            netuid=netuid,
            target_amount=target_tao,
            actual_amount=total_staked,
            iterations=iterations,
            final_tolerance=current_tolerance,
            validator_hotkey=validator_hotkey,
            execution_time=execution_time,
            details={"fill_percentage": (total_staked / target_tao * 100) if target_tao > 0 else 0}
        )
    
    def unstake(
        self,
        netuid: int,
        target_tao: float,
        validator_hotkey: Optional[str] = None,
        adaptive: bool = True,
        tolerance: Optional[float] = None
    ) -> OperationResult:
        """
        Unstake TAO with adaptive tolerance and alpha conversion.
        
        Args:
            netuid: Subnet ID
            target_tao: Target amount to unstake in TAO
            validator_hotkey: Validator hotkey (if None, uses config or wallet hotkey)
            adaptive: Enable adaptive tolerance and amount scaling
            tolerance: Fixed tolerance (overrides adaptive and config)
        
        Returns:
            OperationResult with execution details
        """
        start_time = time.time()
        
        # Get validator from config if not specified
        if validator_hotkey is None and self.config_manager:
            validator_hotkey = self.config_manager.get_validator(netuid)
            if validator_hotkey:
                logger.info(f"Using configured validator for netuid {netuid}: {validator_hotkey[:15]}...")
            else:
                logger.info(f"Using self-unstaking for netuid {netuid}")
        
        logger.info(f"Starting unstake operation: {target_tao} τ on netuid {netuid}")
        
        # Get configuration (from config manager or defaults)
        if self.config_manager:
            subnet_settings = self.config_manager.get_subnet_settings(netuid)
            current_tolerance = tolerance or subnet_settings.min_tolerance
            max_tolerance = subnet_settings.tolerance
            tolerance_step = subnet_settings.tolerance_step
        else:
            current_tolerance = tolerance or self.unstake_config.min_tolerance
            max_tolerance = self.unstake_config.max_tolerance
            tolerance_step = self.unstake_config.tolerance_step
        
        # Amount scaling - start with 100% of remaining
        amount_scale_factor = 1.0
        tolerance_maxed_out = False
        consecutive_failures = 0
        
        total_tao_unstaked = 0.0
        iterations = 0
        
        for iteration in range(1, self.unstake_config.max_iterations + 1):
            iterations = iteration
            
            # Get current stake info
            stake_info = self.get_stake_info(netuid, validator_hotkey)
            if not stake_info["success"]:
                return OperationResult(
                    success=False,
                    operation="unstake",
                    netuid=netuid,
                    target_amount=target_tao,
                    actual_amount=total_tao_unstaked,
                    iterations=iterations,
                    final_tolerance=current_tolerance,
                    validator_hotkey=validator_hotkey,
                    error=stake_info["error"]
                )
            
            available_alpha = stake_info["alpha_staked"]
            rate = stake_info["rate"]
            
            if available_alpha <= 0 or not rate:
                logger.info("No more stake available")
                break
            
            remaining_tao = target_tao - total_tao_unstaked
            if remaining_tao <= 0:
                break
            
            # Calculate alpha amount for this iteration
            # Strategy: Try full remaining amount scaled by amount_scale_factor
            remaining_alpha_needed = remaining_tao * rate
            target_alpha_this_iteration = remaining_alpha_needed * amount_scale_factor
            
            # Cap at available and max per iteration
            iteration_alpha = min(
                target_alpha_this_iteration,
                available_alpha,
                self.unstake_config.max_alpha_amount
            )
            
            # Don't go below minimum
            iteration_alpha = max(iteration_alpha, self.unstake_config.min_alpha_amount)
            
            logger.info(f"Iteration {iteration}: Unstaking {iteration_alpha:.2f} Ⲃ ({amount_scale_factor*100:.0f}% of remaining) at {current_tolerance*100:.1f}% tolerance")
            
            # Get balance before
            balance_before_info = self.get_wallet_balance()
            balance_before = balance_before_info.get("free_balance", 0) if balance_before_info.get("success") else 0
            
            # Execute unstake command
            result = self._execute_unstake_command(
                netuid=netuid,
                alpha_amount=iteration_alpha,
                validator_hotkey=validator_hotkey or self.wallet_hotkey,
                tolerance=current_tolerance
            )
            
            if self.dry_run:
                break
            
            if not result.get("success"):
                logger.warning(f"Iteration {iteration} failed")
                consecutive_failures += 1
                
                if adaptive:
                    # Strategy: First try increasing tolerance
                    if current_tolerance < max_tolerance:
                        old_tolerance = current_tolerance
                        current_tolerance = min(current_tolerance + tolerance_step, max_tolerance)
                        logger.info(f"Increasing tolerance: {old_tolerance*100:.1f}% → {current_tolerance*100:.1f}%")
                        tolerance_maxed_out = (current_tolerance >= max_tolerance)
                    
                    # If tolerance is maxed out, reduce amount
                    elif not tolerance_maxed_out or consecutive_failures >= 2:
                        tolerance_maxed_out = True
                        old_scale = amount_scale_factor
                        amount_scale_factor = max(amount_scale_factor * 0.5, 0.1)  # Reduce by 50%, min 10%
                        logger.info(f"At max tolerance, reducing amount: {old_scale*100:.0f}% → {amount_scale_factor*100:.0f}%")
                        
                        # Reset tolerance to try again with smaller amount
                        if self.config_manager:
                            subnet_settings = self.config_manager.get_subnet_settings(netuid)
                            current_tolerance = tolerance or subnet_settings.min_tolerance
                        else:
                            current_tolerance = tolerance or self.unstake_config.min_tolerance
                        tolerance_maxed_out = False
                        consecutive_failures = 0
                
                continue
            
            # Get balance after
            balance_after_info = self.get_wallet_balance()
            if balance_after_info["success"]:
                balance_after = balance_after_info["free_balance"]
                actual_tao_unstaked = balance_after - balance_before
                
                if actual_tao_unstaked > 0:
                    total_tao_unstaked += actual_tao_unstaked
                    consecutive_failures = 0
                    logger.info(f"Unstaked {actual_tao_unstaked:.6f} τ this iteration")
                    
                    # Calculate fill ratio
                    expected_tao = iteration_alpha / rate
                    fill_ratio = actual_tao_unstaked / expected_tao if expected_tao > 0 else 1.0
                    
                    # On good fill, reset to try full amount again
                    if adaptive and fill_ratio > 0.95:
                        amount_scale_factor = 1.0  # Try full amount next time
                        if self.config_manager:
                            subnet_settings = self.config_manager.get_subnet_settings(netuid)
                            current_tolerance = tolerance or subnet_settings.min_tolerance
                        else:
                            current_tolerance = tolerance or self.unstake_config.min_tolerance
                        logger.info(f"Good fill ({fill_ratio*100:.1f}%), resetting to full amount")
                else:
                    logger.warning("No balance change detected")
            
            if iteration < self.unstake_config.max_iterations:
                time.sleep(self.unstake_config.iteration_delay)
        
        # Final result
        execution_time = time.time() - start_time
        success = total_tao_unstaked >= target_tao * 0.95  # 95% threshold
        
        return OperationResult(
            success=success,
            operation="unstake",
            netuid=netuid,
            target_amount=target_tao,
            actual_amount=total_tao_unstaked,
            iterations=iterations,
            final_tolerance=current_tolerance,
            validator_hotkey=validator_hotkey,
            execution_time=execution_time,
            details={"fill_percentage": (total_tao_unstaked / target_tao * 100) if target_tao > 0 else 0}
        )
    
    def rebalance(
        self,
        netuid: int,
        from_validator: str,
        to_validator: str,
        amount_tao: float,
        adaptive: bool = True
    ) -> Tuple[OperationResult, OperationResult]:
        """
        Rebalance stake between two validators.
        
        Args:
            netuid: Subnet ID
            from_validator: Source validator hotkey
            to_validator: Destination validator hotkey
            amount_tao: Amount to move in TAO
            adaptive: Enable adaptive tolerance
        
        Returns:
            Tuple of (unstake_result, stake_result)
        """
        logger.info(f"Rebalancing {amount_tao} τ from {from_validator[:15]}... to {to_validator[:15]}...")
        
        # First unstake from source
        unstake_result = self.unstake(
            netuid=netuid,
            target_tao=amount_tao,
            validator_hotkey=from_validator,
            adaptive=adaptive
        )
        
        if not unstake_result.success:
            logger.error(f"Unstake failed: {unstake_result.error}")
            return unstake_result, OperationResult(
                success=False,
                operation="stake",
                netuid=netuid,
                target_amount=amount_tao,
                actual_amount=0.0,
                iterations=0,
                final_tolerance=0.0,
                validator_hotkey=to_validator,
                error="Unstake failed, stake not attempted"
            )
        
        # Then stake to destination
        stake_result = self.stake(
            netuid=netuid,
            target_tao=unstake_result.actual_amount,  # Use actual unstaked amount
            validator_hotkey=to_validator,
            adaptive=adaptive
        )
        
        logger.info(f"Rebalance complete: Unstaked {unstake_result.actual_amount:.6f} τ, Staked {stake_result.actual_amount:.6f} τ")
        
        return unstake_result, stake_result
    
    def _execute_stake_command(
        self,
        netuid: int,
        amount: float,
        validator_hotkey: Optional[str],
        tolerance: float
    ) -> Dict[str, Any]:
        """Execute btcli stake add command."""
        cmd = [str(BTCLI_PATH), "stake", "add"]
        cmd += ["--netuid", str(netuid)]
        cmd += ["--amount", str(amount)]
        cmd += ["--wallet.name", self.wallet_name]
        
        if not validator_hotkey:
            cmd += ["--wallet.hotkey", self.wallet_hotkey]
        else:
            cmd += ["--include-hotkeys", validator_hotkey]
        
        cmd += ["--tolerance", str(tolerance)]
        
        if self.stake_config.partial:
            cmd += ["--partial"]
        
        cmd += ["--yes"]
        
        if self.dry_run:
            logger.info(f"DRY RUN: {' '.join(cmd)}")
            return {"success": True, "dry_run": True}
        
        try:
            returncode, stdout, stderr = _run_capture(cmd)
            success = returncode == 0 and "Finalized" in stdout
            return {"success": success, "returncode": returncode, "stdout": stdout, "stderr": stderr}
        except Exception as e:
            logger.error(f"Error executing stake command: {e}")
            return {"success": False, "error": str(e)}
    
    def _execute_unstake_command(
        self,
        netuid: int,
        alpha_amount: float,
        validator_hotkey: str,
        tolerance: float
    ) -> Dict[str, Any]:
        """Execute btcli stake remove command."""
        cmd = [str(BTCLI_PATH), "stake", "remove"]
        cmd += ["--netuid", str(netuid)]
        cmd += ["--amount", str(alpha_amount)]
        cmd += ["--wallet.name", self.wallet_name]
        
        # For unstaking, always need to specify where to unstake from
        if validator_hotkey == self.wallet_hotkey:
            cmd += ["--wallet.hotkey", validator_hotkey]
        else:
            cmd += ["--hotkey-ss58-address", validator_hotkey]
        
        cmd += ["--tolerance", str(tolerance)]
        
        if self.unstake_config.partial:
            cmd += ["--partial"]
        
        cmd += ["--yes"]
        
        if self.dry_run:
            logger.info(f"DRY RUN: {' '.join(cmd)}")
            return {"success": True, "dry_run": True}
        
        try:
            returncode, stdout, stderr = _run_capture(cmd)
            success = returncode == 0 and "Finalized" in stdout
            return {"success": success, "returncode": returncode, "stdout": stdout, "stderr": stderr}
        except Exception as e:
            logger.error(f"Error executing unstake command: {e}")
            return {"success": False, "error": str(e)}


def main():
    """Example usage of DynamicStakeManager."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Dynamic Stake Manager")
    parser.add_argument("--wallet", required=True, help="Wallet name")
    parser.add_argument("--wallet-hotkey", default="TestHotKey", help="Wallet hotkey")
    parser.add_argument("--netuid", type=int, required=True, help="Subnet ID")
    parser.add_argument("--operation", choices=["stake", "unstake", "rebalance"], required=True)
    parser.add_argument("--amount", type=float, required=True, help="Amount in TAO")
    parser.add_argument("--validator", help="Validator hotkey")
    parser.add_argument("--from-validator", help="Source validator for rebalance")
    parser.add_argument("--to-validator", help="Destination validator for rebalance")
    parser.add_argument("--dry-run", action="store_true", help="Preview only")
    parser.add_argument("--verbose", action="store_true", help="Verbose logging")
    
    args = parser.parse_args()
    
    manager = DynamicStakeManager(
        wallet_name=args.wallet,
        wallet_hotkey=args.wallet_hotkey,
        dry_run=args.dry_run,
        verbose=args.verbose
    )
    
    if args.operation == "stake":
        result = manager.stake(
            netuid=args.netuid,
            target_tao=args.amount,
            validator_hotkey=args.validator,
            adaptive=True
        )
        print(f"\n{'='*80}")
        print(f"STAKE RESULT")
        print(f"{'='*80}")
        print(f"Success: {result.success}")
        print(f"Target: {result.target_amount:.6f} τ")
        print(f"Actual: {result.actual_amount:.6f} τ")
        print(f"Iterations: {result.iterations}")
        print(f"Final Tolerance: {result.final_tolerance*100:.1f}%")
        print(f"Execution Time: {result.execution_time:.2f}s")
        print(f"{'='*80}\n")
    
    elif args.operation == "unstake":
        result = manager.unstake(
            netuid=args.netuid,
            target_tao=args.amount,
            validator_hotkey=args.validator,
            adaptive=True
        )
        print(f"\n{'='*80}")
        print(f"UNSTAKE RESULT")
        print(f"{'='*80}")
        print(f"Success: {result.success}")
        print(f"Target: {result.target_amount:.6f} τ")
        print(f"Actual: {result.actual_amount:.6f} τ")
        print(f"Iterations: {result.iterations}")
        print(f"Final Tolerance: {result.final_tolerance*100:.1f}%")
        print(f"Execution Time: {result.execution_time:.2f}s")
        print(f"{'='*80}\n")
    
    elif args.operation == "rebalance":
        if not args.from_validator or not args.to_validator:
            parser.error("--from-validator and --to-validator required for rebalance")
        
        unstake_result, stake_result = manager.rebalance(
            netuid=args.netuid,
            from_validator=args.from_validator,
            to_validator=args.to_validator,
            amount_tao=args.amount,
            adaptive=True
        )
        print(f"\n{'='*80}")
        print(f"REBALANCE RESULT")
        print(f"{'='*80}")
        print(f"Unstake Success: {unstake_result.success} ({unstake_result.actual_amount:.6f} τ)")
        print(f"Stake Success: {stake_result.success} ({stake_result.actual_amount:.6f} τ)")
        print(f"Total Iterations: {unstake_result.iterations + stake_result.iterations}")
        print(f"Total Time: {unstake_result.execution_time + stake_result.execution_time:.2f}s")
        print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
