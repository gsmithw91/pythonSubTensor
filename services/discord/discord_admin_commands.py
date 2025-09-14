#!/usr/bin/env python3
"""
Discord Admin Management Commands
Administrative commands for managing user permissions and bot security
"""

import discord
from discord.ext import commands
import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from .discord_security_manager import DiscordSecurityManager, SecurityLevel, security_required
from config.logging_config import get_logger

logger = get_logger('discord_admin', extra={"service": "discord"})

class AdminManagementCommands(commands.Cog):
    """Administrative commands for Discord bot security and user management"""
    
    def __init__(self, bot, security_manager: DiscordSecurityManager = None):
        self.bot = bot
        self.security_manager = security_manager or DiscordSecurityManager()

    async def _check_admin_security(self, interaction: discord.Interaction) -> tuple[bool, str]:
        """Check if user has admin privileges"""
        auth_result, message, context = self.security_manager.authenticate_user(
            interaction.user.id, "admin_command", SecurityLevel.ADMIN
        )
        return auth_result, message

    async def _check_primary_admin_security(self, interaction: discord.Interaction) -> tuple[bool, str]:
        """Check if user is the primary admin (only one who can grant admin access)"""
        if not self.security_manager.is_primary_admin(interaction.user.id):
            return False, "Only the primary admin can perform this action"
        return True, "Primary admin access confirmed"

    @discord.app_commands.command(name="admin_register_user", description="Register a user with specific security level (ADMIN ONLY)")
    @discord.app_commands.describe(
        user="User to register (@mention them)",
        security_level="Security level to grant"
    )
    @discord.app_commands.choices(security_level=[
        discord.app_commands.Choice(name="Authenticated (Basic Access)", value="auth"),
        discord.app_commands.Choice(name="Trading (Portfolio Operations)", value="trading"),
        discord.app_commands.Choice(name="Admin (Full Access)", value="admin")
    ])
    async def admin_register_user(self, interaction: discord.Interaction, user: discord.Member, security_level: str):
        """Register a user with specific security level"""
        # Admin security check
        admin_authorized, admin_message = await self._check_admin_security(interaction)
        if not admin_authorized:
            await interaction.response.send_message(f"❌ {admin_message}", ephemeral=True)
            return
        
        try:
            # Map security level
            level_map = {
                "auth": SecurityLevel.AUTHENTICATED,
                "trading": SecurityLevel.TRADING,
                "admin": SecurityLevel.ADMIN
            }
            
            target_level = level_map.get(security_level, SecurityLevel.AUTHENTICATED)
            
            # If granting admin access, verify primary admin authorization
            if target_level == SecurityLevel.ADMIN:
                primary_authorized, primary_message = await self._check_primary_admin_security(interaction)
                if not primary_authorized:
                    await interaction.response.send_message(f"❌ {primary_message}", ephemeral=True)
                    return
            
            success, message = self.security_manager.register_user(
                user.id, user.display_name, target_level, requester_id=interaction.user.id
            )
            
            if success:
                embed = discord.Embed(
                    title="✅ User Registered",
                    description=f"Successfully registered {user.display_name}",
                    color=0x27AE60,
                    timestamp=datetime.now()
                )
                embed.add_field(name="User", value=f"{user.mention} ({user.id})", inline=True)
                embed.add_field(name="Security Level", value=target_level.upper(), inline=True)
                embed.add_field(name="Registered By", value=interaction.user.display_name, inline=True)
                
                # Add permissions explanation
                permissions = {
                    SecurityLevel.AUTHENTICATED: "Portfolio viewing, strategy generation, market analysis",
                    SecurityLevel.TRADING: "Portfolio execution, rebalancing, trading operations", 
                    SecurityLevel.ADMIN: "Full system access, user management, critical operations"
                }
                
                embed.add_field(
                    name="Granted Permissions",
                    value=permissions.get(target_level, "Basic access"),
                    inline=False
                )
                
                logger.info(f"Admin {interaction.user.id} registered user {user.id} at level {target_level}")
            else:
                embed = discord.Embed(
                    title="❌ Registration Failed",
                    description=message,
                    color=0xE74C3C
                )
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error in admin user registration: {e}")
            await interaction.response.send_message(f"❌ Error registering user: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="admin_list_users", description="List all registered users and their permissions (ADMIN ONLY)")
    async def admin_list_users(self, interaction: discord.Interaction):
        """List all registered users"""
        # Admin security check
        admin_authorized, admin_message = await self._check_admin_security(interaction)
        if not admin_authorized:
            await interaction.response.send_message(f"❌ {admin_message}", ephemeral=True)
            return
        
        try:
            config = self.security_manager.config
            
            embed = discord.Embed(
                title="👥 Registered Users",
                description="Current user security levels",
                color=0x3498DB,
                timestamp=datetime.now()
            )
            
            # Admin users with primary admin highlighted
            admin_users = config.get("admin_users", [])
            primary_admin_id = config.get("primary_admin_id")
            if admin_users:
                admin_list = []
                for user_id in admin_users[:10]:  # Show max 10
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        if user_id == primary_admin_id:
                            admin_list.append(f"🏆 **PRIMARY ADMIN:** {user.display_name} ({user_id})")
                        else:
                            admin_list.append(f"👑 {user.display_name} ({user_id})")
                    except:
                        if user_id == primary_admin_id:
                            admin_list.append(f"🏆 **PRIMARY ADMIN:** Unknown User ({user_id})")
                        else:
                            admin_list.append(f"👑 Unknown User ({user_id})")
                
                embed.add_field(
                    name="🔴 Admin Users",
                    value="\n".join(admin_list) or "None",
                    inline=False
                )
            
            # Trading users
            trading_users = config.get("trading_users", [])
            if trading_users:
                trading_list = []
                for user_id in trading_users[:10]:
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        trading_list.append(f"💰 {user.display_name} ({user_id})")
                    except:
                        trading_list.append(f"💰 Unknown User ({user_id})")
                
                embed.add_field(
                    name="🟡 Trading Users",
                    value="\n".join(trading_list) or "None",
                    inline=False
                )
            
            # Authenticated users
            auth_users = config.get("authorized_users", [])
            if auth_users:
                auth_list = []
                # Show non-admin, non-trading users
                basic_users = [uid for uid in auth_users if uid not in admin_users and uid not in trading_users]
                for user_id in basic_users[:10]:
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        auth_list.append(f"✅ {user.display_name} ({user_id})")
                    except:
                        auth_list.append(f"✅ Unknown User ({user_id})")
                
                if auth_list:
                    embed.add_field(
                        name="🟢 Authenticated Users",
                        value="\n".join(auth_list) or "None",
                        inline=False
                    )
                    
            # Banned users
            banned_users = config.get("banned_users", [])
            if banned_users:
                banned_list = []
                for user_id in banned_users[:5]:
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        banned_list.append(f"🚫 {user.display_name} ({user_id})")
                    except:
                        banned_list.append(f"🚫 Unknown User ({user_id})")
                
                embed.add_field(
                    name="⚫ Banned Users",
                    value="\n".join(banned_list) or "None",
                    inline=False
                )
            
            # Statistics
            total_users = len(set(admin_users + trading_users + auth_users))
            embed.add_field(
                name="📊 Statistics",
                value=f"**Total Registered:** {total_users}\n**Admins:** {len(admin_users)}\n**Trading:** {len(trading_users)}\n**Banned:** {len(banned_users)}",
                inline=True
            )
            
            embed.set_footer(text=f"Requested by {interaction.user.display_name}")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error listing users: {e}")
            await interaction.response.send_message(f"❌ Error listing users: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="admin_revoke_user", description="Revoke user access or downgrade permissions (ADMIN ONLY)")
    @discord.app_commands.describe(
        user="User to modify (@mention them)",
        action="Action to take"
    )
    @discord.app_commands.choices(action=[
        discord.app_commands.Choice(name="Ban User", value="ban"),
        discord.app_commands.Choice(name="Remove Trading Access", value="remove_trading"),
        discord.app_commands.Choice(name="Remove Admin Access", value="remove_admin"),
        discord.app_commands.Choice(name="Complete Removal", value="remove_all")
    ])
    async def admin_revoke_user(self, interaction: discord.Interaction, user: discord.Member, action: str):
        """Revoke or modify user permissions"""
        # Admin security check
        admin_authorized, admin_message = await self._check_admin_security(interaction)
        if not admin_authorized:
            await interaction.response.send_message(f"❌ {admin_message}", ephemeral=True)
            return
        
        try:
            config = self.security_manager.config
            user_id_str = str(user.id)
            
            # Prevent self-modification
            if user.id == interaction.user.id:
                await interaction.response.send_message("❌ Cannot modify your own permissions", ephemeral=True)
                return
            
            action_taken = ""
            
            if action == "ban":
                if "banned_users" not in config:
                    config["banned_users"] = []
                if user_id_str not in config["banned_users"]:
                    config["banned_users"].append(user_id_str)
                    action_taken = "User banned"
                else:
                    action_taken = "User was already banned"
                    
            elif action == "remove_trading":
                if user_id_str in config.get("trading_users", []):
                    config["trading_users"].remove(user_id_str)
                    action_taken = "Trading access revoked"
                else:
                    action_taken = "User did not have trading access"
                    
            elif action == "remove_admin":
                # Only primary admin can remove admin access
                primary_authorized, primary_message = await self._check_primary_admin_security(interaction)
                if not primary_authorized:
                    await interaction.response.send_message(f"❌ {primary_message}", ephemeral=True)
                    return
                    
                if user_id_str in config.get("admin_users", []):
                    # Prevent removing primary admin's own access
                    if self.security_manager.is_primary_admin(user.id):
                        await interaction.response.send_message("❌ Cannot remove primary admin access", ephemeral=True)
                        return
                    config["admin_users"].remove(user_id_str)
                    action_taken = "Admin access revoked"
                else:
                    action_taken = "User did not have admin access"
                    
            elif action == "remove_all":
                # Check if trying to remove primary admin
                if self.security_manager.is_primary_admin(user.id):
                    await interaction.response.send_message("❌ Cannot remove primary admin access", ephemeral=True)
                    return
                    
                # Only primary admin can remove admin access
                if user_id_str in config.get("admin_users", []):
                    primary_authorized, primary_message = await self._check_primary_admin_security(interaction)
                    if not primary_authorized:
                        await interaction.response.send_message(f"❌ {primary_message}", ephemeral=True)
                        return
                
                removed_from = []
                for key in ["admin_users", "trading_users", "authorized_users"]:
                    if user_id_str in config.get(key, []):
                        config[key].remove(user_id_str)
                        removed_from.append(key.replace("_", " ").title())

                if removed_from:
                    action_taken = f"Removed from: {', '.join(removed_from)}"
                else:
                    action_taken = "User was not registered"
            
            # Save configuration
            self.security_manager._save_security_config(config)
            
            embed = discord.Embed(
                title="🔧 User Permissions Modified",
                description=f"Action completed for {user.display_name}",
                color=0xF39C12,
                timestamp=datetime.now()
            )
            
            embed.add_field(name="User", value=f"{user.mention} ({user.id})", inline=True)
            embed.add_field(name="Action", value=action.replace("_", " ").title(), inline=True)
            embed.add_field(name="Result", value=action_taken, inline=True)
            embed.add_field(name="Modified By", value=interaction.user.display_name, inline=False)
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
            logger.info(f"Admin {interaction.user.id} modified user {user.id}: {action} - {action_taken}")
            
        except Exception as e:
            logger.error(f"Error revoking user permissions: {e}")
            await interaction.response.send_message(f"❌ Error modifying user: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="admin_security_status", description="View security metrics and system status (ADMIN ONLY)")
    async def admin_security_status(self, interaction: discord.Interaction):
        """View comprehensive security status"""
        # Admin security check
        admin_authorized, admin_message = await self._check_admin_security(interaction)
        if not admin_authorized:
            await interaction.response.send_message(f"❌ {admin_message}", ephemeral=True)
            return
        
        try:
            # Clean up expired sessions first
            self.security_manager.cleanup_expired_sessions()
            
            status = self.security_manager.get_security_status()
            
            embed = discord.Embed(
                title="🔐 Security Status Dashboard",
                description="Current security metrics and system status",
                color=0x2C3E50,
                timestamp=datetime.now()
            )
            
            # User statistics
            embed.add_field(
                name="👥 User Statistics",
                value=f"**Registered:** {status['registered_users']}\n**Admins:** {status['admin_users']}\n**Trading:** {status['trading_users']}\n**Banned:** {status['banned_users']}",
                inline=True
            )
            
            # Active sessions
            embed.add_field(
                name="🔗 Active Sessions",
                value=f"**Trading Sessions:** {status['active_sessions']}\n**Pending Operations:** {status['pending_operations']}",
                inline=True
            )
            
            # Security metrics
            metrics = status['metrics']
            embed.add_field(
                name="📊 Security Metrics",
                value=f"**Successful Auths:** {metrics.get('successful_auths', 0)}\n**Failed Attempts:** {metrics.get('failed_auth_attempts', 0)}\n**Blocked Commands:** {metrics.get('blocked_commands', 0)}\n**Trading Operations:** {metrics.get('trading_operations', 0)}",
                inline=True
            )
            
            # Security settings
            settings = self.security_manager.config.get("security_settings", {})
            embed.add_field(
                name="⚙️ Security Settings",
                value=f"**2FA for Trading:** {'✅' if settings.get('require_2fa_for_trading') else '❌'}\n**Session Timeout:** {settings.get('session_timeout_minutes', 60)}min\n**Large Trade Threshold:** {settings.get('large_trade_threshold_tao', 1.0)} TAO",
                inline=False
            )
            
            # System health indicators
            health_color = 0x27AE60  # Green
            if metrics.get('failed_auth_attempts', 0) > 10:
                health_color = 0xE74C3C  # Red
            elif metrics.get('failed_auth_attempts', 0) > 5:
                health_color = 0xF39C12  # Orange
            
            embed.color = health_color
            
            embed.set_footer(text=f"Security Dashboard • Accessed by {interaction.user.display_name}")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error getting security status: {e}")
            await interaction.response.send_message(f"❌ Error retrieving security status: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="admin_cleanup_sessions", description="Cleanup expired sessions and operations (ADMIN ONLY)")
    async def admin_cleanup_sessions(self, interaction: discord.Interaction):
        """Manually cleanup expired sessions"""
        # Admin security check
        admin_authorized, admin_message = await self._check_admin_security(interaction)
        if not admin_authorized:
            await interaction.response.send_message(f"❌ {admin_message}", ephemeral=True)
            return
        
        try:
            # Get counts before cleanup
            before_sessions = len(self.security_manager.active_sessions)
            before_operations = len(self.security_manager.pending_operations)
            
            # Perform cleanup
            self.security_manager.cleanup_expired_sessions()
            
            # Get counts after cleanup
            after_sessions = len(self.security_manager.active_sessions)
            after_operations = len(self.security_manager.pending_operations)
            
            cleaned_sessions = before_sessions - after_sessions
            cleaned_operations = before_operations - after_operations
            
            embed = discord.Embed(
                title="🧹 Session Cleanup Complete",
                description="Expired sessions and operations have been cleaned up",
                color=0x27AE60,
                timestamp=datetime.now()
            )
            
            embed.add_field(
                name="📊 Cleanup Results",
                value=f"**Sessions Cleaned:** {cleaned_sessions}\n**Operations Cleaned:** {cleaned_operations}\n**Active Sessions:** {after_sessions}\n**Pending Operations:** {after_operations}",
                inline=False
            )
            
            embed.add_field(name="Initiated By", value=interaction.user.display_name, inline=True)
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
            logger.info(f"Admin {interaction.user.id} performed session cleanup: {cleaned_sessions} sessions, {cleaned_operations} operations")
            
        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
            await interaction.response.send_message(f"❌ Error during cleanup: {str(e)}", ephemeral=True)

async def setup(bot):
    """Setup function for the cog"""
    await bot.add_cog(AdminManagementCommands(bot))
