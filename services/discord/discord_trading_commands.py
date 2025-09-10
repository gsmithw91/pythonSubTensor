#!/usr/bin/env python3
"""
Enhanced Discord Trading Commands
Provides Discord slash commands for AI-powered trading advice
"""

import discord
from discord.ext import commands
import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from tools.tools_trading_advisor import (
    get_trading_advice,
    get_quick_market_assessment,
    analyze_portfolio_recommendations,
    assess_subnet_opportunities,
    get_risk_adjusted_advice,
    create_automated_trading_plan
)
from logs.logger import get_logger

logger = get_logger('discord_trading')

class TradingCommands(commands.Cog):
    """Discord commands for AI-powered trading advice"""
    
    def __init__(self, bot):
        self.bot = bot

    @discord.app_commands.command(name="trading_advice", description="Get AI-powered trading advice")
    @discord.app_commands.describe(
        question="Your trading question (e.g., 'Should I buy more TAO?')",
        mode="Trading mode: manual (guidance) or automated (execution)"
    )
    @discord.app_commands.choices(mode=[
        discord.app_commands.Choice(name="Manual (Guidance Only)", value="manual"),
        discord.app_commands.Choice(name="Automated (With Execution)", value="automated")
    ])
    async def trading_advice(self, interaction: discord.Interaction, question: str, mode: str = "manual"):
        """Get comprehensive AI trading advice"""
        await interaction.response.defer(thinking=True)
        
        try:
            logger.info(f"Discord trading advice request: {question} (mode: {mode})")
            
            # Get trading advice
            result = get_trading_advice.invoke({
                'query': question,
                'mode': mode
            })
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            confidence = result.get('confidence_score', 0)
            risk_assessment = result.get('risk_assessment', {})
            
            # Create embed
            embed = discord.Embed(
                title="🤖 AI Trading Advisor",
                description=f"**Question:** {question}",
                color=0x2E86C1,
                timestamp=datetime.now()
            )
            
            # Add confidence and risk indicators
            confidence_emoji = "🟢" if confidence >= 80 else "🟡" if confidence >= 60 else "🔴"
            risk_level = risk_assessment.get('risk_level', 'UNKNOWN')
            risk_emoji = "🟢" if risk_level == "LOW" else "🟡" if risk_level == "MEDIUM" else "🔴"
            
            embed.add_field(
                name="📊 Analysis Summary", 
                value=f"{confidence_emoji} **Confidence:** {confidence:.1f}%\n{risk_emoji} **Risk Level:** {risk_level}\n⚙️ **Mode:** {mode.upper()}", 
                inline=False
            )
            
            # Add market analysis (truncated for Discord)
            market_analysis = advice.get('market_analysis', '')
            if isinstance(market_analysis, dict):
                market_analysis = market_analysis.get('raw_advice', 'No analysis available')
            
            if len(market_analysis) > 800:
                market_analysis = market_analysis[:800] + "..."
            
            embed.add_field(
                name="📈 Market Analysis", 
                value=f"```{market_analysis}```" if market_analysis else "No analysis available", 
                inline=False
            )
            
            # Add recommended actions
            actions = result.get('recommended_actions', [])
            if actions:
                action_text = ""
                for i, action in enumerate(actions[:3], 1):  # Show max 3 actions
                    action_type = action.get('action', 'HOLD')
                    subnet = action.get('subnet', 'N/A')
                    reasoning = action.get('reasoning', 'No reasoning provided')[:100]
                    
                    action_emoji = "🟢" if action_type == "BUY" else "🔴" if action_type == "SELL" else "🔵"
                    action_text += f"{action_emoji} **{action_type}** Subnet {subnet}\n{reasoning}...\n\n"
                
                embed.add_field(name="🎯 Recommended Actions", value=action_text or "No specific actions", inline=False)
            
            # Add execution plan for automated mode
            if mode == "automated":
                execution_plan = advice.get('execution_plan', {})
                if execution_plan.get('auto_execute'):
                    embed.add_field(
                        name="🤖 Automated Execution", 
                        value="✅ **Auto-execution enabled**\n⚠️ Trades will execute automatically with risk checks", 
                        inline=False
                    )
                else:
                    embed.add_field(
                        name="🤖 Automated Execution", 
                        value="❌ **Auto-execution disabled**\nManual confirmation required", 
                        inline=False
                    )
            
            embed.set_footer(text="Use /portfolio for current holdings • /market_status for live data")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord trading advice: {e}")
            await interaction.followup.send(f"❌ Error getting trading advice: {str(e)}")

    @discord.app_commands.command(name="market_status", description="Get quick market assessment")
    async def market_status(self, interaction: discord.Interaction):
        """Get quick market overview and conditions"""
        await interaction.response.defer(thinking=True)
        
        try:
            result = get_quick_market_assessment.invoke({})
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            
            embed = discord.Embed(
                title="📊 Market Status",
                description="Current Bittensor market conditions",
                color=0x27AE60,
                timestamp=datetime.now()
            )
            
            # Extract market summary
            market_analysis = advice.get('market_analysis', '')
            if isinstance(market_analysis, dict):
                market_analysis = market_analysis.get('raw_advice', 'No data available')
            
            # Truncate for Discord
            if len(market_analysis) > 1000:
                market_analysis = market_analysis[:1000] + "..."
            
            embed.add_field(name="📈 Market Overview", value=f"```{market_analysis}```", inline=False)
            
            confidence = result.get('confidence_score', 0)
            risk_level = result.get('risk_assessment', {}).get('risk_level', 'UNKNOWN')
            
            embed.add_field(
                name="📊 Market Confidence", 
                value=f"**Analysis Confidence:** {confidence:.1f}%\n**Overall Risk:** {risk_level}", 
                inline=True
            )
            
            embed.set_footer(text="Use /trading_advice to get specific recommendations")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord market status: {e}")
            await interaction.followup.send(f"❌ Error getting market status: {str(e)}")

    @discord.app_commands.command(name="portfolio_advice", description="Analyze your portfolio and get optimization advice")
    async def portfolio_advice(self, interaction: discord.Interaction):
        """Get portfolio analysis and recommendations"""
        await interaction.response.defer(thinking=True)
        
        try:
            result = analyze_portfolio_recommendations.invoke({})
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            
            embed = discord.Embed(
                title="💼 Portfolio Analysis",
                description="AI analysis of your current portfolio",
                color=0x8E44AD,
                timestamp=datetime.now()
            )
            
            # Portfolio analysis
            analysis = advice.get('market_analysis', '')
            if isinstance(analysis, dict):
                analysis = analysis.get('raw_advice', 'No analysis available')
            
            if len(analysis) > 800:
                analysis = analysis[:800] + "..."
            
            embed.add_field(name="📊 Portfolio Analysis", value=f"```{analysis}```", inline=False)
            
            # Risk assessment
            risk_assessment = result.get('risk_assessment', {})
            risk_score = risk_assessment.get('overall_risk_score', 0)
            risk_level = risk_assessment.get('risk_level', 'UNKNOWN')
            
            embed.add_field(
                name="⚠️ Risk Assessment", 
                value=f"**Risk Score:** {risk_score:.1f}/100\n**Risk Level:** {risk_level}", 
                inline=True
            )
            
            # Recommendations
            actions = result.get('recommended_actions', [])
            if actions:
                action_summary = f"Found {len(actions)} optimization opportunities"
                for action in actions[:2]:  # Show top 2
                    action_type = action.get('action', 'HOLD')
                    subnet = action.get('subnet', 'N/A')
                    action_summary += f"\n• {action_type} Subnet {subnet}"
            else:
                action_summary = "Portfolio appears well-balanced"
            
            embed.add_field(name="🎯 Optimization", value=action_summary, inline=True)
            
            embed.set_footer(text="Use /trading_advice for detailed action plans")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord portfolio advice: {e}")
            await interaction.followup.send(f"❌ Error analyzing portfolio: {str(e)}")

    @discord.app_commands.command(name="subnet_opportunities", description="Analyze trading opportunities for specific subnets")
    @discord.app_commands.describe(subnet_ids="Comma-separated subnet IDs (e.g., '1,18,27') or leave empty for top opportunities")
    async def subnet_opportunities(self, interaction: discord.Interaction, subnet_ids: str = ""):
        """Assess subnet-specific trading opportunities"""
        await interaction.response.defer(thinking=True)
        
        try:
            result = assess_subnet_opportunities.invoke({'subnet_ids': subnet_ids})
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            
            title = f"🎯 Subnet Opportunities"
            if subnet_ids:
                title += f" (Subnets: {subnet_ids})"
            
            embed = discord.Embed(
                title=title,
                description="AI analysis of subnet trading opportunities",
                color=0xE67E22,
                timestamp=datetime.now()
            )
            
            # Analysis
            analysis = advice.get('market_analysis', '')
            if isinstance(analysis, dict):
                analysis = analysis.get('raw_advice', 'No analysis available')
            
            if len(analysis) > 900:
                analysis = analysis[:900] + "..."
            
            embed.add_field(name="📊 Opportunity Analysis", value=f"```{analysis}```", inline=False)
            
            # Specific opportunities
            actions = result.get('recommended_actions', [])
            if actions:
                opportunities = ""
                for action in actions[:3]:  # Show top 3
                    action_type = action.get('action', 'HOLD')
                    subnet = action.get('subnet', 'N/A')
                    reasoning = action.get('reasoning', 'No reasoning')[:80]
                    
                    emoji = "🟢" if action_type == "BUY" else "🔴" if action_type == "SELL" else "🔵"
                    opportunities += f"{emoji} **Subnet {subnet}** - {action_type}\n{reasoning}...\n\n"
                
                embed.add_field(name="🎯 Top Opportunities", value=opportunities, inline=False)
            
            confidence = result.get('confidence_score', 0)
            embed.add_field(name="📊 Confidence", value=f"{confidence:.1f}%", inline=True)
            
            embed.set_footer(text="Use /trading_advice with specific questions for detailed plans")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord subnet opportunities: {e}")
            await interaction.followup.send(f"❌ Error analyzing subnet opportunities: {str(e)}")

    @discord.app_commands.command(name="risk_advice", description="Get risk-adjusted trading recommendations")
    @discord.app_commands.describe(risk_level="Your risk tolerance level")
    @discord.app_commands.choices(risk_level=[
        discord.app_commands.Choice(name="Conservative (Low Risk)", value="low"),
        discord.app_commands.Choice(name="Balanced (Medium Risk)", value="medium"),
        discord.app_commands.Choice(name="Aggressive (High Risk)", value="high")
    ])
    async def risk_advice(self, interaction: discord.Interaction, risk_level: str = "medium"):
        """Get trading advice adjusted for your risk tolerance"""
        await interaction.response.defer(thinking=True)
        
        try:
            result = get_risk_adjusted_advice.invoke({'risk_tolerance': risk_level})
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            
            risk_colors = {"low": 0x27AE60, "medium": 0xF39C12, "high": 0xE74C3C}
            risk_names = {"low": "Conservative", "medium": "Balanced", "high": "Aggressive"}
            
            embed = discord.Embed(
                title=f"🛡️ {risk_names[risk_level]} Trading Strategy",
                description=f"Risk-adjusted recommendations for {risk_level} risk tolerance",
                color=risk_colors.get(risk_level, 0xF39C12),
                timestamp=datetime.now()
            )
            
            # Risk-adjusted analysis
            analysis = advice.get('market_analysis', '')
            if isinstance(analysis, dict):
                analysis = analysis.get('raw_advice', 'No analysis available')
            
            if len(analysis) > 850:
                analysis = analysis[:850] + "..."
            
            embed.add_field(name="📊 Risk-Adjusted Analysis", value=f"```{analysis}```", inline=False)
            
            # Risk-specific recommendations
            actions = result.get('recommended_actions', [])
            if actions:
                recommendations = f"**{risk_names[risk_level]} Strategy:**\n"
                for i, action in enumerate(actions[:2], 1):
                    action_type = action.get('action', 'HOLD')
                    subnet = action.get('subnet', 'N/A')
                    reasoning = action.get('reasoning', 'No reasoning')[:100]
                    recommendations += f"{i}. {action_type} Subnet {subnet}\n   {reasoning}...\n\n"
                
                embed.add_field(name="🎯 Recommendations", value=recommendations, inline=False)
            
            # Risk metrics
            risk_assessment = result.get('risk_assessment', {})
            risk_score = risk_assessment.get('overall_risk_score', 0)
            confidence = result.get('confidence_score', 0)
            
            embed.add_field(
                name="📊 Metrics", 
                value=f"**Risk Score:** {risk_score:.1f}/100\n**Confidence:** {confidence:.1f}%", 
                inline=True
            )
            
            embed.set_footer(text="Adjust your risk level to see different strategies")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord risk advice: {e}")
            await interaction.followup.send(f"❌ Error getting risk advice: {str(e)}")

    @discord.app_commands.command(name="auto_trade_plan", description="Create an automated trading plan")
    @discord.app_commands.describe(amount="Amount in TAO to invest (leave empty to use available balance)")
    async def auto_trade_plan(self, interaction: discord.Interaction, amount: float = 0.0):
        """Create an automated trading execution plan"""
        await interaction.response.defer(thinking=True)
        
        try:
            result = create_automated_trading_plan.invoke({'investment_amount': amount})
            
            if not result.get('success', True):
                await interaction.followup.send(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            advice = result.get('advice', {})
            
            embed = discord.Embed(
                title="🤖 Automated Trading Plan",
                description=f"AI-generated plan for {'available balance' if amount == 0 else f'{amount} TAO'}",
                color=0x3498DB,
                timestamp=datetime.now()
            )
            
            # Trading plan
            analysis = advice.get('market_analysis', '')
            if isinstance(analysis, dict):
                analysis = analysis.get('raw_advice', 'No plan available')
            
            if len(analysis) > 700:
                analysis = analysis[:700] + "..."
            
            embed.add_field(name="📋 Trading Plan", value=f"```{analysis}```", inline=False)
            
            # Execution details
            execution_plan = advice.get('execution_plan', {})
            if execution_plan:
                auto_execute = execution_plan.get('auto_execute', False)
                risk_checks = execution_plan.get('risk_checks', False)
                
                execution_status = f"**Auto-Execute:** {'✅ Enabled' if auto_execute else '❌ Disabled'}\n"
                execution_status += f"**Risk Checks:** {'✅ Enabled' if risk_checks else '❌ Disabled'}\n"
                execution_status += f"**Max Trade Size:** {execution_plan.get('max_trade_size', 'N/A')}%"
                
                embed.add_field(name="⚙️ Execution Settings", value=execution_status, inline=True)
            
            # Actions
            actions = result.get('recommended_actions', [])
            if actions:
                action_plan = ""
                for i, action in enumerate(actions[:3], 1):
                    action_type = action.get('action', 'HOLD')
                    subnet = action.get('subnet', 'N/A')
                    action_plan += f"{i}. {action_type} Subnet {subnet}\n"
                
                embed.add_field(name="🎯 Planned Actions", value=action_plan, inline=True)
            
            confidence = result.get('confidence_score', 0)
            embed.add_field(name="📊 Plan Confidence", value=f"{confidence:.1f}%", inline=True)
            
            embed.add_field(
                name="⚠️ Important", 
                value="Automated plans execute with risk controls.\nMonitor via dashboard for real-time updates.", 
                inline=False
            )
            
            embed.set_footer(text="Use the React dashboard to monitor automated execution")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in Discord auto trade plan: {e}")
            await interaction.followup.send(f"❌ Error creating automated plan: {str(e)}")

async def setup(bot):
    """Setup function for the cog"""
    await bot.add_cog(TradingCommands(bot))
