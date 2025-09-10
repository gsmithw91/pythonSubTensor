#!/usr/bin/env python3
"""
Enhanced Trading Advisor Agent for Bittensor
Provides intelligent LLM-powered trading advice with risk assessment and manual/automated trading modes


Documentation: trading_advisor_agent.md
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, TypedDict
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
import asyncio

# Import our tools and configurations
from tools.tools_subnet import fetch_subnets_live, fetch_subnet_ohlc
from tools.tools_stake_enhanced import get_portfolio_status, get_risk_config
from tools.tools_strategy import generate_investment_strategy, load_strategy
from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template
from logs.logger import get_logger

# Set up logging
trading_advisor_logger = get_logger('trading_advisor')

class TradingAdvisorState(TypedDict):
    """State for Trading Advisor Agent"""
    query: str
    market_data: Dict[str, Any]
    portfolio_data: Dict[str, Any]
    risk_profile: Dict[str, Any]
    trading_mode: str  # "manual" or "automated"
    advice: Dict[str, Any]
    confidence_score: float
    risk_assessment: Dict[str, Any]
    recommended_actions: List[Dict[str, Any]]
    execution_plan: Optional[Dict[str, Any]]
    workflow_context: Dict[str, Any]
    messages: List[Dict[str, Any]]
    
def analyze_market_conditions(state: TradingAdvisorState) -> TradingAdvisorState:
    """Analyze current market conditions and gather data"""
    trading_advisor_logger.info(f"Analyzing market conditions for query: {state['query']}")
    
    try:
        # Fetch live market data
        market_data = fetch_subnets_live()
        
        # Get portfolio status
        portfolio_data = get_portfolio_status()
        
        # Get risk configuration
        risk_profile = get_risk_config()
        
        state['market_data'] = market_data
        state['portfolio_data'] = portfolio_data  
        state['risk_profile'] = risk_profile
        
        trading_advisor_logger.info("Market analysis completed successfully")
        
    except Exception as e:
        trading_advisor_logger.error(f"Error analyzing market conditions: {e}")
        state['market_data'] = {}
        state['portfolio_data'] = {}
        state['risk_profile'] = {}
    
    return state

def generate_trading_advice(state: TradingAdvisorState) -> TradingAdvisorState:
    """Generate intelligent trading advice using LLM"""
    trading_advisor_logger.info("Generating trading advice with LLM")
    
    try:
        llm = get_ollama_llm()
        
        # Create comprehensive prompt for trading advice
        market_summary = _create_market_summary(state['market_data'])
        portfolio_summary = _create_portfolio_summary(state['portfolio_data'])
        risk_summary = _create_risk_summary(state['risk_profile'])
        
        prompt = f"""
You are an expert Bittensor trading advisor. Analyze the current market conditions and provide intelligent trading advice.

USER QUERY: {state['query']}
TRADING MODE: {state.get('trading_mode', 'manual')}

CURRENT MARKET CONDITIONS:
{market_summary}

CURRENT PORTFOLIO:
{portfolio_summary}

RISK PROFILE:
{risk_summary}

Please provide:
1. MARKET ANALYSIS: Current trends, opportunities, and risks
2. SPECIFIC RECOMMENDATIONS: Which subnets to buy/sell/hold and why
3. RISK ASSESSMENT: Potential risks and mitigation strategies  
4. CONFIDENCE SCORE: Your confidence in this advice (0-100)
5. TIMING: Optimal timing for executing trades
6. POSITION SIZING: Recommended allocation amounts

Consider:
- Market volatility and trends
- Portfolio diversification
- Risk management principles
- Bittensor ecosystem dynamics
- TAO staking rewards and subnet performance

Provide actionable, specific advice with clear reasoning.
"""
        
        # Generate advice using LLM
        response = llm.invoke([HumanMessage(content=prompt)])
        advice_text = response.content
        
        # Parse and structure the advice
        advice = _parse_trading_advice(advice_text)
        
        state['advice'] = advice
        state['confidence_score'] = advice.get('confidence_score', 70.0)
        state['recommended_actions'] = advice.get('recommended_actions', [])
        
        trading_advisor_logger.info(f"Trading advice generated with confidence: {state['confidence_score']}")
        
    except Exception as e:
        trading_advisor_logger.error(f"Error generating trading advice: {e}")
        state['advice'] = {"error": str(e)}
        state['confidence_score'] = 0.0
        state['recommended_actions'] = []
    
    return state

def assess_risks(state: TradingAdvisorState) -> TradingAdvisorState:
    """Perform detailed risk assessment"""
    trading_advisor_logger.info("Performing risk assessment")
    
    try:
        portfolio = state['portfolio_data']
        market = state['market_data']
        risk_config = state['risk_profile']
        
        risk_assessment = {
            'portfolio_risk': _assess_portfolio_risk(portfolio),
            'market_risk': _assess_market_risk(market),
            'concentration_risk': _assess_concentration_risk(portfolio),
            'liquidity_risk': _assess_liquidity_risk(portfolio, market),
            'overall_risk_score': 0.0,
            'risk_level': 'LOW',  # LOW, MEDIUM, HIGH
            'warnings': [],
            'recommendations': []
        }
        
        # Calculate overall risk score
        risk_scores = [
            risk_assessment['portfolio_risk'],
            risk_assessment['market_risk'], 
            risk_assessment['concentration_risk'],
            risk_assessment['liquidity_risk']
        ]
        risk_assessment['overall_risk_score'] = sum(risk_scores) / len(risk_scores)
        
        # Determine risk level
        if risk_assessment['overall_risk_score'] > 70:
            risk_assessment['risk_level'] = 'HIGH'
        elif risk_assessment['overall_risk_score'] > 40:
            risk_assessment['risk_level'] = 'MEDIUM'
        else:
            risk_assessment['risk_level'] = 'LOW'
            
        state['risk_assessment'] = risk_assessment
        
        trading_advisor_logger.info(f"Risk assessment completed: {risk_assessment['risk_level']} risk")
        
    except Exception as e:
        trading_advisor_logger.error(f"Error in risk assessment: {e}")
        state['risk_assessment'] = {"error": str(e)}
    
    return state

def create_execution_plan(state: TradingAdvisorState) -> TradingAdvisorState:
    """Create execution plan based on trading mode"""
    trading_advisor_logger.info(f"Creating execution plan for {state.get('trading_mode', 'manual')} mode")
    
    try:
        if state['trading_mode'] == 'automated':
            # Create automated execution plan
            execution_plan = _create_automated_plan(state)
        else:
            # Create manual execution guide
            execution_plan = _create_manual_plan(state)
            
        state['execution_plan'] = execution_plan
        
        trading_advisor_logger.info("Execution plan created successfully")
        
    except Exception as e:
        trading_advisor_logger.error(f"Error creating execution plan: {e}")
        state['execution_plan'] = {"error": str(e)}
    
    return state

def finalize_advice(state: TradingAdvisorState) -> TradingAdvisorState:
    """Finalize and format the trading advice"""
    trading_advisor_logger.info("Finalizing trading advice")
    
    # Create structured response
    final_advice = {
        'timestamp': datetime.now().isoformat(),
        'query': state['query'],
        'trading_mode': state.get('trading_mode', 'manual'),
        'market_analysis': state.get('advice', {}),
        'risk_assessment': state.get('risk_assessment', {}),
        'recommended_actions': state.get('recommended_actions', []),
        'execution_plan': state.get('execution_plan', {}),
        'confidence_score': state.get('confidence_score', 0.0),
        'next_steps': _generate_next_steps(state)
    }
    
    state['advice'] = final_advice
    
    trading_advisor_logger.info("Trading advice finalized")
    return state

# Helper functions
def _create_market_summary(market_data: Dict) -> str:
    """Create market summary from data"""
    if not market_data:
        return "Market data unavailable"
    
    # Extract key metrics
    try:
        subnets = market_data.get('subnets', [])
        if not subnets:
            return "No subnet data available"
            
        top_performers = sorted(subnets, key=lambda x: x.get('price_change_24h', 0), reverse=True)[:5]
        worst_performers = sorted(subnets, key=lambda x: x.get('price_change_24h', 0))[:5]
        
        summary = f"""
Market Overview:
- Total Subnets: {len(subnets)}
- Top Performers (24h): {', '.join([f"Subnet {s.get('netuid', 'N/A')} ({s.get('price_change_24h', 0):.2f}%)" for s in top_performers])}
- Worst Performers (24h): {', '.join([f"Subnet {s.get('netuid', 'N/A')} ({s.get('price_change_24h', 0):.2f}%)" for s in worst_performers])}
- Average Volume: {sum(s.get('volume_24h', 0) for s in subnets) / len(subnets):.2f} TAO
"""
        return summary.strip()
    except Exception as e:
        return f"Error creating market summary: {e}"

def _create_portfolio_summary(portfolio_data: Dict) -> str:
    """Create portfolio summary"""
    if not portfolio_data:
        return "Portfolio data unavailable"
    
    try:
        total_balance = portfolio_data.get('total_balance', 0)
        staked_balance = portfolio_data.get('staked_balance', 0)
        available_balance = portfolio_data.get('available_balance', 0)
        positions = portfolio_data.get('positions', [])
        
        summary = f"""
Portfolio Status:
- Total Balance: {total_balance:.3f} TAO
- Staked Balance: {staked_balance:.3f} TAO ({(staked_balance/total_balance*100):.1f}%)
- Available Balance: {available_balance:.3f} TAO
- Active Positions: {len(positions)}
- Largest Position: {max(positions, key=lambda x: x.get('amount', 0)).get('netuid', 'N/A') if positions else 'None'}
"""
        return summary.strip()
    except Exception as e:
        return f"Error creating portfolio summary: {e}"

def _create_risk_summary(risk_profile: Dict) -> str:
    """Create risk profile summary"""
    if not risk_profile:
        return "Risk profile unavailable"
    
    try:
        max_position_size = risk_profile.get('max_position_size_pct', 20)
        max_exposure = risk_profile.get('max_total_exposure_pct', 80)
        min_cash_reserve = risk_profile.get('min_cash_reserve_pct', 20)
        
        summary = f"""
Risk Configuration:
- Max Position Size: {max_position_size}%
- Max Total Exposure: {max_exposure}%
- Min Cash Reserve: {min_cash_reserve}%
- Risk Tolerance: {risk_profile.get('risk_tolerance', 'MEDIUM')}
"""
        return summary.strip()
    except Exception as e:
        return f"Error creating risk summary: {e}"

def _parse_trading_advice(advice_text: str) -> Dict[str, Any]:
    """Parse LLM advice into structured format"""
    try:
        # Extract confidence score
        confidence_match = None
        import re
        confidence_patterns = [
            r'confidence[:\s]+(\d+)',
            r'(\d+)%?\s*confidence',
            r'confidence[:\s]+(\d+)%'
        ]
        
        for pattern in confidence_patterns:
            match = re.search(pattern, advice_text.lower())
            if match:
                confidence_match = int(match.group(1))
                break
        
        confidence_score = confidence_match if confidence_match else 70.0
        
        # Extract recommended actions (simplified parsing)
        recommended_actions = []
        lines = advice_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if any(word in line.lower() for word in ['buy', 'sell', 'stake', 'unstake', 'hold']):
                # Try to extract action details
                action = {
                    'action': 'HOLD',  # default
                    'subnet': None,
                    'amount': None,
                    'reasoning': line
                }
                
                if 'buy' in line.lower() or 'stake' in line.lower():
                    action['action'] = 'BUY'
                elif 'sell' in line.lower() or 'unstake' in line.lower():
                    action['action'] = 'SELL'
                    
                # Try to extract subnet number
                subnet_match = re.search(r'subnet\s*(\d+)', line.lower())
                if subnet_match:
                    action['subnet'] = int(subnet_match.group(1))
                    
                recommended_actions.append(action)
        
        return {
            'raw_advice': advice_text,
            'confidence_score': confidence_score,
            'recommended_actions': recommended_actions,
            'market_analysis': advice_text,  # Full text for now
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            'raw_advice': advice_text,
            'confidence_score': 50.0,
            'recommended_actions': [],
            'error': str(e)
        }

def _assess_portfolio_risk(portfolio: Dict) -> float:
    """Assess portfolio-specific risks"""
    try:
        if not portfolio:
            return 50.0  # Medium risk for unknown portfolio
            
        positions = portfolio.get('positions', [])
        total_balance = portfolio.get('total_balance', 1)
        
        if not positions:
            return 30.0  # Lower risk for no positions
            
        # Calculate concentration risk
        largest_position = max(positions, key=lambda x: x.get('amount', 0))
        concentration_pct = (largest_position.get('amount', 0) / total_balance) * 100
        
        if concentration_pct > 50:
            return 80.0  # High risk
        elif concentration_pct > 30:
            return 60.0  # Medium-high risk
        else:
            return 40.0  # Medium risk
            
    except Exception:
        return 50.0

def _assess_market_risk(market: Dict) -> float:
    """Assess market-wide risks"""
    try:
        if not market or not market.get('subnets'):
            return 50.0
            
        subnets = market['subnets']
        price_changes = [s.get('price_change_24h', 0) for s in subnets]
        
        # Calculate market volatility
        avg_change = sum(price_changes) / len(price_changes)
        volatility = sum(abs(change - avg_change) for change in price_changes) / len(price_changes)
        
        if volatility > 20:
            return 75.0  # High volatility = high risk
        elif volatility > 10:
            return 55.0  # Medium volatility
        else:
            return 35.0  # Low volatility
            
    except Exception:
        return 50.0

def _assess_concentration_risk(portfolio: Dict) -> float:
    """Assess portfolio concentration risk"""
    try:
        positions = portfolio.get('positions', [])
        if len(positions) <= 1:
            return 80.0  # High concentration risk
        elif len(positions) <= 3:
            return 60.0  # Medium-high risk
        elif len(positions) <= 5:
            return 40.0  # Medium risk
        else:
            return 25.0  # Low concentration risk
    except Exception:
        return 50.0

def _assess_liquidity_risk(portfolio: Dict, market: Dict) -> float:
    """Assess liquidity risk"""
    try:
        available_balance = portfolio.get('available_balance', 0)
        total_balance = portfolio.get('total_balance', 1)
        
        liquidity_pct = (available_balance / total_balance) * 100
        
        if liquidity_pct < 10:
            return 75.0  # Low liquidity = high risk
        elif liquidity_pct < 20:
            return 50.0  # Medium liquidity
        else:
            return 30.0  # Good liquidity
            
    except Exception:
        return 50.0

def _create_automated_plan(state: TradingAdvisorState) -> Dict[str, Any]:
    """Create automated execution plan"""
    return {
        'mode': 'automated',
        'auto_execute': True,
        'steps': [
            'Validate market conditions',
            'Check risk limits', 
            'Execute recommended trades',
            'Monitor positions',
            'Send notifications'
        ],
        'risk_checks': True,
        'notifications': True,
        'max_trade_size': state['risk_profile'].get('max_position_size_pct', 20)
    }

def _create_manual_plan(state: TradingAdvisorState) -> Dict[str, Any]:
    """Create manual execution guide"""
    return {
        'mode': 'manual',
        'auto_execute': False,
        'steps': [
            'Review recommendations carefully',
            'Verify market conditions',
            'Execute trades manually via interface',
            'Update portfolio tracking'
        ],
        'gui_actions': [
            'Use Portfolio Dashboard for trades',
            'Monitor via React interface',
            'Use Discord commands for quick actions'
        ]
    }

def _generate_next_steps(state: TradingAdvisorState) -> List[str]:
    """Generate next steps for user"""
    steps = []
    
    if state.get('trading_mode') == 'automated':
        steps.extend([
            "Review automated execution plan",
            "Confirm risk parameters are acceptable", 
            "Monitor automated trades via dashboard"
        ])
    else:
        steps.extend([
            "Review recommended actions carefully",
            "Consider market timing",
            "Execute trades manually when ready",
            "Update stop-losses if needed"
        ])
    
    if state.get('confidence_score', 0) < 60:
        steps.append("Consider waiting for better market conditions")
        
    return steps



SYSTEM = get_system_template('trading_advisor_agent')

def build_trading_advisor_agent():
    """Build the Trading Advisor workflow"""
    workflow = StateGraph(TradingAdvisorState)
    
    # Add nodes
    workflow.add_node("analyze_market", analyze_market_conditions)
    workflow.add_node("generate_advice", generate_trading_advice)
    workflow.add_node("assess_risks", assess_risks)
    workflow.add_node("create_plan", create_execution_plan)
    workflow.add_node("finalize", finalize_advice)
    
    # Set entry point
    workflow.set_entry_point("analyze_market")
    
    # Add edges
    workflow.add_edge("analyze_market", "generate_advice")
    workflow.add_edge("generate_advice", "assess_risks") 
    workflow.add_edge("assess_risks", "create_plan")
    workflow.add_edge("create_plan", "finalize")
    workflow.add_edge("finalize", END)
    
    # Compile the graph
    app = workflow.compile(config={'recursion_limit': 50})
    
    trading_advisor_logger.info("Trading Advisor Agent built successfully")
    return app

# Main execution
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Bittensor Trading Advisor Agent")
    parser.add_argument("--query", type=str, default="What should I trade today?", help="Trading query")
    parser.add_argument("--mode", type=str, default="manual", choices=["manual", "automated"], help="Trading mode")
    
    args = parser.parse_args()
    
    # Build agent
    agent = build_trading_advisor_agent()
    
    # Run agent
    initial_state = TradingAdvisorState(
        query=args.query,
        trading_mode=args.mode,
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
    
    print("🤖 Starting Trading Advisor Agent...")
    print(f"Query: {args.query}")
    print(f"Mode: {args.mode}")
    print("-" * 50)
    
    try:
        result = agent.invoke(initial_state)
        
        advice = result['advice']
        print("\n📊 TRADING ADVICE")
        print("=" * 50)
        print(f"Confidence: {advice.get('confidence_score', 0):.1f}%")
        print(f"Risk Level: {result.get('risk_assessment', {}).get('risk_level', 'UNKNOWN')}")
        print(f"Mode: {advice.get('trading_mode', 'manual').upper()}")
        
        print("\n🎯 RECOMMENDED ACTIONS:")
        for action in advice.get('recommended_actions', []):
            print(f"- {action.get('action', 'HOLD')} Subnet {action.get('subnet', 'N/A')}: {action.get('reasoning', 'No reasoning provided')}")
        
        print("\n📋 NEXT STEPS:")
        for step in advice.get('next_steps', []):
            print(f"- {step}")
            
        print("\n" + "=" * 50)
        
    except Exception as e:
        print(f"❌ Error running Trading Advisor: {e}")
        trading_advisor_logger.error(f"Error in main execution: {e}")
