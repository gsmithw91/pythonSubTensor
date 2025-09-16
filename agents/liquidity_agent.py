"""
Liquidity Agent - Advanced liquidity analysis and monitoring for Bittensor subnets.

This agent provides comprehensive liquidity intelligence including:
- Real-time liquidity distribution analysis
- Position tracking and monitoring
- Market depth analysis
- Liquidity provider insights
- Cross-subnet liquidity comparison

Integrates with TaoStats APIs for real-time data.
"""

import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
from logs.logger import logger

# Import tools
from tools.tools_liquidity import (
    get_liquidity_distribution_tool,
    get_liquidity_positions_tool
)
from tools.tools_account_history import (
    get_position_events_tool,
    get_tradingview_data_tool,
    get_account_history_tool,
    get_stake_history_tool
)

class LiquidityState:
    """State management for liquidity agent."""
    
    def __init__(self):
        self.messages: List = []
        self.liquidity_data: Dict[str, Any] = {}
        self.position_data: Dict[str, Any] = {}
        self.analysis_results: Dict[str, Any] = {}
        self.workflow_context: Dict[str, Any] = {}
        self.active_workflow_id: Optional[str] = None
        self.execution_history: List[Dict[str, Any]] = []

def create_liquidity_agent():
    """Create and configure the liquidity analysis agent."""
    
    # Bind tools to agent
    tools = [
        get_liquidity_distribution_tool,
        get_liquidity_positions_tool,
        get_position_events_tool,
        get_tradingview_data_tool,
        get_account_history_tool,
        get_stake_history_tool
    ]
    
    def analyze_liquidity(state: LiquidityState) -> LiquidityState:
        """Main liquidity analysis function."""
        try:
            messages = state.messages
            if not messages:
                return state
            
            last_message = messages[-1]
            user_input = last_message.content if hasattr(last_message, 'content') else str(last_message)
            
            logger.info(f"Liquidity agent processing: {user_input[:100]}...")
            
            # Parse user request for liquidity analysis
            analysis_type = _determine_analysis_type(user_input)
            
            if analysis_type == "distribution":
                result = _analyze_distribution(user_input, state)
            elif analysis_type == "positions":
                result = _analyze_positions(user_input, state)
            elif analysis_type == "events":
                result = _analyze_events(user_input, state)
            elif analysis_type == "tradingview":
                result = _analyze_tradingview(user_input, state)
            elif analysis_type == "account_history":
                result = _analyze_account_history(user_input, state)
            elif analysis_type == "stake_history":
                result = _analyze_stake_history(user_input, state)
            else:
                result = _comprehensive_analysis(user_input, state)
            
            # Store results
            state.analysis_results = result
            
            # Add response message
            response_message = _format_analysis_response(result, analysis_type)
            state.messages.append(AIMessage(content=response_message))
            
            # Track execution history
            state.execution_history.append({
                "timestamp": datetime.now().isoformat(),
                "analysis_type": analysis_type,
                "success": result.get("success", False),
                "workflow_id": state.active_workflow_id
            })
            
            return state
            
        except Exception as e:
            logger.error(f"Liquidity analysis failed: {e}")
            error_message = f"Liquidity analysis failed: {str(e)}"
            state.messages.append(AIMessage(content=error_message))
            return state
    
    # Create state graph
    workflow = StateGraph(LiquidityState)
    workflow.add_node("analyze", analyze_liquidity)
    workflow.set_entry_point("analyze")
    workflow.add_edge("analyze", END)
    
    return workflow.compile()

def _determine_analysis_type(user_input: str) -> str:
    """Determine the type of liquidity analysis requested."""
    user_lower = user_input.lower()
    
    if any(term in user_lower for term in ["distribution", "liquidity distribution", "market depth"]):
        return "distribution"
    elif any(term in user_lower for term in ["positions", "liquidity positions", "lp positions"]):
        return "positions"
    elif any(term in user_lower for term in ["events", "position events", "liquidity events"]):
        return "events"
    elif any(term in user_lower for term in ["tradingview", "ohlcv", "price data", "chart data"]):
        return "tradingview"
    elif any(term in user_lower for term in ["account history", "balance history", "wallet history"]):
        return "account_history"
    elif any(term in user_lower for term in ["stake history", "staking history", "validator history"]):
        return "stake_history"
    else:
        return "comprehensive"

def _analyze_distribution(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze liquidity distribution for subnets."""
    try:
        # Extract subnet ID from input
        netuid = _extract_netuid(user_input)
        if not netuid:
            return {"success": False, "error": "No subnet ID specified"}
        
        # Get liquidity distribution
        result = get_liquidity_distribution_tool.invoke({
            "netuid": netuid,
            "num_points": 200
        })
        
        if result.get("success"):
            # Store in state
            state.liquidity_data[str(netuid)] = result
            
            # Calculate additional insights
            distribution_data = result.get("liquidity_distribution", [])
            if distribution_data:
                insights = _calculate_distribution_insights(distribution_data)
                result["insights"] = insights
        
        return result
        
    except Exception as e:
        logger.error(f"Distribution analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _analyze_positions(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze liquidity positions."""
    try:
        # Extract parameters from input
        netuid = _extract_netuid(user_input)
        coldkey = _extract_coldkey(user_input)
        status = "open" if "open" in user_input.lower() else "open"
        
        # Get liquidity positions
        result = get_liquidity_positions_tool.invoke({
            "netuid": netuid,
            "coldkey": coldkey,
            "status": status,
            "limit": 100
        })
        
        if result.get("success"):
            # Store in state
            key = f"{netuid}_{coldkey}" if netuid and coldkey else str(netuid or "all")
            state.position_data[key] = result
            
            # Calculate position insights
            positions = result.get("positions", [])
            if positions:
                insights = _calculate_position_insights(positions)
                result["insights"] = insights
        
        return result
        
    except Exception as e:
        logger.error(f"Position analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _analyze_events(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze position events."""
    try:
        # Extract parameters
        netuid = _extract_netuid(user_input)
        coldkey = _extract_coldkey(user_input)
        
        result = get_position_events_tool.invoke({
            "netuid": netuid,
            "coldkey": coldkey,
            "limit": 100
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Events analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _analyze_tradingview(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze TradingView data."""
    try:
        # Extract symbol and parameters
        netuid = _extract_netuid(user_input)
        if not netuid:
            return {"success": False, "error": "No subnet ID specified"}
        
        symbol = f"SUB-{netuid}"
        hours_back = _extract_hours(user_input) or 24
        resolution = _extract_resolution(user_input) or "60"
        
        result = get_tradingview_data_tool.invoke({
            "symbol": symbol,
            "resolution": resolution,
            "hours_back": hours_back
        })
        
        return result
        
    except Exception as e:
        logger.error(f"TradingView analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _analyze_account_history(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze account history."""
    try:
        # Extract address
        address = _extract_address(user_input)
        if not address:
            return {"success": False, "error": "No address specified"}
        
        days_back = _extract_days(user_input) or 30
        
        result = get_account_history_tool.invoke({
            "address": address,
            "days_back": days_back
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Account history analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _analyze_stake_history(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Analyze stake history."""
    try:
        # Extract parameters
        coldkey = _extract_coldkey(user_input)
        hotkey = _extract_hotkey(user_input)
        netuid = _extract_netuid(user_input)
        
        if not all([coldkey, hotkey, netuid]):
            return {"success": False, "error": "coldkey, hotkey, and netuid required"}
        
        days_back = _extract_days(user_input) or 30
        
        result = get_stake_history_tool.invoke({
            "coldkey": coldkey,
            "hotkey": hotkey,
            "netuid": netuid,
            "days_back": days_back
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Stake history analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _comprehensive_analysis(user_input: str, state: LiquidityState) -> Dict[str, Any]:
    """Perform comprehensive liquidity analysis."""
    try:
        netuid = _extract_netuid(user_input)
        if not netuid:
            return {"success": False, "error": "No subnet ID specified for comprehensive analysis"}
        
        results = {}
        
        # Get distribution data
        dist_result = get_liquidity_distribution_tool.invoke({
            "netuid": netuid,
            "num_points": 100
        })
        results["distribution"] = dist_result
        
        # Get position data
        pos_result = get_liquidity_positions_tool.invoke({
            "netuid": netuid,
            "status": "open",
            "limit": 50
        })
        results["positions"] = pos_result
        
        # Get TradingView data
        tv_result = get_tradingview_data_tool.invoke({
            "symbol": f"SUB-{netuid}",
            "resolution": "60",
            "hours_back": 24
        })
        results["price_data"] = tv_result
        
        # Calculate comprehensive insights
        insights = _calculate_comprehensive_insights(results, netuid)
        results["comprehensive_insights"] = insights
        
        return {
            "success": True,
            "analysis_type": "comprehensive",
            "netuid": netuid,
            "results": results
        }
        
    except Exception as e:
        logger.error(f"Comprehensive analysis failed: {e}")
        return {"success": False, "error": str(e)}

def _calculate_distribution_insights(distribution_data: List[Dict]) -> Dict[str, Any]:
    """Calculate insights from liquidity distribution data."""
    if not distribution_data:
        return {}
    
    liquidity_values = [float(point.get("activeLiquidity", 0)) for point in distribution_data]
    price_values = [float(point.get("price", 0)) for point in distribution_data]
    
    return {
        "total_liquidity": sum(liquidity_values),
        "avg_liquidity": sum(liquidity_values) / len(liquidity_values),
        "price_range": {
            "min": min(price_values),
            "max": max(price_values),
            "spread": max(price_values) - min(price_values)
        },
        "liquidity_concentration": _calculate_concentration(liquidity_values),
        "data_points": len(distribution_data)
    }

def _calculate_position_insights(positions: List[Dict]) -> Dict[str, Any]:
    """Calculate insights from position data."""
    if not positions:
        return {}
    
    total_liquidity = sum(float(pos.get("liquidity", 0)) for pos in positions)
    total_tao = sum(float(pos.get("tao", 0)) for pos in positions)
    
    # Group by subnet
    subnet_stats = {}
    for pos in positions:
        netuid = pos.get("netuid")
        if netuid not in subnet_stats:
            subnet_stats[netuid] = {"count": 0, "liquidity": 0, "tao": 0}
        subnet_stats[netuid]["count"] += 1
        subnet_stats[netuid]["liquidity"] += float(pos.get("liquidity", 0))
        subnet_stats[netuid]["tao"] += float(pos.get("tao", 0))
    
    return {
        "total_positions": len(positions),
        "total_liquidity": total_liquidity,
        "total_tao": total_tao,
        "avg_liquidity_per_position": total_liquidity / len(positions),
        "avg_tao_per_position": total_tao / len(positions),
        "subnet_distribution": subnet_stats
    }

def _calculate_comprehensive_insights(results: Dict, netuid: int) -> Dict[str, Any]:
    """Calculate comprehensive insights from all data sources."""
    insights = {
        "netuid": netuid,
        "timestamp": datetime.now().isoformat(),
        "data_sources": []
    }
    
    # Distribution insights
    if results.get("distribution", {}).get("success"):
        insights["data_sources"].append("distribution")
        dist_data = results["distribution"].get("liquidity_distribution", [])
        if dist_data:
            insights["liquidity_summary"] = _calculate_distribution_insights(dist_data)
    
    # Position insights
    if results.get("positions", {}).get("success"):
        insights["data_sources"].append("positions")
        pos_data = results["positions"].get("positions", [])
        if pos_data:
            insights["position_summary"] = _calculate_position_insights(pos_data)
    
    # Price insights
    if results.get("price_data", {}).get("success"):
        insights["data_sources"].append("price_data")
        ohlcv_data = results["price_data"].get("ohlcv_data", [])
        if ohlcv_data:
            insights["price_summary"] = _calculate_price_insights(ohlcv_data)
    
    return insights

def _calculate_price_insights(ohlcv_data: List[Dict]) -> Dict[str, Any]:
    """Calculate price insights from OHLCV data."""
    if not ohlcv_data:
        return {}
    
    closes = [float(point.get("close", 0)) for point in ohlcv_data if point.get("close")]
    volumes = [float(point.get("volume", 0)) for point in ohlcv_data if point.get("volume")]
    
    if not closes:
        return {}
    
    return {
        "price_change": closes[-1] - closes[0] if len(closes) > 1 else 0,
        "price_change_pct": ((closes[-1] - closes[0]) / closes[0] * 100) if len(closes) > 1 and closes[0] != 0 else 0,
        "high": max(closes),
        "low": min(closes),
        "avg_volume": sum(volumes) / len(volumes) if volumes else 0,
        "total_volume": sum(volumes),
        "data_points": len(ohlcv_data)
    }

def _calculate_concentration(values: List[float]) -> float:
    """Calculate concentration ratio (Gini-like coefficient)."""
    if not values or len(values) < 2:
        return 0.0
    
    sorted_values = sorted(values)
    n = len(sorted_values)
    total = sum(sorted_values)
    
    if total == 0:
        return 0.0
    
    # Calculate concentration index
    cumsum = 0
    concentration = 0
    for i, value in enumerate(sorted_values):
        cumsum += value
        concentration += (2 * (i + 1) - n - 1) * value
    
    return concentration / (n * total)

def _format_analysis_response(result: Dict[str, Any], analysis_type: str) -> str:
    """Format the analysis results into a readable response."""
    if not result.get("success"):
        return f"❌ Liquidity analysis failed: {result.get('error', 'Unknown error')}"
    
    response_parts = [f"✅ **{analysis_type.title()} Analysis Complete**\n"]
    
    if analysis_type == "distribution":
        dist_data = result.get("liquidity_distribution", [])
        insights = result.get("insights", {})
        response_parts.append(f"📊 **Liquidity Distribution for Subnet {result.get('netuid')}**")
        response_parts.append(f"• Data Points: {len(dist_data)}")
        response_parts.append(f"• Total Liquidity: {insights.get('total_liquidity', 'N/A')}")
        response_parts.append(f"• Price Range: {insights.get('price_range', {}).get('min', 'N/A')} - {insights.get('price_range', {}).get('max', 'N/A')}")
        
    elif analysis_type == "positions":
        positions = result.get("positions", [])
        summary = result.get("summary", {})
        response_parts.append(f"💼 **Liquidity Positions Analysis**")
        response_parts.append(f"• Total Positions: {summary.get('total_positions', len(positions))}")
        response_parts.append(f"• Total Liquidity: {summary.get('total_liquidity', 'N/A')}")
        response_parts.append(f"• Total TAO: {summary.get('total_tao', 'N/A')}")
        
    elif analysis_type == "comprehensive":
        netuid = result.get("netuid")
        results = result.get("results", {})
        insights = results.get("comprehensive_insights", {})
        response_parts.append(f"🔍 **Comprehensive Analysis for Subnet {netuid}**")
        response_parts.append(f"• Data Sources: {', '.join(insights.get('data_sources', []))}")
        
        if "liquidity_summary" in insights:
            ls = insights["liquidity_summary"]
            response_parts.append(f"• Total Liquidity: {ls.get('total_liquidity', 'N/A')}")
        
        if "position_summary" in insights:
            ps = insights["position_summary"]
            response_parts.append(f"• Active Positions: {ps.get('total_positions', 'N/A')}")
        
        if "price_summary" in insights:
            prs = insights["price_summary"]
            response_parts.append(f"• Price Change: {prs.get('price_change_pct', 'N/A'):.2f}%")
    
    return "\n".join(response_parts)

# Helper functions for parameter extraction
def _extract_netuid(text: str) -> Optional[int]:
    """Extract subnet ID from text."""
    import re
    match = re.search(r'(?:subnet|netuid|sub-?)\s*(\d+)', text.lower())
    return int(match.group(1)) if match else None

def _extract_coldkey(text: str) -> Optional[str]:
    """Extract coldkey from text."""
    import re
    match = re.search(r'(?:coldkey|cold_key)\s*[:\s]+([a-zA-Z0-9]{40,})', text)
    return match.group(1) if match else None

def _extract_hotkey(text: str) -> Optional[str]:
    """Extract hotkey from text."""
    import re
    match = re.search(r'(?:hotkey|hot_key)\s*[:\s]+([a-zA-Z0-9]{40,})', text)
    return match.group(1) if match else None

def _extract_address(text: str) -> Optional[str]:
    """Extract address from text."""
    import re
    match = re.search(r'(?:address|addr)\s*[:\s]+([a-zA-Z0-9]{40,})', text)
    return match.group(1) if match else None

def _extract_hours(text: str) -> Optional[int]:
    """Extract hours from text."""
    import re
    match = re.search(r'(\d+)\s*(?:hours?|hrs?|h)', text.lower())
    return int(match.group(1)) if match else None

def _extract_days(text: str) -> Optional[int]:
    """Extract days from text."""
    import re
    match = re.search(r'(\d+)\s*(?:days?|d)', text.lower())
    return int(match.group(1)) if match else None

def _extract_resolution(text: str) -> Optional[str]:
    """Extract resolution from text."""
    import re
    match = re.search(r'(?:resolution|res)\s*[:\s]*([0-9]+[mhd]?)', text.lower())
    return match.group(1) if match else None

# Create the agent instance
liquidity_agent = create_liquidity_agent()
