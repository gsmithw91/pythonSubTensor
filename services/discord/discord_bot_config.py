#!/usr/bin/env python3
"""
Discord Bot Configuration Management

Centralized configuration handling for the Discord bot service.
"""

import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


def _parse_int_list(env_var: str) -> List[int]:
    """Parse comma-separated integers from environment variable."""
    try:
        return [int(x.strip()) for x in env_var.split(",") if x.strip()]
    except Exception:
        return []


def _parse_str_list(env_var: str) -> List[str]:
    """Parse comma-separated strings from environment variable."""
    try:
        return [x.strip() for x in env_var.split(",") if x.strip()]
    except Exception:
        return []


def _parse_int(env_var: str) -> Optional[int]:
    """Parse single integer from environment variable."""
    try:
        return int(env_var) if env_var else None
    except Exception:
        return None


@dataclass
class DiscordBotConfig:
    """Configuration class for Discord bot settings."""
    
    # Core bot settings
    token: str
    default_channel_id: Optional[int] = None
    backend_base_url: str = "http://127.0.0.1:5001"
    
    # Access control
    allowed_guilds: List[int] = None
    allowed_channels: List[int] = None
    allowed_roles: List[str] = None
    admin_role: Optional[str] = None
    admin_user_ids: List[int] = None
    
    # Channel settings
    log_channel_id: Optional[int] = None
    alert_dm_user_id: Optional[int] = None
    
    # Thread and interaction settings
    create_threads: bool = True
    thread_auto_archive_duration: int = 60  # minutes
    thread_name_template: str = "Chat with {bot_name}"
    
    # Rate limiting
    rate_limit_seconds: int = 2
    chat_timeout_seconds: int = 120
    
    # Feature flags
    verbose_tool_calls: bool = False
    interim_status_enabled: bool = True
    sensitive_dm_only: bool = True
    
    # Stake permissions
    stake_write_admin_ids: List[int] = None
    
    # Session management
    session_file_path: str = "data/bot_sessions.json"
    max_attachment_bytes: int = 8 * 1024 * 1024
    
    @classmethod
    def from_environment(cls) -> 'DiscordBotConfig':
        """Create configuration from environment variables."""
        
        # Required token
        token = os.getenv("DISCORD_BOT_TOKEN")
        if not token:
            raise ValueError("DISCORD_BOT_TOKEN environment variable is required")
        
        # Parse all environment variables
        config = cls(
            token=token,
            default_channel_id=_parse_int(os.getenv("DISCORD_CHANNEL_ID")),
            backend_base_url=os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:5001").rstrip("/"),
            
            # Access control
            allowed_guilds=_parse_int_list(os.getenv("DISCORD_ALLOWED_GUILDS", "")),
            allowed_channels=_parse_int_list(os.getenv("DISCORD_ALLOWED_CHANNELS", "")),
            allowed_roles=_parse_str_list(os.getenv("DISCORD_ALLOWED_ROLES", "")),
            admin_role=os.getenv("DISCORD_ADMIN_ROLE"),
            admin_user_ids=_parse_int_list(os.getenv("DISCORD_ADMIN_USER_IDS", "")),
            
            # Channel settings
            log_channel_id=_parse_int(os.getenv("DISCORD_LOG_CHANNEL_ID")),
            alert_dm_user_id=_parse_int(os.getenv("DISCORD_ALERT_DM_USER_ID")),
            
            # Thread settings
            create_threads=os.getenv("DISCORD_CREATE_THREADS", "1") in ("1", "true", "True"),
            thread_auto_archive_duration=int(os.getenv("DISCORD_THREAD_AUTO_ARCHIVE", "60")),
            thread_name_template=os.getenv("DISCORD_THREAD_NAME_TEMPLATE", "Chat with {bot_name}"),
            
            # Rate limiting and timeouts
            rate_limit_seconds=int(os.getenv("COMMAND_RATE_LIMIT_SECONDS", "2")),
            chat_timeout_seconds=int(
                os.getenv("DISCORD_CHAT_TIMEOUT_SECONDS") or
                os.getenv("ORCHESTRATOR_CHAT_TIMEOUT_SECONDS") or
                "240"
            ),
            
            # Feature flags
            verbose_tool_calls=os.getenv("VERBOSE_TOOL_CALLS", "0") in ("1", "true", "True"),
            interim_status_enabled=os.getenv("DISCORD_INTERIM_STATUS", "1") in ("1", "true", "True"),
            sensitive_dm_only=os.getenv("DISCORD_SENSITIVE_DM_ONLY", "1") in ("1", "true", "True"),
            
            # Session and file settings
            session_file_path=os.getenv("DISCORD_SESSION_PATH", "data/bot_sessions.json"),
            max_attachment_bytes=int(os.getenv("DISCORD_MAX_ATTACHMENT_BYTES", str(8 * 1024 * 1024))),
        )
        
        # Set stake admin IDs (defaults to admin_user_ids if not specified)
        config.stake_write_admin_ids = (
            _parse_int_list(os.getenv("DISCORD_STAKE_WRITE_ADMIN_USER_IDS", "")) or
            config.admin_user_ids or
            []
        )
        
        return config
    
    def is_admin_user(self, user_id: int) -> bool:
        """Check if user is an admin."""
        return self.admin_user_ids and int(user_id) in self.admin_user_ids
    
    def can_write_stakes(self, user_id: int) -> bool:
        """Check if user can perform stake write operations."""
        return self.stake_write_admin_ids and int(user_id) in self.stake_write_admin_ids
    
    def is_guild_allowed(self, guild_id: int) -> bool:
        """Check if guild is allowed."""
        return not self.allowed_guilds or guild_id in self.allowed_guilds
    
    def is_channel_allowed(self, channel_id: int) -> bool:
        """Check if channel is allowed."""
        return not self.allowed_channels or channel_id in self.allowed_channels
