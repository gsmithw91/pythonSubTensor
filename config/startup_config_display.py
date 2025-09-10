#!/usr/bin/env python3
"""
Startup Configuration Display Utility

Displays key configuration settings when the server starts up,
with special focus on timeout settings and critical service configurations.
"""

import os
from typing import Dict, Any, List, Tuple
from pathlib import Path

try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_bool,
        get_services_config_int,
        get_services_config_float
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
    def get_services_config_float(key_path, env_var=None, default=0.0):
        return float(os.getenv(env_var, str(default)))


class StartupConfigDisplay:
    """Display configuration settings at server startup."""
    
    def __init__(self):
        self.config_sections = self._gather_config_sections()
    
    def _gather_config_sections(self) -> Dict[str, List[Tuple[str, Any, str]]]:
        """Gather configuration values organized by logical sections."""
        
        sections = {
            "🌐 Network & URLs": [
                ("Backend URL", get_services_config("urls.backend_base_url", "BACKEND_BASE_URL", "http://127.0.0.1:5001"), "Main API endpoint"),
                ("Frontend URL", get_services_config("urls.frontend_base_url", "FRONTEND_BASE_URL", "http://127.0.0.1:3000"), "React UI endpoint"),
                ("TAO Stats URL", get_services_config("urls.taostats_base_url", "TAOSTATS_BASE_URL", "https://taostats.io/"), "Market data source"),
                ("Flask Host", get_services_config("flask.host", "FLASK_HOST", "127.0.0.1"), "Server bind address"),
                ("Flask Debug", get_services_config_bool("flask.debug", "FLASK_DEBUG", False), "Development mode"),
            ],
            
            "⏱️  TIMEOUT SETTINGS": [
                ("🤖 Discord Chat Timeout", f"{get_services_config_int('discord.chat_timeout_seconds', 'DISCORD_CHAT_TIMEOUT_SECONDS', 1200)}s", "Max time for Discord responses"),
                ("🔄 Orchestrator Timeout", f"{get_services_config_int('orchestrator.chat_timeout_seconds', 'ORCHESTRATOR_CHAT_TIMEOUT_SECONDS', 1200)}s", "Max orchestrator execution time"),
                ("📞 API Rate Limit", f"{get_services_config_float('rate_limiting.command_rate_limit_seconds', 'COMMAND_RATE_LIMIT_SECONDS', 2.0)}s", "Minimum time between API calls"),
                ("📖 Discord Read Buffer", f"{get_services_config_int('discord.chat_read_timeout_buffer', 'DISCORD_CHAT_READ_TIMEOUT_BUFFER', 120)}s", "Extra read timeout buffer"),
            ],
            
            "🤖 Discord Configuration": [
                ("Bot Enabled", get_services_config_bool("services.discord_bot.enabled", "ENABLE_DISCORD_BOT", True), "Discord bot service status"),
                ("Create Threads", get_services_config_bool("discord.create_threads", "DISCORD_CREATE_THREADS", True), "Auto-create conversation threads"),
                ("Sensitive DM Only", get_services_config_bool("discord.sensitive_dm_only", "DISCORD_SENSITIVE_DM_ONLY", True), "Restrict sensitive commands to DMs"),
                ("Interim Status", get_services_config_bool("discord.interim_status", "DISCORD_INTERIM_STATUS", True), "Show processing status messages"),
                ("Max Attachment Size", f"{get_services_config_int('discord.max_attachment_bytes', 'DISCORD_MAX_ATTACHMENT_BYTES', 8388608) / (1024*1024):.1f}MB", "File upload limit"),
            ],
            
            "🚨 Alert Services": [
                ("Price Alerts", get_services_config_bool("services.price_alert_service.enabled", "ENABLE_PRICE_ALERT_SERVICE", True), "Price movement notifications"),
                ("All Subnet Alerts", get_services_config_bool("services.all_subnet_alert_service.enabled", "ENABLE_ALL_SUBNET_ALERT_SERVICE", True), "Market-wide subnet alerts"),
                ("Portfolio Risk Alerts", get_services_config_bool("services.portfolio_risk_alert_service.enabled", "ENABLE_PORTFOLIO_RISK_ALERT_SERVICE", False), "Risk monitoring alerts"),
                ("Alert Tiers", get_services_config_bool("services.alert_tiers.enabled", "ALERT_TIERS_ENABLED", True), "Tiered alert system"),
                ("Price Alert Interval", f"{get_services_config_int('price_alerts.interval_seconds', 'PRICE_ALERT_INTERVAL_SECONDS', 900)}s", "Price check frequency"),
            ],
            
            "💾 Database & Data": [
                ("Generic DB", get_services_config("database.generic_db_path", "GENERIC_DB_PATH", "data/system.db"), "Main system database"),
                ("OHLC DB", get_services_config("ohlc.db_path", "OHLC_DB_PATH", "data/market_data.db"), "Market data database"),
                ("API Rate DB", get_services_config("api_rate.db_path", "API_RATE_DB_PATH", "data/api_rate_manager.db"), "API usage tracking"),
                ("OHLC Ingestion", get_services_config_bool("services.ohlc_db_ingest.enabled", "OHLC_DB_INGEST", True), "Market data collection"),
                ("Data Host Dir", get_services_config("data.host_dir", "DATA_HOST_DIR", "./data"), "Main data directory"),
            ],
            
            "🧠 AI Models": [
                ("Default Model", get_services_config("models.ollama_model", "OLLAMA_MODEL", "llama3.1"), "Primary LLM model"),
                ("Simple Tasks", get_services_config("models.ollama_model_simple", "OLLAMA_MODEL_SIMPLE", "llama3.1"), "Lightweight operations"),
                ("Complex Tasks", get_services_config("models.ollama_model_complex", "OLLAMA_MODEL_COMPLEX", "gpt-oss:20b"), "Heavy processing"),
                ("Vision Model", get_services_config("models.ollama_vision_model", "OLLAMA_VISION_MODEL", "gemma3"), "Image processing"),
            ],
            
            "⚖️  Risk Management": [
                ("Min Free TAO", get_services_config_float("risk_management.guard_min_free_tao", "GUARD_MIN_FREE_TAO", 0.0), "Minimum liquid balance"),
                ("Drawdown Warning", f"{get_services_config_float('risk_management.guard_drawdown_warn_pct', 'GUARD_DRAWDOWN_WARN_PCT', 10.0)}%", "Portfolio loss threshold"),
                ("Auto Rebalance", get_services_config_bool("risk_management.auto_rebalance.enable", "AUTO_REBALANCE_ENABLE", True), "Automatic portfolio rebalancing"),
                ("Rebalance Delay", f"{get_services_config_int('risk_management.auto_rebalance.delay_seconds', 'AUTO_REBALANCE_DELAY_SECONDS', 300)}s", "Post-execution rebalance delay"),
            ],
        }
        
        return sections
    
    def display_startup_config(self, logger=None):
        """Display all configuration sections in a formatted manner."""
        
        # Create the display
        lines = []
        lines.append("=" * 80)
        lines.append("🚀 SERVER CONFIGURATION SUMMARY")
        lines.append("=" * 80)
        
        for section_name, configs in self.config_sections.items():
            lines.append(f"\n{section_name}")
            lines.append("-" * len(section_name.encode('utf-8')))
            
            # Find the longest key for alignment
            max_key_len = max(len(key) for key, _, _ in configs) if configs else 0
            
            for key, value, description in configs:
                # Format the value with appropriate styling
                if isinstance(value, bool):
                    value_str = "✅ Enabled" if value else "❌ Disabled"
                elif key.endswith("Timeout") or "timeout" in key.lower():
                    # Highlight timeouts in yellow/warning color
                    value_str = f"⏱️  {value}"
                else:
                    value_str = str(value)
                
                # Create aligned output
                key_padded = key.ljust(max_key_len)
                lines.append(f"  {key_padded} : {value_str}")
                if description:
                    lines.append(f"    {''.ljust(max_key_len)}   └─ {description}")
        
        lines.append("\n" + "=" * 80)
        lines.append("🎯 Key Points:")
        lines.append("• Discord timeout is set to handle long-running operations")
        lines.append("• Rate limiting prevents API overuse")
        lines.append("• All timeouts can be adjusted via YAML config or environment variables")
        lines.append("• Configuration loaded from: config/services/services_config.yaml")
        lines.append("=" * 80)
        
        # Display the configuration
        full_output = "\n".join(lines)
        
        if logger:
            # Log each line separately for better formatting in logs
            for line in lines:
                logger.info(line)
        else:
            print(full_output)
        
        return full_output
    
    def get_critical_timeouts(self) -> Dict[str, int]:
        """Get critical timeout values for monitoring."""
        return {
            "discord_chat_timeout": get_services_config_int("discord.chat_timeout_seconds", "DISCORD_CHAT_TIMEOUT_SECONDS", 1200),
            "orchestrator_timeout": get_services_config_int("orchestrator.chat_timeout_seconds", "ORCHESTRATOR_CHAT_TIMEOUT_SECONDS", 1200),
            "rate_limit_seconds": get_services_config_float("rate_limiting.command_rate_limit_seconds", "COMMAND_RATE_LIMIT_SECONDS", 2.0),
            "discord_read_buffer": get_services_config_int("discord.chat_read_timeout_buffer", "DISCORD_CHAT_READ_TIMEOUT_BUFFER", 120),
        }
    
    def check_timeout_warnings(self, logger=None) -> List[str]:
        """Check for potentially problematic timeout configurations."""
        warnings = []
        timeouts = self.get_critical_timeouts()
        
        # Check for very short timeouts that might cause issues
        if timeouts["discord_chat_timeout"] < 300:
            warnings.append("⚠️  Discord chat timeout is very short (<5min) - may cause truncated responses")
        
        if timeouts["orchestrator_timeout"] < 300:
            warnings.append("⚠️  Orchestrator timeout is very short (<5min) - may interrupt complex workflows")
        
        if timeouts["rate_limit_seconds"] < 1:
            warnings.append("⚠️  Rate limit is very aggressive (<1s) - may cause API throttling")
        
        # Check for very long timeouts that might hang
        if timeouts["discord_chat_timeout"] > 3600:
            warnings.append("ℹ️  Discord chat timeout is very long (>1hr) - responses may appear hung")
        
        if timeouts["orchestrator_timeout"] > 3600:
            warnings.append("ℹ️  Orchestrator timeout is very long (>1hr) - operations may appear hung")
        
        if warnings:
            warning_msg = "\n🚨 TIMEOUT CONFIGURATION WARNINGS:\n" + "\n".join(warnings)
            if logger:
                logger.warning(warning_msg)
            else:
                print(warning_msg)
        
        return warnings


# Convenience functions for easy import
def display_startup_configuration(logger=None) -> str:
    """Display configuration at startup. Returns the full configuration text."""
    display = StartupConfigDisplay()
    return display.display_startup_config(logger)

def get_critical_timeouts() -> Dict[str, int]:
    """Get critical timeout values."""
    display = StartupConfigDisplay()
    return display.get_critical_timeouts()

def check_timeout_warnings(logger=None) -> List[str]:
    """Check for timeout configuration warnings."""
    display = StartupConfigDisplay()
    return display.check_timeout_warnings(logger)
