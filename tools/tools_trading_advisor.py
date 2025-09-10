#!/usr/bin/env python3
"""
Trading Advisor Tools for LangChain Integration
Provides LLM-powered trading advice with risk assessment
"""

import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from langchain_core.tools import tool
from agents.trading_advisor_agent import build_trading_advisor_agent, TradingAdvisorState
from logs.logger import get_logger

logger = get_logger('trading_advisor_tools')

# Build the trading advisor agent once
_trading_advisor_agent = None

def get_trading_advisor_agent():
    """Get or build the trading advisor agent"""
    global _trading_advisor_agent
    if _trading_advisor_agent is None:
        _trading_advisor_agent = build_trading_advisor_agent()
    return _trading_advisor_agent

@tool
def get_trading_advice(query: str, mode: str = "manual") -> Dict[str, Any]:
    """
    Get LLM-powered trading advice for Bittensor markets.
    
    Args:
        query: Trading question or request (e.g., "Should I buy more TAO?")
        mode: Trading mode - "manual" or "automated"
    
    Returns:
        Dict containing trading advice, risk assessment, and recommended actions
    """
    logger.info(f"Getting trading advice: query='{query}', mode='{mode}'")
    
    try:
        agent = get_trading_advisor_agent()
        
        initial_state = TradingAdvisorState(
            query=query,
            trading_mode=mode,
            market_data={},
            portfolio_data={},
            risk_profile={},
            advice={},
            confidence_score=0.0,
            risk_assessment={},
            recommended_actions=[],
            execution_plan=None,
            workflow_context={},
            messages=[]
        )
        
        result = agent.invoke(initial_state)
        
        advice = result.get('advice', {})
        logger.info(f"Trading advice generated with confidence: {advice.get('confidence_score', 0)}")
        
        return {
            'success': True,
            'advice': advice,
            'risk_assessment': result.get('risk_assessment', {}),
            'recommended_actions': result.get('recommended_actions', []),
            'execution_plan': result.get('execution_plan', {}),
            'confidence_score': result.get('confidence_score', 0.0)
        }
        
    except Exception as e:
        logger.error(f"Error getting trading advice: {e}")
        return {
            'success': False,
            'error': str(e),
            'advice': {},
            'confidence_score': 0.0
        }

@tool 
def get_quick_market_assessment() -> Dict[str, Any]:
    """
    Get a quick assessment of current market conditions.
    
    Returns:
        Dict containing market summary and key insights
    """
    logger.info("Getting quick market assessment")
    
    try:
        return get_trading_advice("What are the current market conditions?", "manual")
    except Exception as e:
        logger.error(f"Error getting market assessment: {e}")
        return {'success': False, 'error': str(e)}

@tool
def analyze_portfolio_recommendations() -> Dict[str, Any]:
    """
    Analyze current portfolio and get optimization recommendations.
    
    Returns:
        Dict containing portfolio analysis and optimization suggestions
    """
    logger.info("Analyzing portfolio for recommendations")
    
    try:
        return get_trading_advice("Analyze my current portfolio and suggest optimizations", "manual")
    except Exception as e:
        logger.error(f"Error analyzing portfolio: {e}")
        return {'success': False, 'error': str(e)}

@tool
def assess_subnet_opportunities(subnet_ids: str = "") -> Dict[str, Any]:
    """
    Assess trading opportunities for specific subnets.
    
    Args:
        subnet_ids: Comma-separated subnet IDs to analyze (e.g., "1,18,27")
    
    Returns:
        Dict containing subnet-specific trading opportunities
    """
    logger.info(f"Assessing subnet opportunities for: {subnet_ids}")
    
    try:
        if subnet_ids:
            query = f"Analyze trading opportunities for subnets {subnet_ids}"
        else:
            query = "Which subnets have the best trading opportunities right now?"
            
        return get_trading_advice(query, "manual")
    except Exception as e:
        logger.error(f"Error assessing subnet opportunities: {e}")
        return {'success': False, 'error': str(e)}

@tool
def get_risk_adjusted_advice(risk_tolerance: str = "medium") -> Dict[str, Any]:
    """
    Get trading advice adjusted for specific risk tolerance.
    
    Args:
        risk_tolerance: Risk level - "low", "medium", or "high"
    
    Returns:
        Dict containing risk-adjusted trading recommendations
    """
    logger.info(f"Getting risk-adjusted advice for {risk_tolerance} risk tolerance")
    
    try:
        query = f"Give me {risk_tolerance} risk trading recommendations for my portfolio"
        return get_trading_advice(query, "manual")
    except Exception as e:
        logger.error(f"Error getting risk-adjusted advice: {e}")
        return {'success': False, 'error': str(e)}

@tool
def create_automated_trading_plan(investment_amount: float = 0.0) -> Dict[str, Any]:
    """
    Create an automated trading plan for specified investment amount.
    
    Args:
        investment_amount: Amount in TAO to invest (0 = use available balance)
    
    Returns:
        Dict containing automated trading plan with execution steps
    """
    logger.info(f"Creating automated trading plan for {investment_amount} TAO")
    
    try:
        if investment_amount > 0:
            query = f"Create an automated trading plan for {investment_amount} TAO"
        else:
            query = "Create an automated trading plan using my available balance"
            
        return get_trading_advice(query, "automated")
    except Exception as e:
        logger.error(f"Error creating automated trading plan: {e}")
        return {'success': False, 'error': str(e)}

@tool
def save_trading_advice(advice_data: Dict[str, Any], filename: str = "") -> Dict[str, Any]:
    """
    Save trading advice to file for future reference.
    
    Args:
        advice_data: Trading advice data to save
        filename: Optional custom filename
    
    Returns:
        Dict containing save status and file path
    """
    logger.info(f"Saving trading advice to file: {filename}")
    
    try:
        advice_dir = project_root / "data" / "trading_advice"
        advice_dir.mkdir(parents=True, exist_ok=True)
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"trading_advice_{timestamp}.json"
        
        if not filename.endswith('.json'):
            filename += '.json'
            
        filepath = advice_dir / filename
        
        with open(filepath, 'w') as f:
            json.dump(advice_data, f, indent=2)
        
        logger.info(f"Trading advice saved to {filepath}")
        
        return {
            'success': True,
            'file_path': str(filepath),
            'message': f"Advice saved to {filename}"
        }
        
    except Exception as e:
        logger.error(f"Error saving trading advice: {e}")
        return {
            'success': False,
            'error': str(e)
        }

@tool
def load_trading_advice_history(limit: int = 10) -> Dict[str, Any]:
    """
    Load recent trading advice history.
    
    Args:
        limit: Maximum number of advice records to return
    
    Returns:
        Dict containing list of recent trading advice
    """
    logger.info(f"Loading trading advice history (limit: {limit})")
    
    try:
        advice_dir = project_root / "data" / "trading_advice"
        
        if not advice_dir.exists():
            return {
                'success': True,
                'advice_history': [],
                'message': 'No trading advice history found'
            }
        
        advice_files = list(advice_dir.glob("*.json"))
        advice_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        
        advice_history = []
        for advice_file in advice_files[:limit]:
            try:
                with open(advice_file, 'r') as f:
                    advice_data = json.load(f)
                    advice_data['file_name'] = advice_file.name
                    advice_history.append(advice_data)
            except Exception as e:
                logger.warning(f"Error loading advice file {advice_file}: {e}")
        
        return {
            'success': True,
            'advice_history': advice_history,
            'total_files': len(advice_files)
        }
        
    except Exception as e:
        logger.error(f"Error loading trading advice history: {e}")
        return {
            'success': False,
            'error': str(e)
        }

# List of all tools for easy import
TRADING_ADVISOR_TOOLS = [
    get_trading_advice,
    get_quick_market_assessment, 
    analyze_portfolio_recommendations,
    assess_subnet_opportunities,
    get_risk_adjusted_advice,
    create_automated_trading_plan,
    save_trading_advice,
    load_trading_advice_history
]
