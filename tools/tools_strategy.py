"""
Strategy generation and management tools for Bittensor investment strategies.
Consumes analysis outputs and generates actionable investment strategies.
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
from functools import wraps

import pandas as pd
import numpy as np
from langchain_core.tools import tool as _lc_tool

from logs.logger import log_tool_call, strategy_logger
from tools.response_formatter import ResponseFormatter

# Strategy storage directory
STRATEGY_DIR = Path("data/strategies")
STRATEGY_DIR.mkdir(exist_ok=True)


def strategy_logger_wrapper(func_name: str):
    """Decorator for logging strategy operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            strategy_logger.info(f"Starting strategy operation: {func_name}")
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                strategy_logger.info(f"Strategy operation completed: {func_name} - {duration:.2f}s")
                return result
            except Exception as e:
                strategy_logger.error(f"Strategy operation failed: {func_name} - {str(e)}")
                raise
        return wrapper
    return decorator


@_lc_tool
@strategy_logger_wrapper("load_analysis_summary")
def load_analysis_summary(summary_file_path: str) -> Dict[str, Any]:
    """
    Load and parse analysis summary markdown file to extract key insights.
    
    Args:
        summary_file_path: Path to the analysis summary markdown file
        
    Returns:
        Dictionary containing parsed analysis insights
    """
    try:
        if not Path(summary_file_path).exists():
            return {"success": False, "error": f"Summary file not found: {summary_file_path}"}
        
        with open(summary_file_path, 'r') as f:
            content = f.read()
        
        # Parse key metrics from markdown
        insights = {
            "file_path": summary_file_path,
            "timestamp": datetime.now().isoformat(),
            "raw_content": content,
            "key_metrics": {},
            "charts_available": [],
            "recommendations": []
        }
        
        # Extract statistical summaries
        lines = content.split('\n')
        current_metric = None
        for line in lines:
            line = line.strip()
            if line.startswith('### '):
                current_metric = line.replace('### ', '').strip()
                insights["key_metrics"][current_metric] = {}
            elif current_metric and line.startswith('- '):
                if ':' in line:
                    key, value = line[2:].split(':', 1)
                    try:
                        insights["key_metrics"][current_metric][key.strip()] = float(value.strip())
                    except ValueError:
                        insights["key_metrics"][current_metric][key.strip()] = value.strip()
        
        # Look for chart files in same directory
        summary_dir = Path(summary_file_path).parent
        timestamp_part = Path(summary_file_path).stem.split('_')[-2:]  # Extract timestamp
        timestamp_str = '_'.join(timestamp_part)
        
        chart_patterns = [
            f"line_charts_*{timestamp_str}.png",
            f"bar_charts_*{timestamp_str}.png", 
            f"scatter_plots_*{timestamp_str}.png",
            f"histograms_*{timestamp_str}.png",
            f"boxplots_*{timestamp_str}.png",
            f"correlation_heatmap_*{timestamp_str}.png"
        ]
        
        for pattern in chart_patterns:
            matching_files = list(summary_dir.glob(pattern))
            insights["charts_available"].extend([str(f) for f in matching_files])
        
        strategy_logger.info(f"Loaded analysis summary: {len(insights['key_metrics'])} metrics, {len(insights['charts_available'])} charts")
        return {"success": True, "insights": insights}
        
    except Exception as e:
        strategy_logger.error(f"Failed to load analysis summary: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("get_latest_analysis_summary")
def get_latest_analysis_summary(base_dir: str = "data/analysis") -> Dict[str, Any]:
    """
    Return the most recently modified analysis summary markdown in base_dir.

    Args:
        base_dir: Directory to search (default: data/analysis)

    Returns:
        Dict with fields: success, summary_path (if found), count
    """
    try:
        base = Path(base_dir)
        if not base.exists():
            return {"success": False, "error": f"Directory not found: {base_dir}"}
        files = sorted(base.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return {"success": True, "summary_path": None, "count": 0}
        latest = files[0]
        return {"success": True, "summary_path": str(latest), "count": len(files)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("generate_investment_strategy")
def generate_investment_strategy(
    analysis_insights: Dict[str, Any],
    strategy_type: str = "balanced",
    risk_tolerance: str = "moderate",
    time_horizon: str = "medium_term",
    investment_amount: float = 10000.0
) -> Dict[str, Any]:
    """
    Generate investment strategy based on analysis insights.
    
    Args:
        analysis_insights: Dictionary containing analysis results
        strategy_type: Type of strategy (conservative, balanced, aggressive, momentum, contrarian)
        risk_tolerance: Risk level (low, moderate, high)
        time_horizon: Investment timeframe (short_term, medium_term, long_term)
        investment_amount: Total investment amount in TAO
        
    Returns:
        Dictionary containing generated strategy
    """
    try:
        strategy = {
            "strategy_id": f"strategy_{int(time.time())}",
            "created_at": datetime.now().isoformat(),
            "strategy_type": strategy_type,
            "risk_tolerance": risk_tolerance,
            "time_horizon": time_horizon,
            "investment_amount": investment_amount,
            "analysis_source": analysis_insights.get("file_path", "unknown"),
            "recommendations": [],
            "risk_metrics": {},
            "expected_returns": {},
            "allocation": {}
        }
        
        # Extract key metrics for strategy generation
        key_metrics = analysis_insights.get("key_metrics", {})
        
        # Generate recommendations based on price analysis
        if "price_tao_per_alpha" in key_metrics:
            price_stats = key_metrics["price_tao_per_alpha"]
            mean_price = price_stats.get("Mean", 0)
            std_price = price_stats.get("Std", 0)
            min_price = price_stats.get("Min", 0)
            max_price = price_stats.get("Max", 0)
            
            # Calculate volatility and trend indicators
            volatility = (std_price / mean_price) if mean_price > 0 else 0
            price_range = (max_price - min_price) / mean_price if mean_price > 0 else 0
            
            strategy["risk_metrics"] = {
                "volatility": volatility,
                "price_range": price_range,
                "mean_price": mean_price,
                "std_price": std_price
            }
            
            # Generate strategy-specific recommendations
            if strategy_type == "conservative":
                strategy["recommendations"] = generate_conservative_strategy(price_stats, volatility, investment_amount)
            elif strategy_type == "aggressive":
                strategy["recommendations"] = generate_aggressive_strategy(price_stats, volatility, investment_amount)
            elif strategy_type == "momentum":
                strategy["recommendations"] = generate_momentum_strategy(price_stats, volatility, investment_amount)
            elif strategy_type == "contrarian":
                strategy["recommendations"] = generate_contrarian_strategy(price_stats, volatility, investment_amount)
            else:  # balanced
                strategy["recommendations"] = generate_balanced_strategy(price_stats, volatility, investment_amount)
        
        # Add reserve analysis if available
        if "tao_reserve" in key_metrics and "alpha_reserve" in key_metrics:
            tao_reserve = key_metrics["tao_reserve"]
            alpha_reserve = key_metrics["alpha_reserve"]
            
            strategy["reserve_analysis"] = {
                "tao_liquidity": tao_reserve.get("Mean", 0),
                "alpha_liquidity": alpha_reserve.get("Mean", 0),
                "liquidity_risk": "low" if tao_reserve.get("Mean", 0) > 500 else "high"
            }
        
        strategy_logger.info(f"Generated {strategy_type} strategy with {len(strategy['recommendations'])} recommendations")
        payload = {"success": True, "strategy": strategy}
        # Frontend payload for strategy card
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_summary",
                data={
                    "strategy_id": strategy["strategy_id"],
                    "strategy_type": strategy_type,
                    "risk_tolerance": risk_tolerance,
                    "investment_amount": investment_amount,
                    "risk_metrics": strategy.get("risk_metrics", {}),
                    "recommendations": strategy.get("recommendations", [])
                },
                message=f"Generated {strategy_type} strategy"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to generate strategy: {str(e)}")
        return {"success": False, "error": str(e)}


def generate_conservative_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate conservative investment recommendations"""
    recommendations = []
    
    if volatility < 0.2:  # Low volatility
        recommendations.append({
            "action": "BUY",
            "allocation": 0.6,
            "amount": amount * 0.6,
            "reasoning": "Low volatility indicates stable price, suitable for conservative entry",
            "target_price": price_stats.get("Mean", 0) * 0.95,  # Buy below mean
            "stop_loss": price_stats.get("Mean", 0) * 0.85
        })
        recommendations.append({
            "action": "HOLD_CASH",
            "allocation": 0.4,
            "amount": amount * 0.4,
            "reasoning": "Reserve cash for opportunities during market dips"
        })
    else:
        recommendations.append({
            "action": "WAIT",
            "allocation": 1.0,
            "reasoning": "High volatility - wait for price stabilization before entry"
        })
    
    return recommendations


def generate_aggressive_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate aggressive investment recommendations"""
    recommendations = []
    
    recommendations.append({
        "action": "BUY",
        "allocation": 0.8,
        "amount": amount * 0.8,
        "reasoning": "Aggressive strategy - maximize exposure to potential upside",
        "target_price": price_stats.get("Mean", 0) * 1.05,  # Buy even above mean
        "stop_loss": price_stats.get("Mean", 0) * 0.8
    })
    
    if volatility > 0.3:  # High volatility
        recommendations.append({
            "action": "SWING_TRADE",
            "allocation": 0.2,
            "amount": amount * 0.2,
            "reasoning": "High volatility creates swing trading opportunities",
            "buy_threshold": price_stats.get("Mean", 0) * 0.9,
            "sell_threshold": price_stats.get("Mean", 0) * 1.1
        })
    
    return recommendations


def generate_balanced_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate balanced investment recommendations"""
    recommendations = []
    
    recommendations.append({
        "action": "BUY",
        "allocation": 0.5,
        "amount": amount * 0.5,
        "reasoning": "Balanced approach - moderate exposure with risk management",
        "target_price": price_stats.get("Mean", 0),
        "stop_loss": price_stats.get("Mean", 0) * 0.9
    })
    
    recommendations.append({
        "action": "DCA",
        "allocation": 0.3,
        "amount": amount * 0.3,
        "reasoning": "Dollar-cost averaging to reduce timing risk",
        "frequency": "weekly",
        "duration": "12_weeks"
    })
    
    recommendations.append({
        "action": "HOLD_CASH",
        "allocation": 0.2,
        "amount": amount * 0.2,
        "reasoning": "Cash reserve for opportunistic purchases"
    })
    
    return recommendations


def generate_momentum_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate momentum-based recommendations"""
    recommendations = []
    
    # Momentum strategy focuses on trend following
    recommendations.append({
        "action": "TREND_FOLLOW",
        "allocation": 0.7,
        "amount": amount * 0.7,
        "reasoning": "Follow established price trends with momentum indicators",
        "entry_signal": "price_above_moving_average",
        "exit_signal": "trend_reversal"
    })
    
    return recommendations


def generate_contrarian_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate contrarian investment recommendations"""
    recommendations = []
    
    # Contrarian strategy buys when others sell
    recommendations.append({
        "action": "BUY_DIPS",
        "allocation": 0.6,
        "amount": amount * 0.6,
        "reasoning": "Contrarian approach - buy when price is below historical mean",
        "target_price": price_stats.get("Min", 0) * 1.1,
        "max_price": price_stats.get("Mean", 0) * 0.9
    })
    
    return recommendations


@_lc_tool
@strategy_logger_wrapper("save_strategy")
def save_strategy(strategy: Dict[str, Any], filename: Optional[str] = None) -> Dict[str, Any]:
    """
    Save investment strategy to JSON file.
    
    Args:
        strategy: Strategy dictionary to save
        filename: Optional custom filename
        
    Returns:
        Dictionary with save status and file path
    """
    try:
        if not filename:
            strategy_id = strategy.get("strategy_id", f"strategy_{int(time.time())}")
            filename = f"{strategy_id}.json"
        
        file_path = STRATEGY_DIR / filename
        
        with open(file_path, 'w') as f:
            json.dump(strategy, f, indent=2, default=str)
        
        strategy_logger.info(f"Strategy saved: {file_path}")
        payload = {"success": True, "file_path": str(file_path), "strategy_id": strategy.get("strategy_id")}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_saved",
                data={"file": str(file_path)},
                message="Strategy saved"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to save strategy: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("load_strategy")
def load_strategy(strategy_file_path: str) -> Dict[str, Any]:
    """
    Load investment strategy from JSON file.
    
    Args:
        strategy_file_path: Path to strategy JSON file
        
    Returns:
        Dictionary containing loaded strategy
    """
    try:
        if not Path(strategy_file_path).exists():
            return {"success": False, "error": f"Strategy file not found: {strategy_file_path}"}
        
        with open(strategy_file_path, 'r') as f:
            strategy = json.load(f)
        
        strategy_logger.info(f"Strategy loaded: {strategy_file_path}")
        payload = {"success": True, "strategy": strategy}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_summary",
                data={
                    "strategy_id": strategy.get("strategy_id"),
                    "strategy_type": strategy.get("strategy_type"),
                    "risk_tolerance": strategy.get("risk_tolerance"),
                    "investment_amount": strategy.get("investment_amount"),
                    "recommendations": strategy.get("recommendations", [])
                },
                message="Strategy loaded"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to load strategy: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("list_available_strategies")
def list_available_strategies() -> Dict[str, Any]:
    """
    List all available saved strategies.
    
    Returns:
        Dictionary containing list of available strategies with metadata
    """
    try:
        strategies = []
        
        for strategy_file in STRATEGY_DIR.glob("*.json"):
            try:
                with open(strategy_file, 'r') as f:
                    strategy = json.load(f)
                
                strategies.append({
                    "file_path": str(strategy_file),
                    "strategy_id": strategy.get("strategy_id", "unknown"),
                    "strategy_type": strategy.get("strategy_type", "unknown"),
                    "created_at": strategy.get("created_at", "unknown"),
                    "risk_tolerance": strategy.get("risk_tolerance", "unknown"),
                    "investment_amount": strategy.get("investment_amount", 0),
                    "file_size_kb": strategy_file.stat().st_size / 1024,
                    "modified": datetime.fromtimestamp(strategy_file.stat().st_mtime).isoformat()
                })
            except Exception as e:
                strategy_logger.warning(f"Could not read strategy file {strategy_file}: {str(e)}")
        
        strategy_logger.info(f"Found {len(strategies)} available strategies")
        payload = {"success": True, "strategies": strategies, "count": len(strategies)}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_list",
                data={"strategies": strategies},
                message=f"Found {len(strategies)} strategies"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to list strategies: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("evaluate_strategy_performance")
def evaluate_strategy_performance(
    strategy: Dict[str, Any],
    current_market_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Evaluate strategy performance and provide scoring.
    
    Args:
        strategy: Strategy dictionary to evaluate
        current_market_data: Optional current market conditions
        
    Returns:
        Dictionary containing performance evaluation
    """
    try:
        evaluation = {
            "strategy_id": strategy.get("strategy_id"),
            "evaluation_timestamp": datetime.now().isoformat(),
            "scores": {},
            "risk_assessment": {},
            "recommendations": []
        }
        
        # Score based on strategy completeness
        completeness_score = 0
        if strategy.get("recommendations"):
            completeness_score += 40
        if strategy.get("risk_metrics"):
            completeness_score += 30
        if strategy.get("allocation"):
            completeness_score += 30
        
        evaluation["scores"]["completeness"] = completeness_score
        
        # Risk assessment
        risk_tolerance = strategy.get("risk_tolerance", "moderate")
        strategy_type = strategy.get("strategy_type", "balanced")
        
        risk_score = {
            "conservative": 20,
            "balanced": 50,
            "aggressive": 80,
            "momentum": 85,
            "contrarian": 60
        }.get(strategy_type, 50)
        
        evaluation["scores"]["risk_score"] = risk_score
        evaluation["risk_assessment"] = {
            "risk_level": "high" if risk_score > 70 else "medium" if risk_score > 40 else "low",
            "diversification": "low" if len(strategy.get("recommendations", [])) < 2 else "medium",
            "liquidity_risk": strategy.get("reserve_analysis", {}).get("liquidity_risk", "unknown")
        }
        
        # Overall score
        evaluation["scores"]["overall"] = (completeness_score + (100 - abs(risk_score - 50))) / 2
        
        strategy_logger.info(f"Strategy evaluation completed: {evaluation['scores']['overall']:.1f}/100")
        payload = {"success": True, "evaluation": evaluation}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_evaluation",
                data=evaluation,
                message="Strategy evaluated"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to evaluate strategy: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("update_strategy_params")
def update_strategy_params(
    strategy: Dict[str, Any],
    risk_tolerance: Optional[str] = None,
    investment_amount: Optional[float] = None,
    allocation_adjustments: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """
    Update core strategy parameters and optionally tweak recommendation allocations.

    Args:
        strategy: Existing strategy JSON object
        risk_tolerance: Override risk tolerance (e.g., 'low', 'moderate', 'high')
        investment_amount: New total TAO amount to allocate
        allocation_adjustments: Mapping of actions to new allocation proportions (0..1)

    Returns:
        Updated strategy dict (not saved).
    """
    try:
        updated = dict(strategy)
        if risk_tolerance:
            updated["risk_tolerance"] = risk_tolerance
        if investment_amount is not None:
            updated["investment_amount"] = float(investment_amount)

        recs = list(updated.get("recommendations", []))
        if allocation_adjustments:
            for rec in recs:
                act = rec.get("action")
                if act in allocation_adjustments:
                    rec["allocation"] = allocation_adjustments[act]
                    if investment_amount is not None and isinstance(rec.get("allocation"), (int, float)):
                        rec["amount"] = float(investment_amount) * float(rec["allocation"])
        updated["recommendations"] = recs
        return {"success": True, "strategy": updated}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("save_strategy_as")
def save_strategy_as(strategy: Dict[str, Any], filename: Optional[str] = None) -> Dict[str, Any]:
    """
    Save a strategy object to data/strategies with a specified filename.

    Args:
        strategy: Strategy dictionary
        filename: Optional filename; if omitted, uses strategy_id.json
    """
    try:
        if not filename:
            filename = f"{strategy.get('strategy_id', f'strategy_{int(time.time())}')}.json"
        file_path = STRATEGY_DIR / filename
        with open(file_path, 'w') as f:
            json.dump(strategy, f, indent=2, default=str)
        return {"success": True, "file_path": str(file_path)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_logger_wrapper("discover_analysis_files")
def discover_analysis_files() -> Dict[str, Any]:
    """
    Discover available analysis summary files for strategy generation.
    
    Returns:
        Dictionary containing available analysis files
    """
    try:
        analysis_dir = Path("data/analysis")
        if not analysis_dir.exists():
            return {"success": False, "error": "Analysis directory not found"}
        
        analysis_files = []
        
        # Look for markdown summary files
        for md_file in analysis_dir.glob("*summary*.md"):
            file_info = {
                "file_path": str(md_file),
                "filename": md_file.name,
                "size_kb": md_file.stat().st_size / 1024,
                "modified": datetime.fromtimestamp(md_file.stat().st_mtime).isoformat(),
                "type": "analysis_summary"
            }
            
            # Look for associated chart files
            timestamp_part = md_file.stem.split('_')[-2:]
            timestamp_str = '_'.join(timestamp_part)
            
            chart_count = len(list(analysis_dir.glob(f"*{timestamp_str}.png")))
            file_info["associated_charts"] = chart_count
            
            analysis_files.append(file_info)
        
        # Sort by modification time (newest first)
        analysis_files.sort(key=lambda x: x["modified"], reverse=True)
        
        strategy_logger.info(f"Discovered {len(analysis_files)} analysis files")
        payload = {"success": True, "analysis_files": analysis_files, "count": len(analysis_files)}
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_files",
                data={"files": analysis_files},
                message=f"Found {len(analysis_files)} analysis files"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to discover analysis files: {str(e)}")
        return {"success": False, "error": str(e)}
