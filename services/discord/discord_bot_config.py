#!/usr/bin/env python3
"""
Discord Bot Configuration Management

Centralized configuration handling for the Discord bot service.
"""

import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

# Import the new configuration loader
try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_bool,
        get_services_config_int,
        parse_int_list_from_env_or_config,
        parse_str_list_from_env_or_config
    )
except ImportError:
    # Fallback to environment-only if config loader not available
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_bool(key_path, env_var=None, default=False):
        val = os.getenv(env_var, str(default))
        return val.lower() in ("1", "true", "yes", "on")
    def get_services_config_int(key_path, env_var=None, default=0):
        return int(os.getenv(env_var, str(default)))
    def parse_int_list_from_env_or_config(config_path, env_var, default=""):
        return _parse_int_list(os.getenv(env_var, default))
    def parse_str_list_from_env_or_config(config_path, env_var, default=""):
        return _parse_str_list(os.getenv(env_var, default))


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
    frontend_base_url: Optional[str] = None
    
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

    # Critical alert mentions
    critical_mention_enable: bool = False
    critical_mention_users: List[int] = None
    critical_mention_roles: List[int] = None
    critical_mention_text: str = ""

    # Conversation logging controls
    conversation_logging_enabled: bool = True
    conversation_log_to_channel: bool = False
    conversation_log_truncate_chars: int = 800
    
    @classmethod
    def from_environment(cls) -> 'DiscordBotConfig':
        """Create configuration from YAML config with environment variable fallbacks."""
        
        # Required token (still from environment for security)
        token = os.getenv("DISCORD_BOT_TOKEN")
        if not token:
            raise ValueError("DISCORD_BOT_TOKEN environment variable is required")
        
        # Parse configuration using YAML first, then environment fallbacks
        config = cls(
            token=token,
            default_channel_id=_parse_int(str(get_services_config("discord.default_channel_id", "DISCORD_CHANNEL_ID", ""))),
            backend_base_url=get_services_config("urls.backend_base_url", "BACKEND_BASE_URL", "http://127.0.0.1:5001").rstrip("/"),
            frontend_base_url=get_services_config("urls.frontend_base_url", "FRONTEND_BASE_URL", "http://127.0.0.1:3000").rstrip("/"),
            
            # Access control (sensitive - keep in env)
            allowed_guilds=parse_int_list_from_env_or_config("discord.access.allowed_guilds", "DISCORD_ALLOWED_GUILDS"),
            allowed_channels=parse_int_list_from_env_or_config("discord.access.allowed_channels", "DISCORD_ALLOWED_CHANNELS"),
            allowed_roles=parse_str_list_from_env_or_config("discord.access.allowed_roles", "DISCORD_ALLOWED_ROLES"),
            admin_role=os.getenv("DISCORD_ADMIN_ROLE"),  # Keep sensitive
            # Accept both legacy access-scoped path and current top-level path
            admin_user_ids=(
                parse_int_list_from_env_or_config("discord.access.admin_user_ids", "DISCORD_ADMIN_USER_IDS")
                or parse_int_list_from_env_or_config("discord.admin_user_ids", "DISCORD_ADMIN_USER_IDS")
            ),
            
            # Channel settings (sensitive - keep in env)
            log_channel_id=_parse_int(str(get_services_config("discord.log_channel_id", "DISCORD_LOG_CHANNEL_ID", ""))),
            alert_dm_user_id=_parse_int(str(get_services_config("discord.alert_dm_user_id", "DISCORD_ALERT_DM_USER_ID", ""))),
            
            # Thread settings (non-sensitive - use YAML)
            create_threads=get_services_config_bool("discord.create_threads", "DISCORD_CREATE_THREADS", True),
            thread_auto_archive_duration=get_services_config_int("discord.thread_auto_archive_duration", "DISCORD_THREAD_AUTO_ARCHIVE", 60),
            thread_name_template=get_services_config("discord.thread_name_template", "DISCORD_THREAD_NAME_TEMPLATE", "Chat with {bot_name}"),
            
            # Rate limiting and timeouts (non-sensitive - use YAML)
            rate_limit_seconds=get_services_config_int("rate_limiting.command_rate_limit_seconds", "COMMAND_RATE_LIMIT_SECONDS", 2),
            chat_timeout_seconds=get_services_config_int("discord.chat_timeout_seconds", "DISCORD_CHAT_TIMEOUT_SECONDS", 
                get_services_config_int("orchestrator.chat_timeout_seconds", "ORCHESTRATOR_CHAT_TIMEOUT_SECONDS", 240)),
            
            # Feature flags (non-sensitive - use YAML)
            verbose_tool_calls=get_services_config_bool("discord.verbose_tool_calls", "VERBOSE_TOOL_CALLS", False),
            interim_status_enabled=get_services_config_bool("discord.interim_status", "DISCORD_INTERIM_STATUS", True),
            sensitive_dm_only=get_services_config_bool("discord.sensitive_dm_only", "DISCORD_SENSITIVE_DM_ONLY", True),
            
            # Session and file settings (non-sensitive - use YAML)
            session_file_path=get_services_config("discord.session_path", "DISCORD_SESSION_PATH", "data/bot_sessions.json"),
            max_attachment_bytes=get_services_config_int("discord.max_attachment_bytes", "DISCORD_MAX_ATTACHMENT_BYTES", 8 * 1024 * 1024),
            
            # Mentions for critical alerts (non-sensitive - use YAML)
            critical_mention_enable=get_services_config_bool("discord.critical_mention_enable", "DISCORD_CRITICAL_MENTION_ENABLE", False),
            critical_mention_users=parse_int_list_from_env_or_config("discord.critical_mention_users", "DISCORD_CRITICAL_MENTION_USER_IDS"),
            critical_mention_roles=parse_int_list_from_env_or_config("discord.critical_mention_roles", "DISCORD_CRITICAL_MENTION_ROLE_IDS"),
            critical_mention_text=get_services_config("discord.critical_mention_text", "DISCORD_CRITICAL_MENTION_TEXT", ""),
            
            # Conversation logging flags (non-sensitive - use YAML/env)
            conversation_logging_enabled=get_services_config_bool("discord.conversation_logging_enabled", "DISCORD_CONVERSATION_LOG_ENABLED", True),
            conversation_log_to_channel=get_services_config_bool("discord.conversation_log_to_channel", "DISCORD_CONVERSATION_LOG_TO_CHANNEL", False),
            conversation_log_truncate_chars=get_services_config_int("discord.conversation_log_truncate_chars", "DISCORD_CONVERSATION_LOG_TRUNCATE_CHARS", 800),
        )
        
        # Set stake admin IDs (sensitive - keep in env)
        # Priority order:
        # 1) Explicit env var DISCORD_STAKE_WRITE_ADMIN_USER_IDS (comma-separated IDs)
        # 2) YAML at discord.access.stake_write_admin_ids (legacy path)
        # 3) YAML at discord.stake_write_admin_user_ids (current config path)
        # 4) Fallback to admin_user_ids
        env_ids = parse_int_list_from_env_or_config("", "DISCORD_STAKE_WRITE_ADMIN_USER_IDS")
        # Support both legacy and current access-level keys
        access_ids_legacy = parse_int_list_from_env_or_config("discord.access.stake_write_admin_user_ids", "DISCORD_STAKE_WRITE_ADMIN_USER_IDS")
        access_ids = parse_int_list_from_env_or_config("discord.access.stake_write_admin_ids", "DISCORD_STAKE_WRITE_ADMIN_USER_IDS")
        top_level_ids = parse_int_list_from_env_or_config("discord.stake_write_admin_user_ids", "DISCORD_STAKE_WRITE_ADMIN_USER_IDS")
        config.stake_write_admin_ids = (
            env_ids or access_ids_legacy or access_ids or top_level_ids or config.admin_user_ids or []
        )
        
        # Debug visibility: log effective admin/stake IDs once during startup
        try:
            from config.logging_config import get_logger as _gl
            _lg = _gl("discord_config", extra={"service":"discord"})
            _lg.info(
                "Discord config loaded | admins=%s | stake_writers=%s",
                ",".join(str(x) for x in (config.admin_user_ids or [])) or "-",
                ",".join(str(x) for x in (config.stake_write_admin_ids or [])) or "-",
            )
        except Exception:
            pass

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
