"""
Discord Bot Service Package

This package contains all Discord bot related modules for the Bittensor system.

Modules:
- discord_bot_service: Main Discord bot service (legacy)
- discord_bot_service_enhanced: Enhanced modular Discord bot service
- discord_bot_config: Configuration management
- discord_thread_manager: Thread creation and session management
- discord_chat_handler: Chat message processing and orchestrator communication
- discord_slash_handlers: Slash command handlers
"""

from .discord_bot_service_enhanced import DiscordBotService

__all__ = ['DiscordBotService']
