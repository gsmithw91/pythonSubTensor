#!/usr/bin/env python3
"""
Discord Security Manager
Handles authentication, authorization, and command validation for Discord bot operations
"""

import os
import json
import hashlib
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import uuid
from pathlib import Path

import discord
from discord.ext import commands

from config.logging_config import get_logger

logger = get_logger("discord_security", extra={"service": "discord"})

class SecurityLevel:
    """Security levels for Discord commands"""
    PUBLIC = "public"          # Anyone can use
    AUTHENTICATED = "auth"     # Requires user registration  
    ADMIN = "admin"           # Admin users only
    TRADING = "trading"       # Trading operations (requires additional verification)
    CRITICAL = "critical"     # Critical operations (multi-factor auth)

class DiscordSecurityManager:
    """Manages Discord bot security, authentication, and authorization"""
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path or str(Path(__file__).parent.parent.parent / "data" / "security" / "discord_security.json")
        self.config = self._load_security_config()
        
        # In-memory session tracking
        self.active_sessions: Dict[str, Dict] = {}
        self.pending_operations: Dict[str, Dict] = {}
        
        # Security metrics
        self.security_metrics = {
            "failed_auth_attempts": 0,
            "successful_auths": 0,
            "blocked_commands": 0,
            "trading_operations": 0
        }

    def _load_security_config(self) -> Dict[str, Any]:
        """Load security configuration from file"""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            else:
                # Create default config with primary admin from YAML (fallback to env)
                try:
                    from config.loader import load_config
                    cfg = load_config()
                    admin_ids = (cfg.get('discord') or {}).get('admin_user_ids') if isinstance(cfg.get('discord'), dict) else []
                    primary_admin_id = str((admin_ids or [""])[0]).strip()
                except Exception:
                    primary_admin_id = os.getenv('DISCORD_ADMIN_USER_IDS', '').split(',')[0].strip()
                default_config = {
                    "primary_admin_id": primary_admin_id,  # The only user who can grant admin access
                    "admin_users": [primary_admin_id] if primary_admin_id else [],  # Discord user IDs with admin access
                    "authorized_users": [],  # Registered users
                    "trading_users": [],  # Users authorized for trading
                    "banned_users": [],
                    "security_settings": {
                        "require_2fa_for_trading": True,
                        "max_failed_attempts": 3,
                        "session_timeout_minutes": 60,
                        "require_confirmation_for_large_trades": True,
                        "large_trade_threshold_tao": 1.0
                    },
                    "command_permissions": {
                        SecurityLevel.PUBLIC: ["help", "info", "market_status"],
                        SecurityLevel.AUTHENTICATED: ["portfolio_advice", "trading_advice"],
                        SecurityLevel.ADMIN: ["service_status", "logs", "config"],
                        SecurityLevel.TRADING: ["rebalance_portfolio", "execute_strategy"],
                        SecurityLevel.CRITICAL: ["system_shutdown", "delete_data"]
                    }
                }
                self._save_security_config(default_config)
                return default_config
        except Exception as e:
            logger.error(f"Error loading security config: {e}")
            return {"primary_admin_id": "", "admin_users": [], "authorized_users": [], "trading_users": []}

    def _save_security_config(self, config: Dict[str, Any]):
        """Save security configuration to file"""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving security config: {e}")

    def register_user(self, user_id: int, user_name: str, security_level: str = SecurityLevel.AUTHENTICATED, requester_id: int = None) -> Tuple[bool, str]:
        """Register a new user with specific security level"""
        try:
            user_id_str = str(user_id)
            
            # Check if already registered
            if user_id_str in self.config.get("authorized_users", []):
                return False, "User already registered"
            
            # Add to appropriate security level
            if security_level == SecurityLevel.AUTHENTICATED:
                if "authorized_users" not in self.config:
                    self.config["authorized_users"] = []
                self.config["authorized_users"].append(user_id_str)
            elif security_level == SecurityLevel.ADMIN:
                # Only primary admin can grant admin access
                if requester_id is None:
                    return False, "Admin registration requires requester verification"
                
                primary_admin_id = self.config.get("primary_admin_id")
                if str(requester_id) != primary_admin_id:
                    return False, "Only the primary admin can grant admin access"
                
                if "admin_users" not in self.config:
                    self.config["admin_users"] = []
                self.config["admin_users"].append(user_id_str)
            elif security_level == SecurityLevel.TRADING:
                if "trading_users" not in self.config:
                    self.config["trading_users"] = []
                self.config["trading_users"].append(user_id_str)
            
            self._save_security_config(self.config)
            
            logger.info(f"User registered: {user_name} ({user_id}) at level {security_level}")
            return True, f"Successfully registered at {security_level} level"
            
        except Exception as e:
            logger.error(f"Error registering user: {e}")
            return False, f"Registration failed: {str(e)}"

    def is_primary_admin(self, user_id: int) -> bool:
        """Check if user is the primary admin (only one who can grant admin access)"""
        primary_admin_id = self.config.get("primary_admin_id")
        return str(user_id) == primary_admin_id

    def get_primary_admin_id(self) -> Optional[str]:
        """Get the primary admin ID"""
        return self.config.get("primary_admin_id")

    def can_modify_admin_access(self, requester_id: int) -> Tuple[bool, str]:
        """Check if user can modify admin access (only primary admin)"""
        if not self.is_primary_admin(requester_id):
            return False, "Only the primary admin can modify admin access"
        return True, "Primary admin access confirmed"

    def authenticate_user(self, user_id: int, command_name: str, security_level: str) -> Tuple[bool, str, Dict]:
        """Authenticate user for specific command with required security level"""
        try:
            user_id_str = str(user_id)
            
            # Check if user is banned
            if user_id_str in self.config.get("banned_users", []):
                self.security_metrics["blocked_commands"] += 1
                return False, "User is banned", {}
            
            # Public commands - no auth required
            if security_level == SecurityLevel.PUBLIC:
                return True, "Public access granted", {}
            
            # Check basic authentication
            if security_level == SecurityLevel.AUTHENTICATED:
                if user_id_str in self.config.get("authorized_users", []):
                    return True, "Authenticated access granted", {}
                else:
                    return False, "User not registered. Use /register first", {}
            
            # Admin access
            if security_level == SecurityLevel.ADMIN:
                if user_id_str in self.config.get("admin_users", []):
                    return True, "Admin access granted", {}
                else:
                    return False, "Admin access required", {}
            
            # Trading access
            if security_level == SecurityLevel.TRADING:
                if user_id_str not in self.config.get("authorized_users", []):
                    return False, "Must be registered first", {}
                if user_id_str not in self.config.get("trading_users", []):
                    return False, "Trading authorization required", {}
                
                # Create secure session for trading operations
                session_id = self._create_trading_session(user_id)
                return True, "Trading access granted", {"session_id": session_id}
            
            # Critical operations
            if security_level == SecurityLevel.CRITICAL:
                if user_id_str not in self.config.get("admin_users", []):
                    return False, "Critical operations require admin access", {}
                
                # Require additional confirmation for critical operations
                confirmation_id = self._create_confirmation_request(user_id, command_name)
                return False, f"Critical operation requires confirmation. Use `/confirm {confirmation_id}` within 5 minutes", {"confirmation_id": confirmation_id}
            
            return False, "Unknown security level", {}
            
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False, f"Authentication failed: {str(e)}", {}

    def _create_trading_session(self, user_id: int) -> str:
        """Create a secure trading session"""
        session_id = str(uuid.uuid4())
        self.active_sessions[session_id] = {
            "user_id": user_id,
            "created_at": datetime.now(),
            "expires_at": datetime.now() + timedelta(minutes=self.config.get("security_settings", {}).get("session_timeout_minutes", 60)),
            "operations_count": 0
        }
        return session_id

    def _create_confirmation_request(self, user_id: int, operation: str) -> str:
        """Create a confirmation request for critical operations"""
        confirmation_id = hashlib.sha256(f"{user_id}:{operation}:{time.time()}".encode()).hexdigest()[:8]
        self.pending_operations[confirmation_id] = {
            "user_id": user_id,
            "operation": operation,
            "created_at": datetime.now(),
            "expires_at": datetime.now() + timedelta(minutes=5)
        }
        return confirmation_id

    def validate_trading_session(self, session_id: str, user_id: int) -> Tuple[bool, str]:
        """Validate an active trading session"""
        if session_id not in self.active_sessions:
            return False, "Invalid or expired session"
        
        session = self.active_sessions[session_id]
        
        if session["user_id"] != user_id:
            return False, "Session user mismatch"
        
        if datetime.now() > session["expires_at"]:
            del self.active_sessions[session_id]
            return False, "Session expired"
        
        return True, "Session valid"

    def confirm_critical_operation(self, confirmation_id: str, user_id: int) -> Tuple[bool, str, str]:
        """Confirm a critical operation"""
        if confirmation_id not in self.pending_operations:
            return False, "Invalid or expired confirmation", ""
        
        operation = self.pending_operations[confirmation_id]
        
        if operation["user_id"] != user_id:
            return False, "Confirmation user mismatch", ""
        
        if datetime.now() > operation["expires_at"]:
            del self.pending_operations[confirmation_id]
            return False, "Confirmation expired", ""
        
        operation_name = operation["operation"]
        del self.pending_operations[confirmation_id]
        
        logger.info(f"Critical operation confirmed: {operation_name} by user {user_id}")
        return True, "Operation confirmed", operation_name

    def validate_trade_amount(self, amount: float, user_id: int) -> Tuple[bool, str]:
        """Validate if trade amount requires additional confirmation"""
        settings = self.config.get("security_settings", {})
        
        if settings.get("require_confirmation_for_large_trades", True):
            threshold = settings.get("large_trade_threshold_tao", 1.0)
            if amount > threshold:
                return False, f"Trade amount {amount} TAO exceeds threshold ({threshold} TAO). Additional confirmation required."
        
        return True, "Trade amount validated"

    def get_command_security_level(self, command_name: str) -> str:
        """Get required security level for a command"""
        permissions = self.config.get("command_permissions", {})
        
        for level, commands in permissions.items():
            if command_name in commands:
                return level
        
        # Default to authenticated for unlisted commands
        return SecurityLevel.AUTHENTICATED

    def log_security_event(self, event_type: str, user_id: int, details: Dict[str, Any]):
        """Log security events for auditing"""
        event = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "user_id": user_id,
            "details": details
        }
        
        logger.info(f"Security event: {event_type}", extra={"security_event": event})
        
        # Update metrics
        if event_type == "auth_success":
            self.security_metrics["successful_auths"] += 1
        elif event_type == "auth_failed":
            self.security_metrics["failed_auth_attempts"] += 1
        elif event_type == "command_blocked":
            self.security_metrics["blocked_commands"] += 1
        elif event_type == "trading_operation":
            self.security_metrics["trading_operations"] += 1

    def get_security_status(self) -> Dict[str, Any]:
        """Get current security status and metrics"""
        return {
            "active_sessions": len(self.active_sessions),
            "pending_operations": len(self.pending_operations),
            "registered_users": len(self.config.get("authorized_users", [])),
            "admin_users": len(self.config.get("admin_users", [])),
            "trading_users": len(self.config.get("trading_users", [])),
            "banned_users": len(self.config.get("banned_users", [])),
            "metrics": self.security_metrics.copy()
        }

    def cleanup_expired_sessions(self):
        """Clean up expired sessions and operations"""
        now = datetime.now()
        
        # Clean expired sessions
        expired_sessions = [
            session_id for session_id, session in self.active_sessions.items()
            if now > session["expires_at"]
        ]
        for session_id in expired_sessions:
            del self.active_sessions[session_id]
        
        # Clean expired operations
        expired_operations = [
            op_id for op_id, operation in self.pending_operations.items()
            if now > operation["expires_at"]
        ]
        for op_id in expired_operations:
            del self.pending_operations[op_id]
        
        if expired_sessions or expired_operations:
            logger.info(f"Cleaned up {len(expired_sessions)} sessions and {len(expired_operations)} operations")

def security_required(level: str):
    """Decorator for Discord commands requiring specific security level"""
    def decorator(func):
        func.security_level = level
        return func
    return decorator
