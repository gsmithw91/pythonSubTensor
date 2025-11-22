#!/usr/bin/env python3
"""
Stake Configuration Manager

Manages validator configurations across different subnets.
Supports YAML configuration files and programmatic configuration.

Usage:
    from stake_config_manager import StakeConfigManager
    
    # Load from YAML
    config = StakeConfigManager.from_yaml("stake_config.yaml")
    
    # Get validator for subnet
    validator = config.get_validator(netuid=119)
    
    # Get settings for subnet
    settings = config.get_subnet_settings(netuid=119)
"""

import sys
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.logging_config import get_logger

logger = get_logger("stake_config_manager", extra={"service": "config"})


@dataclass
class ValidatorConfig:
    """Configuration for a single validator."""
    hotkey: str
    name: Optional[str] = None
    weight: float = 1.0  # For multi-validator setups
    
    def __repr__(self):
        name_str = f" ({self.name})" if self.name else ""
        return f"{self.hotkey[:15]}...{name_str}"


@dataclass
class SubnetSettings:
    """Settings specific to a subnet."""
    tolerance: float = 0.10
    min_tolerance: float = 0.01
    tolerance_step: float = 0.02
    max_iterations: int = 10
    iteration_delay: float = 2.0
    reserve_amount: float = 0.01
    partial: bool = True
    adaptive: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class WalletConfig:
    """Wallet configuration."""
    name: str
    hotkey: str = "TestHotKey"


class StakeConfigManager:
    """
    Manages stake configurations across subnets.
    
    Features:
    - Load from YAML files
    - Validator mapping per subnet
    - Default settings and per-subnet overrides
    - Support for multiple validators per subnet
    - Programmatic configuration
    """
    
    def __init__(
        self,
        wallet_config: Optional[WalletConfig] = None,
        default_settings: Optional[SubnetSettings] = None,
        validators: Optional[Dict[int, ValidatorConfig]] = None,
        subnet_settings: Optional[Dict[int, SubnetSettings]] = None,
        stake_to_self: bool = True
    ):
        """
        Initialize configuration manager.
        
        Args:
            wallet_config: Wallet configuration
            default_settings: Default settings for all subnets
            validators: Validator mapping {netuid: ValidatorConfig}
            subnet_settings: Per-subnet settings overrides
            stake_to_self: If True, stake to own hotkey when no validator specified
        """
        self.wallet_config = wallet_config or WalletConfig(name="STSCryptoVid")
        self.default_settings = default_settings or SubnetSettings()
        self.validators = validators or {}
        self.subnet_settings = subnet_settings or {}
        self.stake_to_self = stake_to_self
        
        logger.info(f"Initialized StakeConfigManager for wallet: {self.wallet_config.name}")
    
    @classmethod
    def from_yaml(cls, config_path: str) -> 'StakeConfigManager':
        """
        Load configuration from YAML file.
        
        Args:
            config_path: Path to YAML configuration file
        
        Returns:
            StakeConfigManager instance
        """
        config_file = Path(config_path)
        
        if not config_file.exists():
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return cls()
        
        try:
            with open(config_file, 'r') as f:
                data = yaml.safe_load(f)
            
            # Parse wallet config
            wallet_data = data.get('wallet', {})
            wallet_config = WalletConfig(
                name=wallet_data.get('name', 'STSCryptoVid'),
                hotkey=wallet_data.get('hotkey', 'TestHotKey')
            )
            
            # Parse default settings
            defaults_data = data.get('defaults', {})
            # If no explicit 'defaults' section, allow top-level keys to act as defaults
            if not defaults_data:
                possible_keys = {
                    'tolerance', 'min_tolerance', 'tolerance_step', 'max_iterations',
                    'iteration_delay', 'reserve_amount', 'partial', 'adaptive', 'stake_to_self'
                }
                inferred = {k: v for k, v in data.items() if k in possible_keys}
                defaults_data = {k: v for k, v in inferred.items() if k != 'stake_to_self'}
                stake_to_self = inferred.get('stake_to_self', True)
            else:
                stake_to_self = defaults_data.pop('stake_to_self', True)
            default_settings = SubnetSettings(**defaults_data)
            
            # Parse validators
            validators = {}
            validators_data = data.get('validators', {})
            for netuid, validator_data in validators_data.items():
                if isinstance(validator_data, dict):
                    # Single validator
                    validators[int(netuid)] = ValidatorConfig(
                        hotkey=validator_data.get('hotkey'),
                        name=validator_data.get('name'),
                        weight=validator_data.get('weight', 1.0)
                    )
                elif isinstance(validator_data, list):
                    # Multiple validators - use first one for now
                    # TODO: Support multiple validators
                    validators[int(netuid)] = ValidatorConfig(
                        hotkey=validator_data[0].get('hotkey'),
                        name=validator_data[0].get('name'),
                        weight=validator_data[0].get('weight', 1.0)
                    )
            
            # Parse subnet-specific settings
            subnet_settings = {}
            subnet_settings_data = data.get('subnet_settings', {})
            for netuid, settings_data in subnet_settings_data.items():
                # Merge with defaults
                merged_settings = {**asdict(default_settings), **settings_data}
                subnet_settings[int(netuid)] = SubnetSettings(**merged_settings)
            
            logger.info(f"Loaded config from {config_path}: {len(validators)} validators")
            
            return cls(
                wallet_config=wallet_config,
                default_settings=default_settings,
                validators=validators,
                subnet_settings=subnet_settings,
                stake_to_self=stake_to_self
            )
        
        except Exception as e:
            logger.error(f"Error loading config from {config_path}: {e}")
            return cls()
    
    def get_validator(self, netuid: int, validator_hotkey: Optional[str] = None) -> Optional[str]:
        """
        Get validator hotkey for a subnet.
        
        Args:
            netuid: Subnet ID
            validator_hotkey: Override validator hotkey (takes precedence)
        
        Returns:
            Validator hotkey or None (for self-staking)
        """
        # If validator explicitly provided, use it
        if validator_hotkey:
            return validator_hotkey
        
        # Check if validator configured for this subnet
        if netuid in self.validators:
            validator = self.validators[netuid]
            logger.debug(f"Using configured validator for netuid {netuid}: {validator}")
            return validator.hotkey
        
        # Default to self-staking if enabled
        if self.stake_to_self:
            logger.debug(f"No validator for netuid {netuid}, using self-staking")
            return None  # None means use wallet hotkey
        
        logger.warning(f"No validator configured for netuid {netuid} and self-staking disabled")
        return None
    
    def get_subnet_settings(self, netuid: int) -> SubnetSettings:
        """
        Get settings for a subnet (with per-subnet overrides).
        
        Args:
            netuid: Subnet ID
        
        Returns:
            SubnetSettings for this subnet
        """
        if netuid in self.subnet_settings:
            logger.debug(f"Using custom settings for netuid {netuid}")
            return self.subnet_settings[netuid]
        
        logger.debug(f"Using default settings for netuid {netuid}")
        return self.default_settings
    
    def add_validator(self, netuid: int, hotkey: str, name: Optional[str] = None, weight: float = 1.0):
        """
        Add or update validator for a subnet.
        
        Args:
            netuid: Subnet ID
            hotkey: Validator hotkey
            name: Optional validator name
            weight: Weight for multi-validator setups
        """
        self.validators[netuid] = ValidatorConfig(
            hotkey=hotkey,
            name=name,
            weight=weight
        )
        logger.info(f"Added validator for netuid {netuid}: {hotkey[:15]}...")
    
    def remove_validator(self, netuid: int):
        """Remove validator for a subnet."""
        if netuid in self.validators:
            del self.validators[netuid]
            logger.info(f"Removed validator for netuid {netuid}")
    
    def set_subnet_settings(self, netuid: int, settings: SubnetSettings):
        """Set custom settings for a subnet."""
        self.subnet_settings[netuid] = settings
        logger.info(f"Set custom settings for netuid {netuid}")
    
    def list_validators(self) -> Dict[int, ValidatorConfig]:
        """Get all configured validators."""
        return self.validators.copy()
    
    def save_to_yaml(self, config_path: str):
        """
        Save configuration to YAML file.
        
        Args:
            config_path: Path to save YAML file
        """
        data = {
            'wallet': {
                'name': self.wallet_config.name,
                'hotkey': self.wallet_config.hotkey
            },
            'defaults': {
                'stake_to_self': self.stake_to_self,
                **self.default_settings.to_dict()
            },
            'validators': {
                netuid: {
                    'hotkey': validator.hotkey,
                    'name': validator.name,
                    'weight': validator.weight
                }
                for netuid, validator in self.validators.items()
            },
            'subnet_settings': {
                netuid: settings.to_dict()
                for netuid, settings in self.subnet_settings.items()
            }
        }
        
        config_file = Path(config_path)
        config_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(config_file, 'w') as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)
        
        logger.info(f"Saved config to {config_path}")
    
    def __repr__(self):
        return (
            f"StakeConfigManager(\n"
            f"  wallet={self.wallet_config.name},\n"
            f"  validators={len(self.validators)},\n"
            f"  stake_to_self={self.stake_to_self}\n"
            f")"
        )


def main():
    """Example usage."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Stake Configuration Manager")
    parser.add_argument("--config", default="stake_config.yaml", help="Config file path")
    parser.add_argument("--list", action="store_true", help="List all validators")
    parser.add_argument("--netuid", type=int, help="Show config for specific subnet")
    parser.add_argument("--add-validator", nargs=3, metavar=("NETUID", "HOTKEY", "NAME"),
                       help="Add validator: netuid hotkey name")
    parser.add_argument("--save", help="Save config to file")
    
    args = parser.parse_args()
    
    # Load config
    config = StakeConfigManager.from_yaml(args.config)
    
    print(f"\n{config}\n")
    
    if args.list:
        print("="*80)
        print("CONFIGURED VALIDATORS")
        print("="*80)
        for netuid, validator in config.list_validators().items():
            print(f"Netuid {netuid}: {validator}")
        print()
    
    if args.netuid:
        print("="*80)
        print(f"CONFIGURATION FOR NETUID {args.netuid}")
        print("="*80)
        validator = config.get_validator(args.netuid)
        settings = config.get_subnet_settings(args.netuid)
        
        if validator:
            print(f"Validator: {validator}")
        else:
            print(f"Validator: Self-staking (wallet hotkey: {config.wallet_config.hotkey})")
        
        print(f"\nSettings:")
        for key, value in settings.to_dict().items():
            print(f"  {key}: {value}")
        print()
    
    if args.add_validator:
        netuid, hotkey, name = args.add_validator
        config.add_validator(int(netuid), hotkey, name)
        print(f"✅ Added validator for netuid {netuid}")
    
    if args.save:
        config.save_to_yaml(args.save)
        print(f"✅ Saved config to {args.save}")


if __name__ == "__main__":
    main()
