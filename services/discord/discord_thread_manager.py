#!/usr/bin/env python3
"""
Discord Thread Management

Handles thread creation, session management, and message routing for Discord interactions.
"""

import json
import os
import uuid
from typing import Dict, Optional, Any
from pathlib import Path

try:
    import discord
except ImportError:
    discord = None

from config.logging_config import get_logger
discord_thread_logger = get_logger("discord_thread_manager", extra={"service":"discord"})

logger = get_logger("discord_thread", extra={"service":"discord"})


class ThreadSessionManager:
    """Manages Discord thread sessions and message routing."""
    
    def __init__(self, session_file_path: str = "data/bot_sessions.json"):
        self.session_file_path = session_file_path
        self._sessions: Dict[int, str] = {}
        self._thread_parents: Dict[int, int] = {}  # thread_id -> parent_channel_id
        self._load_sessions()
    
    def _load_sessions(self) -> None:
        """Load session data from file."""
        try:
            if os.path.exists(self.session_file_path):
                with open(self.session_file_path, 'r') as f:
                    data = json.load(f)
                    self._sessions = {int(k): v for k, v in data.get('sessions', {}).items()}
                    self._thread_parents = {int(k): int(v) for k, v in data.get('thread_parents', {}).items()}
                logger.info(f"Loaded {len(self._sessions)} sessions and {len(self._thread_parents)} thread mappings")
        except Exception as e:
            logger.warning(f"Failed to load sessions: {e}")
            self._sessions = {}
            self._thread_parents = {}
    
    def _save_sessions(self) -> None:
        """Save session data to file."""
        try:
            os.makedirs(os.path.dirname(self.session_file_path), exist_ok=True)
            data = {
                'sessions': {str(k): v for k, v in self._sessions.items()},
                'thread_parents': {str(k): str(v) for k, v in self._thread_parents.items()}
            }
            with open(self.session_file_path, 'w') as f:
                json.dump(data, f, indent=2)
            logger.debug(f"Saved {len(self._sessions)} sessions to {self.session_file_path}")
        except Exception as e:
            logger.error(f"Failed to save sessions: {e}")
    
    def get_session_id(self, channel_or_thread_id: int) -> str:
        """Get or create session ID for a channel or thread."""
        # Check if this is a thread and get its parent session if it exists
        if channel_or_thread_id in self._thread_parents:
            parent_id = self._thread_parents[channel_or_thread_id]
            if parent_id in self._sessions:
                # Use parent channel's session for thread continuity
                session_id = self._sessions[parent_id]
                # Also map the thread directly to this session
                self._sessions[channel_or_thread_id] = session_id
                self._save_sessions()
                logger.info(f"Thread {channel_or_thread_id} inheriting session {session_id} from parent {parent_id}")
                return session_id
        
        # Get existing session or create new one
        session_id = self._sessions.get(channel_or_thread_id)
        if not session_id:
            session_id = str(uuid.uuid4())
            self._sessions[channel_or_thread_id] = session_id
            self._save_sessions()
            logger.info(f"Created new session {session_id} for channel/thread {channel_or_thread_id}")
        
        return session_id
    
    def register_thread(self, thread_id: int, parent_channel_id: int) -> None:
        """Register a thread with its parent channel."""
        self._thread_parents[thread_id] = parent_channel_id
        logger.info(f"Registered thread {thread_id} with parent channel {parent_channel_id}")
        
        # Inherit parent's session if it exists
        if parent_channel_id in self._sessions:
            parent_session = self._sessions[parent_channel_id]
            self._sessions[thread_id] = parent_session
            logger.info(f"Thread {thread_id} inheriting session {parent_session} from parent")
        
        self._save_sessions()
    
    def cleanup_old_sessions(self, max_age_days: int = 7) -> None:
        """Clean up old sessions (placeholder for future implementation)."""
        # TODO: Implement session cleanup based on last activity
        pass


class ThreadManager:
    """Manages Discord thread creation and interaction."""
    
    def __init__(self, config, session_manager: ThreadSessionManager):
        self.config = config
        self.session_manager = session_manager
    
    async def create_thread_if_needed(self, message: discord.Message, bot_user) -> discord.abc.Messageable:
        """Create a thread for the conversation if configured and not already in one."""
        target_channel = message.channel
        
        # Only create threads in guild text channels, not in DMs or existing threads
        if (self.config.create_threads and 
            message.guild is not None and 
            isinstance(message.channel, discord.TextChannel) and 
            message.thread is None):
            
            try:
                thread_name = self.config.thread_name_template.format(
                    bot_name=bot_user.display_name if bot_user else "Bot"
                )
                
                # Create thread with auto-archive duration
                thread = await message.create_thread(
                    name=thread_name,
                    auto_archive_duration=self.config.thread_auto_archive_duration
                )
                
                # Register the thread with session manager
                self.session_manager.register_thread(thread.id, message.channel.id)
                
                logger.info(f"Created thread {thread.id} '{thread_name}' in channel {message.channel.id}")
                target_channel = thread
                
            except discord.Forbidden:
                logger.warning(f"No permission to create thread in channel {message.channel.id}")
            except discord.HTTPException as e:
                logger.warning(f"Failed to create thread in channel {message.channel.id}: {e}")
            except Exception as e:
                logger.error(f"Unexpected error creating thread: {e}")
        
        return target_channel
    
    def get_effective_channel_id(self, channel: discord.abc.Messageable) -> int:
        """Get the effective channel ID for session management."""
        if hasattr(channel, 'id'):
            return channel.id
        return 0
    
    async def send_typing_indicator(self, channel: discord.abc.Messageable) -> discord.abc.Messageable:
        """Start typing indicator and return the channel context manager."""
        try:
            return channel.typing()
        except Exception as e:
            logger.warning(f"Failed to start typing indicator: {e}")
            # Return a dummy context manager that does nothing
            class DummyTyping:
                async def __aenter__(self):
                    return self
                async def __aexit__(self, *args):
                    pass
            return DummyTyping()
