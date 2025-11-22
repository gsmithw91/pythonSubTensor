#!/usr/bin/env python3
"""
Stake Manager API

Flask API for DynamicStakeManager with configuration support.
Provides endpoints for staking, unstaking, and configuration management.
"""

import sys
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from typing import Dict, Any

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.scripts_v2.dynamic_stake_manager import DynamicStakeManager, StakeConfig, UnstakeConfig
from tests.scripts_v2.stake_config_manager import StakeConfigManager
from config.logging_config import get_logger

logger = get_logger("stake_manager_api", extra={"service": "api"})

app = Flask(__name__)
CORS(app)  # Enable CORS for React frontend

# Global manager instance
manager = None
config_manager = None


def initialize_manager(config_file: str = None):
    """Initialize the stake manager with configuration."""
    global manager, config_manager
    
    try:
        config_path = config_file or str(Path(__file__).parent.parent / "tests/scripts_v2/stake_config.yaml")
        
        manager = DynamicStakeManager(
            config_file=config_path,
            dry_run=False,  # Set to True for testing
            verbose=True
        )
        
        config_manager = manager.config_manager
        
        logger.info(f"Initialized StakeManager with config: {config_path}")
        return True
    except Exception as e:
        logger.error(f"Error initializing manager: {e}")
        return False


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "manager_initialized": manager is not None
    })


@app.route('/api/config/validators', methods=['GET'])
def get_validators():
    """Get all configured validators."""
    try:
        if not config_manager:
            return jsonify({"error": "Configuration not loaded"}), 500
        
        validators = {}
        for netuid, validator in config_manager.list_validators().items():
            validators[str(netuid)] = {
                "hotkey": validator.hotkey,
                "name": validator.name,
                "weight": validator.weight
            }
        
        return jsonify({
            "success": True,
            "validators": validators,
            "wallet": {
                "name": config_manager.wallet_config.name,
                "hotkey": config_manager.wallet_config.hotkey
            }
        })
    except Exception as e:
        logger.error(f"Error getting validators: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/config/subnet/<int:netuid>', methods=['GET'])
def get_subnet_config(netuid: int):
    """Get configuration for a specific subnet."""
    try:
        if not config_manager:
            return jsonify({"error": "Configuration not loaded"}), 500
        
        validator = config_manager.get_validator(netuid)
        settings = config_manager.get_subnet_settings(netuid)
        
        return jsonify({
            "success": True,
            "netuid": netuid,
            "validator": validator,
            "settings": settings.to_dict()
        })
    except Exception as e:
        logger.error(f"Error getting subnet config: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/wallet/balance', methods=['GET'])
def get_wallet_balance():
    """Get current wallet balance."""
    try:
        if not manager:
            return jsonify({"error": "Manager not initialized"}), 500
        
        balance_info = manager.get_wallet_balance()
        
        return jsonify({
            "success": balance_info.get("success", False),
            "balance": balance_info.get("free_balance", 0.0),
            "wallet_name": manager.wallet_name,
            "error": balance_info.get("error")
        })
    except Exception as e:
        logger.error(f"Error getting balance: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/stake/info', methods=['POST'])
def get_stake_info():
    """Get stake information for a subnet."""
    try:
        if not manager:
            return jsonify({"error": "Manager not initialized"}), 500
        
        data = request.json
        netuid = data.get('netuid')
        validator_hotkey = data.get('validator_hotkey')
        
        if not netuid:
            return jsonify({"error": "netuid is required"}), 400
        
        stake_info = manager.get_stake_info(netuid, validator_hotkey)
        
        return jsonify({
            "success": stake_info.get("success", False),
            "netuid": netuid,
            "alpha_staked": stake_info.get("alpha_staked", 0.0),
            "tao_equivalent": stake_info.get("tao_equivalent", 0.0),
            "rate": stake_info.get("rate"),
            "validator_hotkey": stake_info.get("validator_hotkey"),
            "error": stake_info.get("error")
        })
    except Exception as e:
        logger.error(f"Error getting stake info: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/stake', methods=['POST'])
def stake():
    """
    Stake TAO to a subnet.
    
    Request body:
    {
        "netuid": 119,
        "target_tao": 0.30,
        "validator_hotkey": "optional",
        "adaptive": true,
        "tolerance": 0.10
    }
    """
    try:
        if not manager:
            return jsonify({"error": "Manager not initialized"}), 500
        
        data = request.json
        
        # Validate required fields
        netuid = data.get('netuid')
        target_tao = data.get('target_tao')
        
        if not netuid or not target_tao:
            return jsonify({"error": "netuid and target_tao are required"}), 400
        
        # Optional parameters
        validator_hotkey = data.get('validator_hotkey')
        adaptive = data.get('adaptive', True)
        tolerance = data.get('tolerance')
        
        logger.info(f"Stake request: {target_tao} TAO on netuid {netuid}")
        
        # Execute stake
        result = manager.stake(
            netuid=netuid,
            target_tao=float(target_tao),
            validator_hotkey=validator_hotkey,
            adaptive=adaptive,
            tolerance=float(tolerance) if tolerance else None
        )
        
        return jsonify({
            "success": result.success,
            "operation": result.operation,
            "netuid": result.netuid,
            "target_amount": result.target_amount,
            "actual_amount": result.actual_amount,
            "iterations": result.iterations,
            "final_tolerance": result.final_tolerance,
            "validator_hotkey": result.validator_hotkey,
            "execution_time": result.execution_time,
            "error": result.error,
            "details": result.details
        })
        
    except Exception as e:
        logger.error(f"Error executing stake: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/unstake', methods=['POST'])
def unstake():
    """
    Unstake TAO from a subnet.
    
    Request body:
    {
        "netuid": 119,
        "target_tao": 0.10,
        "validator_hotkey": "optional",
        "adaptive": true,
        "tolerance": 0.10
    }
    """
    try:
        if not manager:
            return jsonify({"error": "Manager not initialized"}), 500
        
        data = request.json
        
        # Validate required fields
        netuid = data.get('netuid')
        target_tao = data.get('target_tao')
        
        if not netuid or not target_tao:
            return jsonify({"error": "netuid and target_tao are required"}), 400
        
        # Optional parameters
        validator_hotkey = data.get('validator_hotkey')
        adaptive = data.get('adaptive', True)
        tolerance = data.get('tolerance')
        
        logger.info(f"Unstake request: {target_tao} TAO from netuid {netuid}")
        
        # Execute unstake
        result = manager.unstake(
            netuid=netuid,
            target_tao=float(target_tao),
            validator_hotkey=validator_hotkey,
            adaptive=adaptive,
            tolerance=float(tolerance) if tolerance else None
        )
        
        return jsonify({
            "success": result.success,
            "operation": result.operation,
            "netuid": result.netuid,
            "target_amount": result.target_amount,
            "actual_amount": result.actual_amount,
            "iterations": result.iterations,
            "final_tolerance": result.final_tolerance,
            "validator_hotkey": result.validator_hotkey,
            "execution_time": result.execution_time,
            "error": result.error,
            "details": result.details
        })
        
    except Exception as e:
        logger.error(f"Error executing unstake: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/rebalance', methods=['POST'])
def rebalance():
    """
    Rebalance stake between validators.
    
    Request body:
    {
        "netuid": 119,
        "from_validator": "VALIDATOR_A",
        "to_validator": "VALIDATOR_B",
        "amount_tao": 0.50
    }
    """
    try:
        if not manager:
            return jsonify({"error": "Manager not initialized"}), 500
        
        data = request.json
        
        # Validate required fields
        netuid = data.get('netuid')
        from_validator = data.get('from_validator')
        to_validator = data.get('to_validator')
        amount_tao = data.get('amount_tao')
        
        if not all([netuid, from_validator, to_validator, amount_tao]):
            return jsonify({"error": "netuid, from_validator, to_validator, and amount_tao are required"}), 400
        
        logger.info(f"Rebalance request: {amount_tao} TAO from {from_validator[:15]}... to {to_validator[:15]}...")
        
        # Execute rebalance
        unstake_result, stake_result = manager.rebalance(
            netuid=netuid,
            from_validator=from_validator,
            to_validator=to_validator,
            amount_tao=float(amount_tao)
        )
        
        return jsonify({
            "success": unstake_result.success and stake_result.success,
            "unstake": {
                "success": unstake_result.success,
                "actual_amount": unstake_result.actual_amount,
                "iterations": unstake_result.iterations,
                "error": unstake_result.error
            },
            "stake": {
                "success": stake_result.success,
                "actual_amount": stake_result.actual_amount,
                "iterations": stake_result.iterations,
                "error": stake_result.error
            }
        })
        
    except Exception as e:
        logger.error(f"Error executing rebalance: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def main():
    """Run the Flask API server."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Stake Manager API")
    parser.add_argument("--config", default=None, help="Path to config file")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=5001, help="Port to bind to")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    
    args = parser.parse_args()
    
    # Initialize manager
    if not initialize_manager(args.config):
        print("❌ Failed to initialize stake manager")
        sys.exit(1)
    
    print(f"\n✅ Stake Manager API starting on {args.host}:{args.port}")
    print(f"📝 Wallet: {manager.wallet_name}")
    if config_manager:
        print(f"🔧 Validators configured: {len(config_manager.list_validators())}")
    print()
    
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
