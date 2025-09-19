#!/usr/bin/env python3
from __future__ import annotations
"""
Discord Chat Handler

Handles chat message processing, orchestrator communication, and response formatting.
"""

import asyncio
import os
import time
import requests
from typing import Optional, Dict, Any

try:
    import discord
except ImportError:
    discord = None

from config.logging_config import get_logger
discord_chat_logger = get_logger("discord_chat_handler", extra={"service":"discord"})

from config.logging_config import get_logger as _get_logger
from config.services_config_loader import get_services_config_int
from logs.logger import log_discord_conversation
logger = _get_logger("discord_chat", extra={"service":"discord"})


class ChatHandler:
    """Handles Discord chat interactions and orchestrator communication."""
    
    def __init__(self, config, thread_manager, metrics_tracker):
        self.config = config
        self.thread_manager = thread_manager
        self.metrics = metrics_tracker
    
    def is_bot_mentioned(self, message: discord.Message, bot_user) -> tuple[bool, str]:
        """Check if bot is mentioned and return cleaned content."""
        content = message.content or ""
        
        # DMs are always addressed to the bot
        if message.guild is None:
            return True, content.strip()
        
        # Check for mentions in guild messages
        if bot_user:
            mention_variants = [f"<@{bot_user.id}>", f"<@!{bot_user.id}>"]
            for mention in mention_variants:
                if mention in content:
                    content = content.replace(mention, "").strip()
                    return True, content
        
        return False, content
    
    def _compose_ack(self, content: str) -> Optional[str]:
        try:
            text = (content or '').lower()
            intents = []
            if any(k in text for k in ["stake", "unstake", "wallet", "balance"]):
                intents.append("check stake & wallet")
            if "strategy" in text:
                intents.append("prepare strategy suggestions")
            if any(k in text for k in ["live", "subnet", "returns", "price"]):
                intents.append("pull live subnet/returns data")
            if not intents:
                return None
            return "Got it — I'll " + ", then ".join(intents) + ". This may take ~30s."
        except Exception:
            return None

    async def create_status_message(self, channel: discord.abc.Messageable) -> Optional[discord.Message]:
        """Create interim status message if enabled."""
        if not self.config.interim_status_enabled:
            return None
        
        try:
            embed = discord.Embed(title="Working…", color=0x2563EB)
            eta = max(10, min(120, self.config.chat_timeout_seconds))
            embed.description = f"I’m on it — running agents now. Expect ~{int(eta)}s."
            embed.add_field(name="Status", value="Starting", inline=True)
            
            return await channel.send(embed=embed)
        except Exception as e:
            logger.debug(f"Failed to create status message: {e}")
            return None
    
    async def update_status_message(self, status_msg: Optional[discord.Message], 
                                  elapsed_time: float, success: bool = True, 
                                  error_msg: str = None) -> None:
        """Update the interim status message."""
        if not status_msg:
            return
        
        try:
            if success:
                embed = discord.Embed(title="Completed", description=f"Ready in {elapsed_time:.1f}s", color=0x22c55e)
                embed.add_field(name="Result", value="See message below", inline=False)
            else:
                embed = discord.Embed(
                    title="Error",
                    description=error_msg or "An error occurred",
                    color=0xEF4444
                )
            
            await status_msg.edit(embed=embed)
        except Exception as e:
            logger.debug(f"Failed to update status message: {e}")
    
    async def send_orchestrator_request(self, content: str, session_id: str, capabilities: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Send request to orchestrator backend."""
        def _make_request():
            url = f"{self.config.backend_base_url}/api/chat"
            # Allow extra read timeout buffer beyond orchestrator chat timeout
            try:
                buffer = int(get_services_config_int("discord.chat_read_timeout_buffer", "DISCORD_CHAT_READ_TIMEOUT_BUFFER", 60))
            except Exception:
                buffer = 60
            read_timeout = max(30, self.config.chat_timeout_seconds + buffer)
            # Compose supplemental Discord context to help orchestrator route intent and permissions
            default_caps = {"admin_only": True, "can_execute_stake": False}
            discord_context: Dict[str, Any] = {}
            try:
                # Best-effort import to avoid circulars
                from .discord_bot_config import DiscordBotConfig  # type: ignore
                # We can’t access the user ID here directly; include session-only context.
                # Downstream, the backend will fetch per-session history and can ask clarifying questions.
                discord_context = {
                    "source": "discord",
                    "capabilities": (capabilities if capabilities is not None else default_caps),
                }
            except Exception:
                # Even if imports fail, include default capabilities for consistent behavior
                discord_context = {
                    "source": "discord",
                    "capabilities": (capabilities if capabilities is not None else default_caps),
                }

            payload = {
                "message": content,
                "session_id": session_id,
                "context": {"discord": discord_context},
            }
            response = requests.post(
                url,
                json=payload,
                timeout=(10, read_timeout),
            )
            response.raise_for_status()
            return response.json()
        
        return await asyncio.to_thread(_make_request)
    
    async def send_response_chunks(self, channel: discord.abc.Messageable, text: str) -> None:
        """Send response text in chunks to handle Discord's message length limit."""
        # Discord message length cap is 2000 characters
        chunk_size = 1900  # Leave some buffer
        
        for i in range(0, len(text), chunk_size):
            chunk = text[i:i + chunk_size]
            try:
                await channel.send(chunk)
            except Exception as e:
                logger.error(f"Failed to send message chunk: {e}")
                # Try to send error message if possible
                try:
                    await channel.send(f"Error sending response: {e}")
                except:
                    pass
                break
    
    async def send_verbose_info(self, channel: discord.abc.Messageable, 
                              orchestrator_result: Dict[str, Any]) -> None:
        """Send verbose tool call information if enabled."""
        if not self.config.verbose_tool_calls:
            return
        
        try:
            if isinstance(orchestrator_result, dict) and orchestrator_result:
                preview = ', '.join(list(orchestrator_result.keys())[:5])
                await channel.send(f"(verbose) agent_results keys: {preview}")
        except Exception as e:
            logger.debug(f"Failed to send verbose info: {e}")
    
    async def handle_chat_message(self, message: discord.Message, bot_user) -> None:
        """Main chat message handler."""
        try:
            # Check if bot is mentioned and get cleaned content
            is_addressed, content = self.is_bot_mentioned(message, bot_user)
            if not is_addressed or not content:
                return
            
            # Create thread if needed
            target_channel = await self.thread_manager.create_thread_if_needed(message, bot_user)
            
            # Start typing indicator
            async with await self.thread_manager.send_typing_indicator(target_channel):
                # Natural acknowledgement
                try:
                    ack = self._compose_ack(content)
                    if ack:
                        await target_channel.send(ack)
                except Exception:
                    pass
                # Create status message
                status_msg = await self.create_status_message(target_channel)
                start_time = time.monotonic() if hasattr(time, 'monotonic') else time.time()
                
                try:
                    # Get session ID for this channel/thread
                    channel_id = self.thread_manager.get_effective_channel_id(target_channel)
                    session_id = self.thread_manager.session_manager.get_session_id(channel_id)
                    
                    logger.info(f"Processing chat message in {'thread' if hasattr(target_channel, 'parent') else 'channel'} {channel_id}, session: {session_id}")
                    # Structured inbound log
                    if getattr(self.config, 'conversation_logging_enabled', True):
                        try:
                            trunc = int(getattr(self.config, 'conversation_log_truncate_chars', 800) or 800)
                            log_discord_conversation(
                                event="inbound",
                                user_id=int(message.author.id) if getattr(message, 'author', None) else None,
                                username=getattr(message.author, 'name', None),
                                guild_id=int(message.guild.id) if message.guild is not None else None,
                                channel_id=int(getattr(target_channel, 'id', 0)) or str(getattr(target_channel, 'id', '')),
                                channel_type=("dm" if message.guild is None else ("thread" if hasattr(target_channel, 'parent') else "channel")),
                                thread_id=int(getattr(target_channel, 'id', 0)) if hasattr(target_channel, 'parent') else None,
                                message_id=int(getattr(message, 'id', 0)) or None,
                                session_id=session_id,
                                is_admin=bool(self.config.admin_user_ids and int(message.author.id) in self.config.admin_user_ids),
                                is_dm=(message.guild is None),
                                content=(content[:trunc] if isinstance(content, str) else content),
                                success=True,
                            )
                        except Exception:
                            pass
                    
                    # Determine capability flags for orchestrator
                    is_admin = False
                    can_write = False
                    try:
                        # self.config is DiscordBotConfig
                        is_admin = bool(self.config.admin_user_ids and int(message.author.id) in self.config.admin_user_ids)
                        can_write = bool(self.config.stake_write_admin_ids and int(message.author.id) in self.config.stake_write_admin_ids)
                    except Exception:
                        is_admin = False
                        can_write = False

                    caps = {
                        "is_admin": is_admin,
                        "can_execute_stake": can_write,
                        "dm": (message.guild is None),
                        # helpful identity context for downstream agents
                        "user_id": int(getattr(message.author, 'id', 0)) if getattr(message, 'author', None) else None,
                        "username": getattr(message.author, 'name', None),
                        "guild_id": int(getattr(message.guild, 'id', 0)) if message.guild is not None else None,
                        "channel_id": int(getattr(self.thread_manager.get_effective_channel_id(target_channel), 'real', 0)) if hasattr(self.thread_manager, 'get_effective_channel_id') else (int(getattr(target_channel, 'id', 0)) if hasattr(target_channel, 'id') else None),
                    }

                    # Send request to orchestrator with capabilities
                    response = await self.send_orchestrator_request(content, session_id, caps)
                    
                    # Calculate elapsed time
                    elapsed = (time.monotonic() - start_time) if hasattr(time, 'monotonic') else 0
                    
                    # Update status message
                    await self.update_status_message(status_msg, elapsed, success=True)
                    
                    # Send response
                    response_text = response.get("response") or "(no response)"
                    await self.send_response_chunks(target_channel, response_text)
                    
                    # Send verbose info if enabled
                    orchestrator_result = response.get("orchestrator_result")
                    await self.send_verbose_info(target_channel, orchestrator_result)
                    
                    # Update metrics
                    self.metrics["commands"] += 1
                    
                    logger.info(f"Chat response sent successfully in {elapsed:.2f}s")
                    # Structured outbound log
                    if getattr(self.config, 'conversation_logging_enabled', True):
                        try:
                            trunc = int(getattr(self.config, 'conversation_log_truncate_chars', 800) or 800)
                            log_discord_conversation(
                                event="outbound",
                                user_id=int(message.author.id) if getattr(message, 'author', None) else None,
                                username=getattr(message.author, 'name', None),
                                guild_id=int(message.guild.id) if message.guild is not None else None,
                                channel_id=int(getattr(target_channel, 'id', 0)) or str(getattr(target_channel, 'id', '')),
                                channel_type=("dm" if message.guild is None else ("thread" if hasattr(target_channel, 'parent') else "channel")),
                                thread_id=int(getattr(target_channel, 'id', 0)) if hasattr(target_channel, 'parent') else None,
                                message_id=int(getattr(message, 'id', 0)) or None,
                                session_id=session_id,
                                is_admin=is_admin,
                                is_dm=(message.guild is None),
                                response=(response_text[:trunc] if isinstance(response_text, str) else response_text),
                                success=True,
                                latency_ms=int(elapsed * 1000) if elapsed else None,
                            )
                        except Exception:
                            pass
                    
                except Exception as e:
                    import requests as _requests
                    logger.exception(f"Chat handler failed: {e}")
                    elapsed = (time.monotonic() - start_time) if hasattr(time, 'monotonic') else 0
                    # Special handling for backend read timeouts
                    if isinstance(e, _requests.exceptions.ReadTimeout):
                        # Inform user that the backend is still working and suggest next steps
                        try:
                            await self.update_status_message(status_msg, elapsed, success=False, error_msg=f"Backend still processing after {int(elapsed)}s; will likely complete soon.")
                        except Exception:
                            pass
                        # Build status URL for this session
                        status_url = f"{self.config.backend_base_url}/api/chat/status/{session_id}"
                        msg = (
                            "Still working on that request (backend exceeded the Discord read timeout).\n"
                            f"- Elapsed: {int(elapsed)}s (timeout configured: {self.config.chat_timeout_seconds}s + buffer).\n"
                            f"- Status: {status_url}\n"
                            "- Tip: run the task as a workflow for better progress visibility."
                        )
                        try:
                            # Add a small link button view for quick status check
                            view = None
                            if discord is not None:
                                try:
                                    view = discord.ui.View()
                                    view.add_item(discord.ui.Button(label="Check status", url=status_url))
                                    # Optional: Link to dashboard
                                    dash_url = (self.config.frontend_base_url or self.config.backend_base_url or "http://127.0.0.1:5001").rstrip('/')
                                    view.add_item(discord.ui.Button(label="Open Dashboard", url=dash_url))
                                except Exception:
                                    view = None
                            await target_channel.send(content=msg, view=view)  # type: ignore[arg-type]
                        except Exception:
                            pass
                    else:
                        # Generic error path
                        try:
                            await self.update_status_message(status_msg, elapsed, success=False, error_msg=str(e))
                        except Exception:
                            pass
                        try:
                            await target_channel.send(f"Error: {e}")
                        except Exception:
                            pass
                    # Structured error log
                    if getattr(self.config, 'conversation_logging_enabled', True):
                        try:
                            trunc = int(getattr(self.config, 'conversation_log_truncate_chars', 800) or 800)
                            log_discord_conversation(
                                event="error",
                                user_id=int(message.author.id) if getattr(message, 'author', None) else None,
                                username=getattr(message.author, 'name', None),
                                guild_id=int(message.guild.id) if message.guild is not None else None,
                                channel_id=int(getattr(target_channel, 'id', 0)) or str(getattr(target_channel, 'id', '')),
                                channel_type=("dm" if message.guild is None else ("thread" if hasattr(target_channel, 'parent') else "channel")),
                                thread_id=int(getattr(target_channel, 'id', 0)) if hasattr(target_channel, 'parent') else None,
                                message_id=int(getattr(message, 'id', 0)) or None,
                                session_id=session_id,
                                is_admin=is_admin,
                                is_dm=(message.guild is None),
                                content=(content[:trunc] if isinstance(content, str) else content),
                                reason=str(e),
                                success=False,
                                latency_ms=int(elapsed * 1000) if elapsed else None,
                            )
                        except Exception:
                            pass
                    # Update metrics
                    self.metrics["errors"] += 1
        
        except Exception as e:
            logger.exception(f"Unexpected error in chat handler: {e}")


class MessageValidator:
    """Validates messages and user permissions."""
    
    def __init__(self, config):
        self.config = config
        self._last_used: Dict[int, float] = {}
    
    def is_user_allowed(self, user: discord.User, guild: Optional[discord.Guild] = None) -> bool:
        """Check if user is allowed to interact with the bot."""
        # Admin-only check
        if self.config.admin_user_ids and int(user.id) not in self.config.admin_user_ids:
            return False
        
        return True
    
    def is_guild_allowed(self, guild: Optional[discord.Guild]) -> bool:
        """Check if guild is allowed."""
        if guild is None:  # DMs are always allowed
            return True
        
        return self.config.is_guild_allowed(guild.id)
    
    def is_channel_allowed(self, channel) -> bool:
        """Check if channel is allowed."""
        if hasattr(channel, 'guild') and channel.guild is None:  # DMs
            return True
        
        if hasattr(channel, 'id'):
            return self.config.is_channel_allowed(channel.id)
        
        return True
    
    def check_rate_limit(self, user_id: int) -> bool:
        """Check if user is within rate limits."""
        now = time.time()
        last_used = self._last_used.get(user_id, 0)
        
        if now - last_used < self.config.rate_limit_seconds:
            return False
        
        self._last_used[user_id] = now
        return True
    
    def evaluate_message(self, message: discord.Message) -> tuple[bool, str]:
        """Return (allowed, reason) for validation. reason in {'ok','admin','guild','channel','rate_limit','bot'}"""
        if message.author.bot:
            return False, 'bot'
        if not self.is_user_allowed(message.author, message.guild):
            return False, 'admin'
        if not self.is_guild_allowed(message.guild):
            return False, 'guild'
        if not self.is_channel_allowed(message.channel):
            return False, 'channel'
        if not self.check_rate_limit(message.author.id):
            return False, 'rate_limit'
        return True, 'ok'

    # Back-compat
    def validate_message(self, message: discord.Message) -> bool:
        ok, _ = self.evaluate_message(message)
        return ok
