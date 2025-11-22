#!/usr/bin/env python3
"""
Example: Using DynamicStakeManager with Configuration

Demonstrates how to use the configuration system to manage
validators across different subnets.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.scripts_v2.dynamic_stake_manager import DynamicStakeManager
from tests.scripts_v2.stake_config_manager import StakeConfigManager


def example_with_yaml_config():
    """Example: Load configuration from YAML file."""
    print("\n" + "="*80)
    print("EXAMPLE 1: Using YAML Configuration")
    print("="*80)
    
    # Initialize with config file
    manager = DynamicStakeManager(
        config_file="stake_config.yaml",
        dry_run=True,
        verbose=True
    )
    
    print(f"\nWallet: {manager.wallet_name}")
    print(f"Hotkey: {manager.wallet_hotkey}")
    
    if manager.config_manager:
        print(f"\nConfigured Validators:")
        for netuid, validator in manager.config_manager.list_validators().items():
            print(f"  Netuid {netuid}: {validator}")
    
    # Stake to subnet 119 - will use configured validator
    print("\n--- Staking to Netuid 119 (uses configured validator) ---")
    result = manager.stake(
        netuid=119,
        target_tao=0.30,
        adaptive=True
    )
    
    print(f"Result: {'✅' if result.success else '❌'}")
    print(f"Validator used: {result.validator_hotkey or 'Self-staking'}")
    
    # Stake to subnet 120 - no validator configured, will self-stake
    print("\n--- Staking to Netuid 120 (no validator configured) ---")
    result = manager.stake(
        netuid=120,
        target_tao=0.20,
        adaptive=True
    )
    
    print(f"Result: {'✅' if result.success else '❌'}")
    print(f"Validator used: {result.validator_hotkey or 'Self-staking'}")


def example_programmatic_config():
    """Example: Create configuration programmatically."""
    print("\n" + "="*80)
    print("EXAMPLE 2: Programmatic Configuration")
    print("="*80)
    
    # Create config manager
    config = StakeConfigManager(
        stake_to_self=True
    )
    
    # Add validators
    config.add_validator(
        netuid=119,
        hotkey="5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
        name="Akihabara Validator"
    )
    
    config.add_validator(
        netuid=118,
        hotkey="5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118",
        name="HODL ETF Validator"
    )
    
    print(f"\n{config}")
    print(f"\nValidators:")
    for netuid, validator in config.list_validators().items():
        print(f"  Netuid {netuid}: {validator}")
    
    # Use with manager
    manager = DynamicStakeManager(
        config_manager=config,
        dry_run=True
    )
    
    print("\n--- Staking with programmatic config ---")
    result = manager.stake(
        netuid=119,
        target_tao=0.50,
        adaptive=True
    )
    
    print(f"Result: {'✅' if result.success else '❌'}")
    print(f"Validator: {result.validator_hotkey}")


def example_override_validator():
    """Example: Override configured validator."""
    print("\n" + "="*80)
    print("EXAMPLE 3: Override Configured Validator")
    print("="*80)
    
    manager = DynamicStakeManager(
        config_file="stake_config.yaml",
        dry_run=True
    )
    
    # Use configured validator
    print("\n--- Using configured validator ---")
    result1 = manager.stake(
        netuid=119,
        target_tao=0.30,
        adaptive=True
    )
    print(f"Validator: {result1.validator_hotkey}")
    
    # Override with different validator
    print("\n--- Overriding with different validator ---")
    result2 = manager.stake(
        netuid=119,
        target_tao=0.30,
        validator_hotkey="5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118",
        adaptive=True
    )
    print(f"Validator: {result2.validator_hotkey}")


def example_subnet_specific_settings():
    """Example: Per-subnet custom settings."""
    print("\n" + "="*80)
    print("EXAMPLE 4: Subnet-Specific Settings")
    print("="*80)
    
    manager = DynamicStakeManager(
        config_file="stake_config.yaml",
        dry_run=True,
        verbose=True
    )
    
    if manager.config_manager:
        # Show settings for different subnets
        print("\n--- Subnet 119 Settings (Aggressive) ---")
        settings_119 = manager.config_manager.get_subnet_settings(119)
        print(f"Tolerance: {settings_119.tolerance} ({settings_119.tolerance*100:.0f}%)")
        print(f"Min Tolerance: {settings_119.min_tolerance} ({settings_119.min_tolerance*100:.1f}%)")
        print(f"Max Iterations: {settings_119.max_iterations}")
        
        print("\n--- Subnet 115 Settings (Conservative) ---")
        settings_115 = manager.config_manager.get_subnet_settings(115)
        print(f"Tolerance: {settings_115.tolerance} ({settings_115.tolerance*100:.0f}%)")
        print(f"Min Tolerance: {settings_115.min_tolerance} ({settings_115.min_tolerance*100:.1f}%)")
        print(f"Max Iterations: {settings_115.max_iterations}")
        
        print("\n--- Subnet 120 Settings (Default) ---")
        settings_120 = manager.config_manager.get_subnet_settings(120)
        print(f"Tolerance: {settings_120.tolerance} ({settings_120.tolerance*100:.0f}%)")
        print(f"Min Tolerance: {settings_120.min_tolerance} ({settings_120.min_tolerance*100:.1f}%)")
        print(f"Max Iterations: {settings_120.max_iterations}")


def example_save_config():
    """Example: Save configuration to file."""
    print("\n" + "="*80)
    print("EXAMPLE 5: Save Configuration")
    print("="*80)
    
    # Create config
    config = StakeConfigManager()
    
    # Add validators
    config.add_validator(119, "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119", "Akihabara")
    config.add_validator(118, "5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118", "HODL ETF")
    config.add_validator(117, "5DkD8b5yjiwUwCbxtGTtZhCXjUqUm8jJEDYLh8HB6jSsn117", "BrainPlay")
    
    # Save to file
    output_file = "my_stake_config.yaml"
    config.save_to_yaml(output_file)
    
    print(f"✅ Saved configuration to {output_file}")
    print(f"\nValidators saved:")
    for netuid, validator in config.list_validators().items():
        print(f"  Netuid {netuid}: {validator}")


def main():
    """Run all examples."""
    print("\n" + "="*80)
    print("DYNAMIC STAKE MANAGER - CONFIGURATION EXAMPLES")
    print("="*80)
    print("\nThese examples demonstrate the configuration system.")
    print("All examples run in DRY RUN mode (no actual transactions).")
    
    try:
        example_with_yaml_config()
        example_programmatic_config()
        example_override_validator()
        example_subnet_specific_settings()
        example_save_config()
        
        print("\n" + "="*80)
        print("ALL EXAMPLES COMPLETED")
        print("="*80)
        print("\nConfiguration Features:")
        print("  ✅ Load from YAML files")
        print("  ✅ Programmatic configuration")
        print("  ✅ Per-subnet validator mapping")
        print("  ✅ Per-subnet custom settings")
        print("  ✅ Override validators on-the-fly")
        print("  ✅ Save configurations to file")
        print("\nEdit stake_config.yaml to customize your validators!")
        
    except Exception as e:
        print(f"\n❌ Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
