"""
Enhanced strategy tools with backtesting, performance tracking, ML integration, and dynamic templates.
"""

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Tuple
from functools import wraps
import pandas as pd
import numpy as np

try:
    from langchain_core.tools import tool as _lc_tool
except ImportError:
    def _lc_tool(func):
        return func

from config.logging_config import get_logger
strategy_logger = get_logger("strategy_enhanced", extra={"service":"strategy"})

# Enhanced strategy storage
STRATEGY_DIR = Path("data/strategies")
BACKTEST_DIR = Path("data/backtests")
MODELS_DIR = Path("data/models")

for dir_path in [STRATEGY_DIR, BACKTEST_DIR, MODELS_DIR]:
    dir_path.mkdir(exist_ok=True)

def strategy_enhanced_logger_wrapper(func_name: str):
    """Enhanced decorator for logging strategy operations"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            strategy_logger.info(f"Starting enhanced strategy operation: {func_name}")
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                strategy_logger.info(f"Enhanced strategy operation completed: {func_name} - {duration:.2f}s")
                return result
            except Exception as e:
                strategy_logger.error(f"Enhanced strategy operation failed: {func_name} - {str(e)}")
                raise
        return wrapper
    return decorator


@_lc_tool
@strategy_enhanced_logger_wrapper("backtest_strategy")
def backtest_strategy(
    strategy: Dict[str, Any],
    historical_data: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    initial_capital: float = 10000.0
) -> Dict[str, Any]:
    """
    Backtest investment strategy using historical data.
    
    Args:
        strategy: Strategy dictionary to backtest
        historical_data: Path to historical data CSV or None to discover
        start_date: Start date for backtest (YYYY-MM-DD)
        end_date: End date for backtest (YYYY-MM-DD)
        initial_capital: Initial capital for backtest
        
    Returns:
        Dict containing backtest results and performance metrics
    """
    try:
        # Discover historical data if not provided (prefer analysis_ready, then combined)
        if not historical_data:
            candidates = []
            try:
                candidates.extend(list(Path("data/analysis_ready").glob("*.csv")))
            except Exception:
                pass
            try:
                candidates.extend(list(Path("data/combined").glob("*.csv")))
            except Exception:
                pass
            if not candidates:
                return {"success": False, "error": "No historical data found in analysis_ready or combined"}
            historical_data = str(sorted(candidates)[-1])
        
        # Load historical data
        df = pd.read_csv(historical_data)
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')
        
        # Filter by date range
        if start_date:
            df = df[df.index >= start_date]
        if end_date:
            df = df[df.index <= end_date]
        
        if len(df) < 30:
            return {"success": False, "error": "Insufficient historical data for backtest"}
        
        # Initialize backtest variables
        capital = initial_capital
        positions = {}
        trades = []
        portfolio_values = []
        
        # Extract strategy parameters
        strategy_type = strategy.get("strategy_type", "balanced")
        recommendations = strategy.get("recommendations", [])
        
        # Run backtest simulation
        for i, (date, row) in enumerate(df.iterrows()):
            if i == 0:
                continue
            
            # Calculate signals based on strategy type
            signals = calculate_strategy_signals(df.iloc[:i+1], strategy_type)
            
            # Execute trades based on signals
            for signal in signals:
                if signal["action"] == "BUY" and capital > 0:
                    position_size = min(capital * signal.get("allocation", 0.1), capital)
                    if position_size > 100:
                        positions[date] = {
                            "entry_price": row.get("price_tao_per_alpha", 1.0),
                            "size": position_size,
                            "type": "LONG"
                        }
                        capital -= position_size
                        trades.append({
                            "date": date,
                            "action": "BUY",
                            "price": row.get("price_tao_per_alpha", 1.0),
                            "size": position_size,
                            "capital_remaining": capital
                        })
                
                elif signal["action"] == "SELL" and positions:
                    oldest_date = min(positions.keys())
                    position = positions.pop(oldest_date)
                    exit_price = row.get("price_tao_per_alpha", 1.0)
                    pnl = (exit_price - position["entry_price"]) * (position["size"] / position["entry_price"])
                    capital += position["size"] + pnl
                    
                    trades.append({
                        "date": date,
                        "action": "SELL",
                        "price": exit_price,
                        "size": position["size"],
                        "pnl": pnl,
                        "capital_remaining": capital
                    })
            
            # Calculate portfolio value
            position_value = sum(
                pos["size"] * (row.get("price_tao_per_alpha", 1.0) / pos["entry_price"])
                for pos in positions.values()
            )
            total_value = capital + position_value
            portfolio_values.append({
                "date": date,
                "total_value": total_value,
                "cash": capital,
                "positions_value": position_value
            })
        
        # Calculate performance metrics
        performance = calculate_backtest_performance(portfolio_values, initial_capital, trades)
        
        # Save backtest results
        backtest_id = f"backtest_{strategy.get('strategy_id', 'unknown')}_{int(time.time())}"
        backtest_result = {
            "backtest_id": backtest_id,
            "strategy_id": strategy.get("strategy_id"),
            "timestamp": datetime.now().isoformat(),
            "parameters": {
                "historical_data": historical_data,
                "start_date": start_date,
                "end_date": end_date,
                "initial_capital": initial_capital
            },
            "performance": performance,
            "trades": trades,
            "portfolio_values": portfolio_values[-10:],
            "total_trades": len(trades)
        }
        
        # Save to file
        backtest_file = BACKTEST_DIR / f"{backtest_id}.json"
        with open(backtest_file, 'w') as f:
            json.dump(backtest_result, f, indent=2, default=str)
        
        strategy_logger.info(f"Backtest completed: {len(trades)} trades, {performance.get('total_return', 0):.2%} return")
        payload = {"success": True, "backtest": backtest_result}
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_backtest",
                data={"performance": performance, "trades": trades[:50], "chart": backtest_result.get("visualizations", {}).get("equity_curve")},
                message="Backtest complete"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Backtest failed: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_enhanced_logger_wrapper("track_strategy_performance")
def track_strategy_performance(
    strategy_id: str,
    current_portfolio_status: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Track real-time performance of deployed strategy.
    
    Args:
        strategy_id: ID of strategy to track
        current_portfolio_status: Current portfolio status from stake_agent
        
    Returns:
        Dict containing performance tracking results
    """
    try:
        # Load strategy
        strategy_files = list(STRATEGY_DIR.glob(f"*{strategy_id}*.json"))
        if not strategy_files:
            return {"success": False, "error": f"Strategy {strategy_id} not found"}
        
        with open(strategy_files[0], 'r') as f:
            strategy = json.load(f)
        
        # Load historical performance data
        performance_file = STRATEGY_DIR / f"performance_{strategy_id}.json"
        performance_history = []
        
        if performance_file.exists():
            with open(performance_file, 'r') as f:
                performance_history = json.load(f)
        
        # Calculate current performance metrics
        current_metrics = {}
        if current_portfolio_status:
            portfolio = current_portfolio_status.get("portfolio", {})
            current_value = portfolio.get("total_balance", 0)
            
            if performance_history:
                initial_value = performance_history[0].get("portfolio_value", current_value)
                if initial_value > 0:
                    total_return = (current_value - initial_value) / initial_value
                    current_metrics = {
                        "total_return": total_return,
                        "current_value": current_value,
                        "risk_score": portfolio.get("risk_metrics", {}).get("risk_score", 0)
                    }
        
        # Update performance history
        performance_entry = {
            "timestamp": datetime.now().isoformat(),
            "portfolio_value": current_portfolio_status.get("portfolio", {}).get("total_balance", 0) if current_portfolio_status else 0,
            "metrics": current_metrics
        }
        
        performance_history.append(performance_entry)
        performance_history = performance_history[-100:]  # Keep last 100 entries
        
        # Save updated performance history
        with open(performance_file, 'w') as f:
            json.dump(performance_history, f, indent=2, default=str)
        
        # Generate performance report
        performance_report = {
            "strategy_id": strategy_id,
            "tracking_timestamp": datetime.now().isoformat(),
            "current_metrics": current_metrics,
            "performance_trend": analyze_performance_trend(performance_history),
            "recommendations": generate_performance_recommendations(current_metrics)
        }
        
        strategy_logger.info(f"Performance tracking updated for strategy {strategy_id}")
        payload = {"success": True, "performance_report": performance_report}
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_tracking",
                data=performance_report,
                message="Performance tracking updated"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Performance tracking failed: {str(e)}")
        return {"success": False, "error": str(e)}


@_lc_tool
@strategy_enhanced_logger_wrapper("compare_strategies")
def compare_strategies(
    strategy_ids: List[str],
    comparison_metrics: List[str] = ["total_return", "sharpe_ratio", "max_drawdown"]
) -> Dict[str, Any]:
    """
    Compare performance of multiple strategies.
    
    Args:
        strategy_ids: List of strategy IDs to compare
        comparison_metrics: Metrics to compare
        
    Returns:
        Dict containing strategy comparison results
    """
    try:
        strategies_data = []
        
        for strategy_id in strategy_ids:
            # Load strategy
            strategy_files = list(STRATEGY_DIR.glob(f"*{strategy_id}*.json"))
            if strategy_files:
                with open(strategy_files[0], 'r') as f:
                    strategy = json.load(f)
                
                # Load backtest results
                backtest_files = list(BACKTEST_DIR.glob(f"*{strategy_id}*.json"))
                backtest_data = None
                if backtest_files:
                    with open(backtest_files[0], 'r') as f:
                        backtest_data = json.load(f)
                
                strategies_data.append({
                    "strategy_id": strategy_id,
                    "strategy": strategy,
                    "backtest": backtest_data
                })
        
        # Compare strategies
        comparison = {
            "comparison_timestamp": datetime.now().isoformat(),
            "strategies_compared": len(strategies_data),
            "metrics": {},
            "rankings": {},
            "recommendations": []
        }
        
        for metric in comparison_metrics:
            metric_values = {}
            for strategy_data in strategies_data:
                if strategy_data["backtest"]:
                    performance = strategy_data["backtest"].get("performance", {})
                    metric_values[strategy_data["strategy_id"]] = performance.get(metric, 0)
            
            comparison["metrics"][metric] = metric_values
            
            # Rank strategies by this metric
            if metric == "max_drawdown":
                # Lower is better for drawdown
                ranked = sorted(metric_values.items(), key=lambda x: x[1])
            else:
                # Higher is better for returns/sharpe
                ranked = sorted(metric_values.items(), key=lambda x: x[1], reverse=True)
            
            comparison["rankings"][metric] = [{"strategy_id": sid, "value": val, "rank": i+1} 
                                           for i, (sid, val) in enumerate(ranked)]
        
        # Generate comparison recommendations
        if comparison["rankings"]:
            best_overall = find_best_overall_strategy(comparison["rankings"])
            comparison["recommendations"].append({
                "type": "best_overall",
                "strategy_id": best_overall,
                "reasoning": "Best performance across multiple metrics"
            })
        
        strategy_logger.info(f"Strategy comparison completed for {len(strategy_ids)} strategies")
        payload = {"success": True, "comparison": comparison}
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_comparison",
                data=comparison,
                message="Strategy comparison"
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Strategy comparison failed: {str(e)}")
        return {"success": False, "error": str(e)}


def calculate_strategy_signals(df: pd.DataFrame, strategy_type: str) -> List[Dict]:
    """Calculate trading signals based on strategy type"""
    signals = []
    
    if len(df) < 20:
        return signals
    
    current_price = df['price_tao_per_alpha'].iloc[-1] if 'price_tao_per_alpha' in df.columns else 1.0
    ma_20 = df['price_tao_per_alpha'].rolling(20).mean().iloc[-1] if len(df) >= 20 else current_price
    
    if strategy_type in ["momentum", "aggressive"]:
        if current_price > ma_20 * 1.02:  # 2% above moving average
            signals.append({"action": "BUY", "allocation": 0.3, "reason": "momentum_breakout"})
        elif current_price < ma_20 * 0.98:  # 2% below moving average
            signals.append({"action": "SELL", "allocation": 1.0, "reason": "momentum_breakdown"})
    
    elif strategy_type in ["contrarian", "conservative"]:
        std_20 = df['price_tao_per_alpha'].rolling(20).std().iloc[-1] if len(df) >= 20 else 0
        if current_price < ma_20 - 2 * std_20:  # 2 std below mean
            signals.append({"action": "BUY", "allocation": 0.4, "reason": "mean_reversion_buy"})
        elif current_price > ma_20 + 2 * std_20:  # 2 std above mean
            signals.append({"action": "SELL", "allocation": 1.0, "reason": "mean_reversion_sell"})
    
    return signals


def calculate_backtest_performance(portfolio_values: List[Dict], initial_capital: float, trades: List[Dict]) -> Dict[str, Any]:
    """Calculate comprehensive backtest performance metrics"""
    if not portfolio_values:
        return {}
    
    values = [pv["total_value"] for pv in portfolio_values]
    returns = np.diff(values) / values[:-1] if len(values) > 1 else [0]
    
    final_value = values[-1]
    total_return = (final_value - initial_capital) / initial_capital
    
    performance = {
        "total_return": total_return,
        "annualized_return": (1 + total_return) ** (252 / len(values)) - 1 if len(values) > 1 else 0,
        "volatility": np.std(returns) * np.sqrt(252) if len(returns) > 0 else 0,
        "sharpe_ratio": (np.mean(returns) * 252) / (np.std(returns) * np.sqrt(252)) if len(returns) > 0 and np.std(returns) > 0 else 0,
        "max_drawdown": calculate_max_drawdown(values),
        "win_rate": calculate_win_rate(trades),
        "total_trades": len(trades),
        "final_value": final_value
    }
    
    return performance


def calculate_max_drawdown(values: List[float]) -> float:
    """Calculate maximum drawdown"""
    if not values:
        return 0
    
    peak = values[0]
    max_dd = 0
    
    for value in values:
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak if peak > 0 else 0
        if drawdown > max_dd:
            max_dd = drawdown
    
    return max_dd


def calculate_win_rate(trades: List[Dict]) -> float:
    """Calculate win rate from trades"""
    if not trades:
        return 0
    
    winning_trades = sum(1 for trade in trades if trade.get("pnl", 0) > 0)
    return winning_trades / len(trades)


def analyze_performance_trend(performance_history: List[Dict]) -> Dict[str, Any]:
    """Analyze performance trend from history"""
    if len(performance_history) < 2:
        return {"trend": "insufficient_data"}
    
    values = [entry.get("portfolio_value", 0) for entry in performance_history]
    recent_values = values[-10:] if len(values) >= 10 else values
    
    if len(recent_values) >= 2:
        trend_slope = (recent_values[-1] - recent_values[0]) / len(recent_values)
        trend_direction = "upward" if trend_slope > 0 else "downward" if trend_slope < 0 else "flat"
    else:
        trend_direction = "insufficient_data"
    
    return {
        "trend": trend_direction,
        "recent_performance": recent_values,
        "data_points": len(performance_history)
    }


def generate_performance_recommendations(current_metrics: Dict) -> List[str]:
    """Generate recommendations based on current performance"""
    recommendations = []
    
    total_return = current_metrics.get("total_return", 0)
    risk_score = current_metrics.get("risk_score", 0)
    
    if total_return < -0.1:  # -10% return
        recommendations.append("Consider reducing position size due to poor performance")
    elif total_return > 0.2:  # +20% return
        recommendations.append("Consider taking profits or rebalancing")
    
    if risk_score > 70:
        recommendations.append("High risk detected - consider reducing exposure")
    elif risk_score < 30:
        recommendations.append("Low risk - consider increasing position size")
    
    if not recommendations:
        recommendations.append("Performance within acceptable range - continue monitoring")
    
    return recommendations


@_lc_tool
@strategy_enhanced_logger_wrapper("generate_enhanced_strategy")
def generate_enhanced_strategy(
    analysis_data: Dict[str, Any],
    strategy_type: str = "balanced",
    risk_tolerance: str = "medium",
    target_return: float = 0.15
) -> Dict[str, Any]:
    """
    Generate an enhanced investment strategy based on analysis data.
    
    Args:
        analysis_data: Analysis results from analysis agent
        strategy_type: Type of strategy (conservative, balanced, aggressive)
        risk_tolerance: Risk tolerance level (low, medium, high)
        target_return: Target annual return (default 15%)
    
    Returns:
        Dict containing strategy recommendations and allocations
    """
    try:
        # Extract key metrics from analysis data
        correlations = analysis_data.get("correlations", {})
        performance_metrics = analysis_data.get("performance_metrics", {})
        risk_metrics = analysis_data.get("risk_metrics", {})
        
        # Generate strategy based on type
        if strategy_type == "conservative":
            max_allocation = 0.15
            min_return_threshold = 0.05
        elif strategy_type == "aggressive":
            max_allocation = 0.40
            min_return_threshold = 0.20
        else:  # balanced
            max_allocation = 0.25
            min_return_threshold = 0.10
        
        # Create allocations based on performance and risk
        allocations = {}
        recommendations = []
        
        for subnet_id, metrics in performance_metrics.items():
            return_rate = metrics.get("return", 0)
            volatility = metrics.get("volatility", 0)
            sharpe_ratio = metrics.get("sharpe_ratio", 0)
            
            # Calculate allocation based on risk-adjusted returns
            if return_rate > min_return_threshold and sharpe_ratio > 0.5:
                # Risk-adjusted allocation
                base_allocation = min(max_allocation, return_rate / target_return * 0.2)
                risk_adjustment = max(0.5, 1 - volatility / 100)
                final_allocation = base_allocation * risk_adjustment
                
                allocations[subnet_id] = round(final_allocation, 3)
                recommendations.append(f"Subnet {subnet_id}: {final_allocation:.1%} allocation (Return: {return_rate:.1%}, Sharpe: {sharpe_ratio:.2f})")
        
        # Normalize allocations to not exceed 100%
        total_allocation = sum(allocations.values())
        if total_allocation > 1.0:
            for subnet_id in allocations:
                allocations[subnet_id] = allocations[subnet_id] / total_allocation
        
        strategy = {
            "strategy_id": f"enhanced_{strategy_type}_{int(time.time())}",
            "strategy_type": strategy_type,
            "risk_tolerance": risk_tolerance,
            "target_return": target_return,
            "allocations": allocations,
            "recommendations": recommendations,
            "total_allocation": sum(allocations.values()),
            "expected_return": sum(allocations[sid] * performance_metrics.get(sid, {}).get("return", 0) for sid in allocations),
            "created_at": time.time()
        }
        
        # Save strategy
        strategy_file = STRATEGY_DIR / f"{strategy['strategy_id']}.json"
        with open(strategy_file, 'w') as f:
            json.dump(strategy, f, indent=2)
        
        return {
            "success": True,
            "strategy": strategy,
            "strategy_file": str(strategy_file),
            "summary": f"Generated {strategy_type} strategy with {len(allocations)} subnet allocations"
        }
        
    except Exception as e:
        logger.error(f"generate_enhanced_strategy failed: {e}")
        return {"success": False, "error": str(e)}


def find_best_overall_strategy(rankings: Dict) -> str:
    """Find best overall strategy across all metrics"""
    strategy_scores = {}
    
    for metric, ranked_list in rankings.items():
        for entry in ranked_list:
            strategy_id = entry["strategy_id"]
            rank = entry["rank"]
            
            if strategy_id not in strategy_scores:
                strategy_scores[strategy_id] = 0
            
            # Lower rank is better, so subtract from max possible rank
            strategy_scores[strategy_id] += (len(ranked_list) - rank + 1)
    
    # Return strategy with highest score
    return max(strategy_scores.items(), key=lambda x: x[1])[0] if strategy_scores else "unknown"
