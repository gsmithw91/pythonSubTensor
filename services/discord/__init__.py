"""
Discord Bot Service Package

Lightweight initializer — import concrete modules directly when needed, e.g.:
    from services.discord.discord_chat_handler import handle_chat_message
"""

# Expose module names for IDEs without importing heavy Discord deps here
__all__ = [
    'discord_bot_service',
    'discord_bot_service_enhanced',
    'discord_bot_config',
    'discord_thread_manager',
    'discord_chat_handler',
    'discord_slash_handlers',
    'discord_admin_commands',
    'discord_trading_commands',
    'discord_portfolio_commands',
    'discord_security_manager',
]
