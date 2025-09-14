#!/usr/bin/env python3
"""
Secure Discord Portfolio Management Commands
Handles portfolio rebalancing workflows with orchestrator integration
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

# Import orchestrator tools
try:
    from tools.tools_orchestrator import (
        execute_agent_command,
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced
    )
    from agents.orchestrator_agent import build_orchestrator_agent
    orchestrator_available = True
except ImportError:
    orchestrator_available = False

logger = get_logger('discord_portfolio', extra={"service": "discord"})

class PortfolioRebalanceCommands(commands.Cog):
    """Secure Discord commands for portfolio rebalancing with orchestrator integration"""
    
    def __init__(self, bot, orchestrator_agent=None, orchestrator_config=None):
        self.bot = bot
        self.security_manager = DiscordSecurityManager()
        self.orchestrator_agent = orchestrator_agent
        self.orchestrator_config = orchestrator_config or {}
        
        # Active rebalancing sessions
        self.active_rebalances: Dict[str, Dict] = {}
        
        # Initialize orchestrator if not provided
        if not self.orchestrator_agent and orchestrator_available:
            try:
                self.orchestrator_agent, self.orchestrator_config = build_orchestrator_agent()
                logger.info("Orchestrator agent initialized for Discord bot")
            except Exception as e:
                logger.error(f"Failed to initialize orchestrator agent: {e}")

    async def _check_security(self, interaction: discord.Interaction, command_name: str, security_level: str) -> tuple[bool, str, dict]:
        """Check security for command execution"""
        auth_result, message, context = self.security_manager.authenticate_user(
            interaction.user.id, command_name, security_level
        )
        
        if not auth_result:
            self.security_manager.log_security_event(
                "auth_failed", 
                interaction.user.id, 
                {"command": command_name, "reason": message}
            )
        else:
            self.security_manager.log_security_event(
                "auth_success", 
                interaction.user.id, 
                {"command": command_name}
            )
        
        return auth_result, message, context

    @discord.app_commands.command(name="register", description="Register for trading access")
    async def register(self, interaction: discord.Interaction):
        """Register user for authenticated Discord bot access"""
        success, message = self.security_manager.register_user(
            interaction.user.id, 
            interaction.user.display_name, 
            SecurityLevel.AUTHENTICATED
        )
        
        if success:
            embed = discord.Embed(
                title="✅ Registration Successful",
                description=f"Welcome {interaction.user.display_name}! You now have authenticated access.",
                color=0x27AE60,
                timestamp=datetime.now()
            )
            embed.add_field(
                name="Available Commands", 
                value="• `/portfolio_status` - View current portfolio\n• `/request_rebalance` - Request portfolio rebalancing\n• `/trading_advice` - Get AI trading advice", 
                inline=False
            )
            embed.add_field(
                name="Next Steps", 
                value="Contact an admin to request trading authorization for portfolio rebalancing.", 
                inline=False
            )
        else:
            embed = discord.Embed(
                title="❌ Registration Failed",
                description=message,
                color=0xE74C3C
            )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.app_commands.command(name="portfolio_status", description="View your current portfolio status")
    @security_required(SecurityLevel.AUTHENTICATED)
    async def portfolio_status(self, interaction: discord.Interaction):
        """Get current portfolio status via orchestrator"""
        # Security check
        auth_result, auth_message, context = await self._check_security(
            interaction, "portfolio_status", SecurityLevel.AUTHENTICATED
        )
        
        if not auth_result:
            await interaction.response.send_message(f"❌ {auth_message}", ephemeral=True)
            return
        
        await interaction.response.defer(thinking=True)
        
        try:
            if not self.orchestrator_agent:
                await interaction.followup.send("❌ Orchestrator not available", ephemeral=True)
                return
            
            # Execute portfolio status command via orchestrator
            state = {
                "messages": [{"role": "user", "content": "Get my current portfolio status with balances and staking positions"}],
                "workflow_context": {"discord_user": interaction.user.id},
                "agent_results": {},
                "execution_history": [],
                "active_workflow_id": None
            }
            
            result_state = self.orchestrator_agent.invoke(state, self.orchestrator_config)
            
            if result_state.get("messages"):
                ai_response = result_state['messages'][-1].content
                
                # Create portfolio status embed
                embed = discord.Embed(
                    title="💼 Portfolio Status",
                    description="Current Bittensor portfolio analysis",
                    color=0x3498DB,
                    timestamp=datetime.now()
                )
                
                # Truncate response for Discord
                if len(ai_response) > 1800:
                    ai_response = ai_response[:1800] + "..."
                
                embed.add_field(name="📊 Current Status", value=f"```{ai_response}```", inline=False)
                embed.add_field(
                    name="⚡ Actions Available", 
                    value="• `/request_rebalance` - Request portfolio optimization\n• `/trading_advice` - Get AI recommendations", 
                    inline=False
                )
                embed.set_footer(text=f"Requested by {interaction.user.display_name}")
                
                await interaction.followup.send(embed=embed)
            else:
                await interaction.followup.send("❌ No portfolio data available", ephemeral=True)
                
        except Exception as e:
            logger.error(f"Error getting portfolio status: {e}")
            await interaction.followup.send(f"❌ Error retrieving portfolio status: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="request_rebalance", description="Request AI-powered portfolio rebalancing strategy")
    @discord.app_commands.describe(
        strategy_type="Type of rebalancing strategy",
        risk_level="Your risk tolerance level",
        target_amount="Target amount in TAO (optional)"
    )
    @discord.app_commands.choices(strategy_type=[
        discord.app_commands.Choice(name="Conservative (Stability Focus)", value="conservative"),
        discord.app_commands.Choice(name="Balanced (Growth & Stability)", value="balanced"), 
        discord.app_commands.Choice(name="Aggressive (High Growth)", value="aggressive"),
        discord.app_commands.Choice(name="Smart Rebalance (AI Optimized)", value="smart")
    ])
    @discord.app_commands.choices(risk_level=[
        discord.app_commands.Choice(name="Low Risk", value="low"),
        discord.app_commands.Choice(name="Medium Risk", value="medium"),
        discord.app_commands.Choice(name="High Risk", value="high")
    ])
    async def request_rebalance(
        self, 
        interaction: discord.Interaction, 
        strategy_type: str = "balanced",
        risk_level: str = "medium",
        target_amount: float = 0.0
    ):
        """Request portfolio rebalancing strategy via orchestrator"""
        # Security check - authenticated users can request strategies
        auth_result, auth_message, context = await self._check_security(
            interaction, "request_rebalance", SecurityLevel.AUTHENTICATED
        )
        
        if not auth_result:
            await interaction.response.send_message(f"❌ {auth_message}", ephemeral=True)
            return
        
        await interaction.response.defer(thinking=True)
        
        try:
            if not self.orchestrator_agent:
                await interaction.followup.send("❌ Orchestrator not available", ephemeral=True)
                return
            
            # Create rebalancing request via orchestrator
            rebalance_query = f"""
            Generate a {strategy_type} portfolio rebalancing strategy with {risk_level} risk tolerance.
            {f'Target amount: {target_amount} TAO' if target_amount > 0 else 'Use available balance'}
            
            Please:
            1. Analyze current portfolio performance
            2. Identify optimization opportunities 
            3. Generate specific rebalancing recommendations
            4. Provide risk assessment and execution plan
            """
            
            state = {
                "messages": [{"role": "user", "content": rebalance_query}],
                "workflow_context": {
                    "discord_user": interaction.user.id,
                    "strategy_type": strategy_type,
                    "risk_level": risk_level,
                    "target_amount": target_amount
                },
                "agent_results": {},
                "execution_history": [],
                "active_workflow_id": f"discord_rebalance_{interaction.user.id}_{int(datetime.now().timestamp())}"
            }
            
            result_state = self.orchestrator_agent.invoke(state, self.orchestrator_config)
            
            if result_state.get("messages"):
                ai_response = result_state['messages'][-1].content
                
                # Store rebalancing session
                session_id = f"rebalance_{interaction.user.id}_{int(datetime.now().timestamp())}"
                self.active_rebalances[session_id] = {
                    "user_id": interaction.user.id,
                    "strategy_type": strategy_type,
                    "risk_level": risk_level,
                    "target_amount": target_amount,
                    "generated_at": datetime.now(),
                    "orchestrator_state": result_state,
                    "status": "strategy_generated"
                }
                
                # Create rebalancing strategy embed
                embed = discord.Embed(
                    title=f"🎯 {strategy_type.title()} Rebalancing Strategy",
                    description=f"AI-generated portfolio optimization strategy",
                    color=0xE67E22,
                    timestamp=datetime.now()
                )
                
                embed.add_field(
                    name="📋 Strategy Parameters",
                    value=f"**Type:** {strategy_type.title()}\n**Risk Level:** {risk_level.title()}\n**Target:** {f'{target_amount} TAO' if target_amount > 0 else 'Available Balance'}",
                    inline=True
                )
                
                # Truncate AI response for Discord
                if len(ai_response) > 1200:
                    ai_response = ai_response[:1200] + "..."
                
                embed.add_field(name="🤖 AI Recommendations", value=f"```{ai_response}```", inline=False)
                
                # Add execution options
                embed.add_field(
                    name="⚡ Next Steps",
                    value=f"**Strategy ID:** `{session_id}`\n\n🔒 **For Execution:** Contact admin for trading authorization\n📊 **Review:** Use `/portfolio_status` to verify current state",
                    inline=False
                )
                
                embed.add_field(
                    name="⚠️ Important",
                    value="This is a strategy recommendation only. Execution requires trading authorization and additional security verification.",
                    inline=False
                )
                
                embed.set_footer(text=f"Generated for {interaction.user.display_name}")
                
                await interaction.followup.send(embed=embed)
                
                # Log the strategy generation
                logger.info(f"Rebalancing strategy generated for user {interaction.user.id}: {session_id}")
                
            else:
                await interaction.followup.send("❌ Failed to generate rebalancing strategy", ephemeral=True)
                
        except Exception as e:
            logger.error(f"Error generating rebalancing strategy: {e}")
            await interaction.followup.send(f"❌ Error generating strategy: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="execute_rebalance", description="Execute a generated rebalancing strategy (TRADING AUTH REQUIRED)")
    @discord.app_commands.describe(session_id="Strategy session ID from /request_rebalance")
    async def execute_rebalance(self, interaction: discord.Interaction, session_id: str):
        """Execute rebalancing strategy via orchestrator (requires trading authorization)"""
        # Security check - requires trading authorization
        auth_result, auth_message, context = await self._check_security(
            interaction, "execute_rebalance", SecurityLevel.TRADING
        )
        
        if not auth_result:
            await interaction.response.send_message(f"❌ {auth_message}", ephemeral=True)
            return
        
        await interaction.response.defer(thinking=True)
        
        try:
            # Validate session
            if session_id not in self.active_rebalances:
                await interaction.followup.send("❌ Invalid or expired strategy session", ephemeral=True)
                return
            
            session = self.active_rebalances[session_id]
            if session["user_id"] != interaction.user.id:
                await interaction.followup.send("❌ Strategy session belongs to different user", ephemeral=True)
                return
            
            # Validate trading session from security context
            trading_session = context.get("session_id")
            if trading_session:
                session_valid, session_message = self.security_manager.validate_trading_session(trading_session, interaction.user.id)
                if not session_valid:
                    await interaction.followup.send(f"❌ Trading session invalid: {session_message}", ephemeral=True)
                    return
            
            if not self.orchestrator_agent:
                await interaction.followup.send("❌ Orchestrator not available", ephemeral=True)
                return
            
            # Execute the rebalancing strategy via orchestrator
            execution_query = f"""
            Execute the portfolio rebalancing strategy from session {session_id}.
            
            Strategy details:
            - Type: {session['strategy_type']}
            - Risk Level: {session['risk_level']}
            - Target Amount: {session['target_amount']} TAO
            
            Please:
            1. Validate current portfolio state
            2. Execute the recommended rebalancing actions
            3. Provide execution confirmation and results
            4. Update portfolio tracking
            """
            
            state = {
                "messages": [{"role": "user", "content": execution_query}],
                "workflow_context": {
                    "discord_user": interaction.user.id,
                    "execution_session": session_id,
                    "trading_session": trading_session
                },
                "agent_results": session.get("orchestrator_state", {}).get("agent_results", {}),
                "execution_history": [],
                "active_workflow_id": f"discord_execution_{session_id}"
            }
            
            result_state = self.orchestrator_agent.invoke(state, self.orchestrator_config)
            
            if result_state.get("messages"):
                ai_response = result_state['messages'][-1].content
                
                # Update session status
                session["status"] = "executed"
                session["executed_at"] = datetime.now()
                session["execution_result"] = ai_response
                
                # Create execution result embed
                embed = discord.Embed(
                    title="✅ Rebalancing Executed",
                    description=f"Portfolio rebalancing strategy has been executed",
                    color=0x27AE60,
                    timestamp=datetime.now()
                )
                
                embed.add_field(
                    name="📋 Execution Details",
                    value=f"**Strategy:** {session['strategy_type'].title()}\n**Session:** `{session_id}`\n**Status:** Completed",
                    inline=True
                )
                
                # Truncate execution result for Discord
                if len(ai_response) > 1400:
                    ai_response = ai_response[:1400] + "..."
                
                embed.add_field(name="🤖 Execution Results", value=f"```{ai_response}```", inline=False)
                
                embed.add_field(
                    name="📊 Next Steps",
                    value="• Use `/portfolio_status` to verify new portfolio state\n• Monitor performance in the React dashboard\n• Review execution logs in the backend",
                    inline=False
                )
                
                embed.set_footer(text=f"Executed by {interaction.user.display_name}")
                
                await interaction.followup.send(embed=embed)
                
                # Log the execution
                self.security_manager.log_security_event(
                    "trading_operation",
                    interaction.user.id,
                    {
                        "operation": "portfolio_rebalance",
                        "session_id": session_id,
                        "strategy_type": session['strategy_type']
                    }
                )
                
                logger.info(f"Portfolio rebalancing executed for user {interaction.user.id}: {session_id}")
                
            else:
                await interaction.followup.send("❌ Failed to execute rebalancing strategy", ephemeral=True)
                
        except Exception as e:
            logger.error(f"Error executing rebalancing strategy: {e}")
            await interaction.followup.send(f"❌ Error executing strategy: {str(e)}", ephemeral=True)

    @discord.app_commands.command(name="my_strategies", description="View your generated rebalancing strategies")
    async def my_strategies(self, interaction: discord.Interaction):
        """View user's rebalancing strategies"""
        # Security check
        auth_result, auth_message, context = await self._check_security(
            interaction, "my_strategies", SecurityLevel.AUTHENTICATED
        )
        
        if not auth_result:
            await interaction.response.send_message(f"❌ {auth_message}", ephemeral=True)
            return
        
        # Find user's strategies
        user_strategies = {
            sid: session for sid, session in self.active_rebalances.items()
            if session["user_id"] == interaction.user.id
        }
        
        if not user_strategies:
            embed = discord.Embed(
                title="📋 My Strategies",
                description="No rebalancing strategies found. Use `/request_rebalance` to generate one.",
                color=0x95A5A6
            )
        else:
            embed = discord.Embed(
                title="📋 My Rebalancing Strategies",
                description=f"Found {len(user_strategies)} strategy session(s)",
                color=0x3498DB,
                timestamp=datetime.now()
            )
            
            for session_id, session in list(user_strategies.items())[:5]:  # Show max 5
                status_emoji = "✅" if session["status"] == "executed" else "⏳"
                strategy_info = f"{status_emoji} **{session['strategy_type'].title()}** ({session['risk_level']} risk)\n"
                strategy_info += f"Generated: {session['generated_at'].strftime('%Y-%m-%d %H:%M')}\n"
                if session.get("executed_at"):
                    strategy_info += f"Executed: {session['executed_at'].strftime('%Y-%m-%d %H:%M')}"
                else:
                    strategy_info += "Status: Ready for execution"
                
                embed.add_field(
                    name=f"Strategy `{session_id[:12]}...`",
                    value=strategy_info,
                    inline=False
                )
        
        embed.set_footer(text=f"Requested by {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.app_commands.command(name="security_status", description="View your security status and permissions")
    async def security_status(self, interaction: discord.Interaction):
        """View user's security status"""
        user_id_str = str(interaction.user.id)
        config = self.security_manager.config
        
        is_admin = user_id_str in config.get("admin_users", [])
        is_authorized = user_id_str in config.get("authorized_users", [])
        is_trading = user_id_str in config.get("trading_users", [])
        is_banned = user_id_str in config.get("banned_users", [])
        
        embed = discord.Embed(
            title="🔐 Security Status",
            description=f"Security permissions for {interaction.user.display_name}",
            color=0x3498DB,
            timestamp=datetime.now()
        )
        
        status_text = ""
        if is_banned:
            status_text = "❌ **BANNED** - Access denied"
            embed.color = 0xE74C3C
        elif is_admin:
            status_text = "👑 **ADMIN** - Full access"
            embed.color = 0xF39C12
        elif is_trading:
            status_text = "💰 **TRADING** - Portfolio execution authorized"
            embed.color = 0x27AE60
        elif is_authorized:
            status_text = "✅ **AUTHENTICATED** - Basic access"
        else:
            status_text = "❌ **UNREGISTERED** - Use `/register` to get access"
            embed.color = 0x95A5A6
        
        embed.add_field(name="👤 Access Level", value=status_text, inline=False)
        
        # Available commands based on permissions
        commands = []
        if is_admin:
            commands = ["All commands available"]
        elif is_trading:
            commands = ["Portfolio management", "Strategy execution", "Trading operations"]
        elif is_authorized:
            commands = ["Portfolio viewing", "Strategy generation", "Market analysis"]
        else:
            commands = ["Registration only"]
        
        embed.add_field(name="⚡ Available Commands", value="\n".join(f"• {cmd}" for cmd in commands), inline=False)
        
        if not is_trading and is_authorized:
            embed.add_field(
                name="📈 Request Trading Access",
                value="Contact an admin to request trading authorization for portfolio execution.",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot):
    """Setup function for the cog"""
    await bot.add_cog(PortfolioRebalanceCommands(bot))
