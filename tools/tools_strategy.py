"""
Strategy Tools - Comprehensive investment strategy generation and management toolkit providing strategy creation, backtesting, performance tracking, and ML integration. Supports multiple strategy types with risk-adjusted position sizing and comprehensive evaluation metrics.

Core Functions:
- discover_analysis_files
- load_analysis_summary
- generate_investment_strategy
- save_strategy
- load_strategy
- list_available_strategies
- evaluate_strategy_performance
- backtest_strategy
- track_strategy_performance
- compare_strategies
- generate_returns_strategy
- optimize_strategy_parameters
- calculate_risk_metrics
- export_strategy_report

LangChain Tools:
- discover_analysis_files()
- load_analysis_summary()
- generate_investment_strategy()
- save_strategy()
- load_strategy()
- list_available_strategies()
- evaluate_strategy_performance()
- backtest_strategy()
- track_strategy_performance()
- compare_strategies()
- generate_returns_strategy()
- optimize_strategy_parameters()
- calculate_risk_metrics()
- export_strategy_report()

Type: Core
Status: Production
Priority: High
Used by: strategy_agent, decision_agent, analysis_agent, orchestrator_agent


Documentation: tools_strategy.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with strategy types and risk levels
# - Return value specifications with strategy structure and metrics
# - Usage examples for different strategy generation scenarios
# - Error handling for data validation and calculation errors
# - Performance considerations for backtesting operations
# - Risk management integration and validation
# - Strategy versioning and metadata management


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

from logs.logger import log_tool_call
from config.logging_config import get_logger
strategy_logger = get_logger("strategy_tools", extra={"service":"strategy"})
from tools.tools_returns_quick import (
    quick_returns_summary as quick_returns_summary_tool,
)
from tools.tools_risk import (
    risk_dynamic_position_sizing as risk_size_tool,
    risk_stop_loss_levels as risk_stops_tool,
    risk_portfolio_metrics as risk_port_tool,
)
from tools.tools_risk import (
    risk_compute_stats as _risk_stats_tool,
    risk_correlation_matrix as _risk_corr_tool,
)
try:
    from tools.tools_strategy_ml import ml_optimize_allocation as _ml_opt_alloc, ml_predict_subnet_scores as _ml_scores
except Exception:
    _ml_opt_alloc = None  # type: ignore
    _ml_scores = None  # type: ignore
try:
    # Optional import for friendly reference resolution
    from tools.tools_file_resolver import resolve_file_reference as _resolve_file_ref_tool
except Exception:
    _resolve_file_ref_tool = None  # type: ignore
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


@strategy_logger_wrapper("generate_investment_strategy")
def generate_investment_strategy(
    analysis_summary_file: Optional[str] = None,
    strategy_type: str = "balanced",
    risk_tolerance: str = "moderate",
    time_horizon: str = "medium",
    investment_amount: Optional[float] = None,
    time_period_analyzed: Optional[str] = None,
    current_portfolio: Optional[Dict[str, Any]] = None,
    # Enhanced optional inputs
    analysis_insights: Optional[Dict[str, Any]] = None,
    target_timeframe: Optional[str] = None,
    netuids: Optional[List[int]] = None,
    top_n: int = 5,
    use_risk_engine: bool = True,
    use_ml: bool = False,
    persist_features: bool = True,
) -> Dict[str, Any]:
    """
    Generate investment strategy based on analysis summary and parameters with enhanced TAO amount awareness.
    
    Args:
        analysis_summary_file: Path to markdown analysis summary
        strategy_type: Type of strategy (conservative, balanced, aggressive, momentum, contrarian)
        risk_tolerance: Risk tolerance level (low, moderate, high)
        time_horizon: Investment time horizon (short, medium, long)
        investment_amount: Total amount to invest in TAO. If None, the function
            will attempt to auto-detect from the current wallet free balance.
        time_period_analyzed: Description of time range analyzed (e.g., "last 30 days", "past week")
        current_portfolio: Current staking positions for context
        analysis_insights: Optional analysis data dictionary
        target_timeframe: Target timeframe for analysis
        netuids: Optional list of specific subnet IDs to consider
        top_n: Number of top subnets to consider
        use_risk_engine: Whether to use risk engine for position sizing
        use_ml: Whether to use ML optimization
        persist_features: Whether to persist strategy features
        
    Returns:
        Dictionary containing complete investment strategy with specific TAO allocations
    """
    try:
        # Test-friendly fallback: when MOCK_STAKE_EXEC=1 and no insights provided,
        # produce a minimal viable strategy using provided netuids or defaults.
        if os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True") and not analysis_insights:
            strategy_id = f"strategy_{int(time.time())}"
            targets = netuids or [18, 82, 94][: max(1, min(top_n, 3))]
            amt = float(investment_amount or 0.0)
            per = round(amt / float(len(targets) or 1), 6) if amt > 0 else 0.0
            rec = {
                "action": "BUY",
                "allocation": 1.0 if amt > 0 else 0.0,
                "amount": amt,
                "target_subnets": targets,
                "per_subnet_amounts": {str(int(n)): per for n in targets},
                "reasoning": "Test fallback allocation across provided subnets",
                "source": "test-fallback",
                "timeframe": target_timeframe or "1h",
            }
            return {
                "success": True,
                "strategy_id": strategy_id,
                "strategy_type": strategy_type,
                "risk_tolerance": risk_tolerance,
                "investment_amount": amt,
                "recommendations": [rec],
                "allocation": {str(int(n)): per for n in targets},
                "message": "Generated fallback strategy (MOCK_STAKE_EXEC=1)",
            }
        # Auto-detect investment amount from live portfolio if not provided
        sizing_source = "explicit"
        detected_amount: float = 0.0
        if investment_amount is None:
            detected_amount: float = 0.0
            try:
                from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio_status
                args = {"include_performance": False, "include_risk_metrics": False}
                if hasattr(_get_portfolio_status, "invoke"):
                    port = _get_portfolio_status.invoke(args)  # type: ignore[attr-defined]
                else:
                    port = _get_portfolio_status(**args)  # type: ignore[misc]
                # Extract available balance from standardized response
                if isinstance(port, dict):
                    data = port.get("data") or {}
                    portfolio = data.get("portfolio") or {}
                    summary = portfolio.get("portfolio_summary") or {}
                    detected_amount = float(summary.get("available_balance", 0.0) or 0.0)
                    strategy_logger.info(f"Detected available_balance from portfolio: {detected_amount}")
                    sizing_source = "portfolio_auto"
            except Exception:
                detected_amount = 0.0
                strategy_logger.info("Auto-detect investment_amount failed; defaulting to 0.0")
            investment_amount = max(float(detected_amount), 0.0)
            strategy_logger.info(f"Using investment_amount={investment_amount} for strategy generation")

        strategy_id = f"strategy_{int(time.time())}"
        strategy = {
            "strategy_id": strategy_id,
            "timestamp": datetime.now().isoformat(),
            "created_at": datetime.now().isoformat(),
            "strategy_type": strategy_type,
            "risk_tolerance": risk_tolerance,
            "time_horizon": time_horizon,
            "investment_amount": float(investment_amount or 0.0),
            "time_period_analyzed": time_period_analyzed or (target_timeframe or "Recent data"),
            "current_portfolio": current_portfolio or {},
            "analysis_file": analysis_summary_file,
            "recommendations": [],
            "tao_allocation_summary": {
                "total_tao_to_invest": float(investment_amount or 0.0),
                "minimum_stake_per_subnet": 0.1,  # Minimum viable stake
                "recommended_subnet_count": None,  # Will be calculated
                "diversification_approach": None,   # Will be determined by strategy type
                "detected_available_balance": float(detected_amount or 0.0),
                "sizing_source": sizing_source
            },
            "risk_metrics": {},
            "expected_returns": {},
            "allocation": {}
        }
        # Attach knowledge context/citations if provided
        try:
            if analysis_insights and isinstance(analysis_insights, dict):
                if analysis_insights.get("knowledge_context"):
                    strategy["knowledge_context"] = str(analysis_insights.get("knowledge_context"))[:8000]
                # Support various keys for citations/results
                cites = analysis_insights.get("knowledge_results") or analysis_insights.get("citations")
                if isinstance(cites, list) and len(cites) > 0:
                    # Store only compact fields to keep size small
                    def _compact(r: Dict[str, Any]) -> Dict[str, Any]:
                        return {
                            k: r.get(k) for k in ("chunk_id","page_start","page_end","score") if k in r
                        }
                    strategy["knowledge_citations"] = [_compact(r) for r in cites[:8] if isinstance(r, dict)]
        except Exception:
            pass
        # Resolve insights: accept either a pre-parsed insights dict or a file path
        insights_obj: Dict[str, Any] = {}
        if analysis_insights and isinstance(analysis_insights, dict):
            insights_obj = analysis_insights
        elif analysis_summary_file:
            loaded = load_analysis_summary(analysis_summary_file)
            if not loaded.get("success"):
                return {"success": False, "error": loaded.get("error", "Failed to load analysis summary")}
            insights_obj = loaded.get("insights", {})
        # Extract key metrics for strategy generation (may be empty)
        key_metrics = insights_obj.get("key_metrics", {})
        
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
        else:
            # Fallback when parsed metrics are unavailable: select subnets by recent returns
            stype = (strategy_type or "balanced").lower()
            if stype in {"allocation", "alloc", "recommendation"}:
                stype = "balanced"
            tf = (target_timeframe or "24h")
            try:
                qr = quick_returns_summary_tool(
                    netuids=netuids,
                    timeframe=tf,
                    res_hint="5m",
                    top_n=int(top_n or 5),
                    combine_all_matching=True,
                    mode="gainers",
                    include_series=False,
                )
                rows = qr.get("summary", {}).get("rows", []) if qr.get("success") else []
                ranked = sorted(rows, key=lambda r: r.get("return_pct", float("-inf")), reverse=True)[: int(top_n or 5)]
                picked = [int(r.get("netuid")) for r in ranked if r.get("netuid") is not None]
                viable = picked[:]
                # allocation fraction by type
                alloc_frac = 0.8 if stype == "aggressive" else 0.7 if stype == "balanced" else 0.6
                alloc_amount = max(0.0, investment_amount * alloc_frac)
                allocated_map: Dict[int, float] = {}
                feature_snapshot: Dict[str, Any] = {}
                # Optional ML-based allocation
                if bool(use_ml) and _ml_opt_alloc is not None and viable and alloc_amount > 0:
                    ml_res = _ml_opt_alloc(
                        total_amount=alloc_amount,
                        netuids=viable,
                        timeframe=tf,
                        res_hint="5m",
                        top_n=int(top_n or 5),
                    )
                    if isinstance(ml_res, dict) and ml_res.get("success") and ml_res.get("allocation"):
                        allocated_map = {int(k): float(v) for k, v in ml_res.get("allocation", {}).items()}
                        feature_snapshot["ml_scores"] = {str(int(k)): float(v) for k, v in (ml_res.get("scores", {}) or {}).items()}
                        feature_snapshot["used_ml"] = True
                # Risk-based allocation fallback or enhancement
                if not allocated_map and use_risk_engine and viable and alloc_amount > 0:
                    # LangChain tools may expose .invoke; prefer it if present
                    if hasattr(risk_size_tool, 'invoke'):
                        sized = risk_size_tool.invoke({
                            "total_amount": alloc_amount,
                            "netuids": viable,
                            "timeframe": tf,
                            "res_hint": "5m",
                            "risk_tolerance": risk_tolerance,
                        })
                    else:
                        sized = risk_size_tool(
                            total_amount=alloc_amount,
                            netuids=viable,
                            timeframe=tf,
                            res_hint="5m",
                            risk_tolerance=risk_tolerance,
                        )
                    if sized.get("success") and sized.get("allocation"):
                        allocated_map = sized["allocation"]
                        feature_snapshot["risk_weights"] = sized.get("weights")
                if not allocated_map and viable:
                    # fallback equal weights
                    per = alloc_amount / len(viable)
                    allocated_map = {n: round(per, 6) for n in viable}
                # Persist feature snapshot if requested
                if persist_features and (viable or allocated_map):
                    try:
                        stats = _risk_stats_tool.invoke({"netuids": viable, "timeframe": tf, "res_hint": "5m"}) if hasattr(_risk_stats_tool, 'invoke') else _risk_stats_tool(netuids=viable, timeframe=tf, res_hint="5m")  # type: ignore
                        corr = _risk_corr_tool.invoke({"netuids": viable, "timeframe": tf, "res_hint": "5m"}) if hasattr(_risk_corr_tool, 'invoke') else _risk_corr_tool(netuids=viable, timeframe=tf, res_hint="5m")  # type: ignore
                    except Exception:
                        stats, corr = ({}, {}), ({}, {})
                    if not feature_snapshot.get("ml_scores") and _ml_scores is not None:
                        try:
                            mlsc = _ml_scores(netuids=viable, timeframe=tf, res_hint="5m")
                            if isinstance(mlsc, dict) and mlsc.get("success"):
                                feature_snapshot["ml_scores"] = {str(int(k)): float(v) for k, v in (mlsc.get("scores", {}) or {}).items()}
                        except Exception:
                            pass
                    feature_snapshot.update({
                        "timeframe": tf,
                        "netuids": [int(n) for n in (viable or [])],
                        "allocated_map": {str(int(k)): float(v) for k, v in (allocated_map or {}).items()},
                        "risk_stats": (stats.get("stats") if isinstance(stats, dict) else {}),
                        "corr_order": (corr.get("order") if isinstance(corr, dict) else []),
                        "corr_matrix": (corr.get("matrix") if isinstance(corr, dict) else []),
                        "created_at": datetime.now().isoformat(),
                    })
                    try:
                        feat_dir = Path("data/strategy_features")
                        feat_dir.mkdir(parents=True, exist_ok=True)
                        feat_file = feat_dir / f"feature_snapshot_{strategy_id}.json"
                        with open(feat_file, "w") as fh:
                            json.dump(feature_snapshot, fh, indent=2)
                        strategy["features_file"] = str(feat_file)
                    except Exception as e:
                        strategy_logger.debug(f"Feature snapshot save skipped: {e}")
                if allocated_map:
                    # Stop-loss suggestions based on volatility
                    stops = {}
                    try:
                        if hasattr(risk_stops_tool, 'invoke'):
                            sl = risk_stops_tool.invoke({
                                "netuids": list(allocated_map.keys()),
                                "timeframe": tf,
                                "res_hint": "5m",
                            })
                        else:
                            sl = risk_stops_tool(netuids=list(allocated_map.keys()), timeframe=tf, res_hint="5m")
                        if sl.get("success"):
                            stops = sl.get("stop_loss_pct", {})
                    except Exception:
                        stops = {}
                    strategy["recommendations"].append({
                        "action": "BUY",
                        "allocation": round(alloc_amount / max(investment_amount, 1e-9), 2),
                        "amount": round(alloc_amount, 6),
                        "target_subnets": list(allocated_map.keys()),
                        "per_subnet_amount": None,  # Using per-subnet map in allocation
                        "per_subnet_amounts": {str(k): v for k, v in allocated_map.items()},
                        "stop_loss_pct": {str(k): stops.get(k) for k in allocated_map.keys()} if stops else {},
                        "reasoning": f"Risk-aware allocation to top performers over {tf}",
                        "source": "returns+risk_engine",
                        "timeframe": tf,
                    })
                    rem = max(0.0, investment_amount - alloc_amount)
                    if rem > 0:
                        strategy["recommendations"].append({
                            "action": "HOLD_CASH",
                            "allocation": round(rem / investment_amount, 2),
                            "amount": round(rem, 6),
                            "reasoning": "Maintain dry powder for rebalancing and drawdowns",
                        })
            except Exception:
                strategy["recommendations"].append({
                    "action": "HOLD_CASH",
                    "allocation": 1.0,
                    "amount": round(investment_amount, 6),
                    "reasoning": "Insufficient analysis data to allocate confidently",
                })
        
        # Add reserve analysis if available
        if "tao_reserve" in key_metrics and "alpha_reserve" in key_metrics:
            tao_reserve = key_metrics["tao_reserve"]
            alpha_reserve = key_metrics["alpha_reserve"]
            
            strategy["reserve_analysis"] = {
                "tao_liquidity": tao_reserve.get("Mean", 0),
                "alpha_liquidity": alpha_reserve.get("Mean", 0),
                "liquidity_risk": "low" if tao_reserve.get("Mean", 0) > 500 else "high"
            }
        
        # Build flat allocation map if explicit targets present
        allocation_map: Dict[str, float] = {}
        for rec in strategy.get("recommendations", []):
            if rec.get("action") in {"BUY", "STAKE_DIVERSIFIED", "STAKE_AGGRESSIVE_DIVERSIFIED", "STAKE_BALANCED_SPLIT", "STAKE_MOMENTUM_TREND"}:
                targets = rec.get("target_subnets") or []
                if rec.get("per_subnet_amount") and targets:
                    for n in targets:
                        allocation_map[str(n)] = round(float(rec["per_subnet_amount"]), 6)
                elif rec.get("per_subnet_amounts"):
                    for k, v in rec.get("per_subnet_amounts", {}).items():
                        try:
                            allocation_map[str(int(k))] = round(float(v), 6)
                        except Exception:
                            continue
                elif rec.get("amount") and targets and len(targets) == 1:
                    allocation_map[str(targets[0])] = round(float(rec["amount"]), 6)
        strategy["allocation"] = allocation_map

        # Portfolio risk metrics
        try:
            if hasattr(risk_port_tool, 'invoke'):
                risk_res = risk_port_tool.invoke({
                    "allocation_map": allocation_map,
                    "timeframe": target_timeframe or tf or "24h",
                    "res_hint": "5m",
                })
            else:
                risk_res = risk_port_tool(allocation_map=allocation_map, timeframe=target_timeframe or tf or "24h", res_hint="5m")
            if risk_res.get("success"):
                strategy.setdefault("risk_metrics", {})["portfolio"] = risk_res.get("metrics", {})
        except Exception:
            pass

        strategy_logger.info(f"Generated {strategy_type} strategy with {len(strategy['recommendations'])} recommendations")
        
        # Auto-save the generated strategy
        try:
            save_result = save_strategy.invoke({
                "strategy": strategy,
                "strategy_id": strategy_id
            })
            if save_result.get("success"):
                strategy_logger.info(f"Strategy automatically saved: {save_result.get('file_path')}")
        except Exception as e:
            strategy_logger.warning(f"Could not auto-save strategy: {e}")
        
        payload = {
            "success": True,
            "strategy": strategy,
            "strategy_id": strategy_id,
            "message": f"Generated {strategy_type} investment strategy"
        }
        # Include a frontend-friendly summary payload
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
                message="Generated balanced investment strategy",
                success=True,
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        strategy_logger.error(f"Failed to generate strategy: {str(e)}")
        return {"success": False, "error": str(e)}


def generate_conservative_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate conservative investment recommendations with specific TAO allocations"""
    recommendations = []
    
    # Calculate optimal subnet count for conservative approach
    min_stake = 0.1
    max_subnets = min(int(amount / min_stake), 3)  # Conservative: max 3 subnets
    
    if volatility < 0.2:  # Low volatility
        stake_amount = amount * 0.6
        if max_subnets > 1:
            per_subnet = stake_amount / max_subnets
            recommendations.append({
                "action": "STAKE_DIVERSIFIED",
                "allocation": 0.6,
                "total_amount": stake_amount,
                "per_subnet_amount": round(per_subnet, 2),
                "subnet_count": max_subnets,
                "reasoning": f"Conservative diversification across {max_subnets} subnets with {per_subnet:.2f} TAO each",
                "target_subnets": ["Top performing stable subnets"],
                "execution_timing": "Gradual over 3-5 days"
            })
        else:
            recommendations.append({
                "action": "STAKE_SINGLE",
                "allocation": 0.6,
                "amount": stake_amount,
                "reasoning": "Conservative single subnet focus due to limited TAO amount",
                "target_subnet": "Best performing stable subnet"
            })
        
        recommendations.append({
            "action": "HOLD_CASH",
            "allocation": 0.4,
            "amount": round(amount * 0.4, 2),
            "reasoning": "Reserve cash for opportunities during market dips or better entries"
        })
    else:
        recommendations.append({
            "action": "WAIT",
            "allocation": 1.0,
            "amount": amount,
            "reasoning": f"High volatility ({volatility:.2f}) - wait for price stabilization before staking {amount} TAO",
            "wait_conditions": "Volatility below 0.2 or clear trend reversal"
        })
    
    return recommendations


def generate_aggressive_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate aggressive investment recommendations with TAO-specific allocations"""
    recommendations = []
    
    # Aggressive: maximize subnet exposure
    min_stake = 0.1
    max_subnets = min(int(amount / min_stake), 5)  # Aggressive: up to 5 subnets
    
    stake_amount = amount * 0.8
    if max_subnets > 1:
        per_subnet = stake_amount / max_subnets
        recommendations.append({
            "action": "STAKE_AGGRESSIVE_DIVERSIFIED",
            "allocation": 0.8,
            "total_amount": stake_amount,
            "per_subnet_amount": round(per_subnet, 2),
            "subnet_count": max_subnets,
            "reasoning": f"Aggressive diversification across {max_subnets} high-growth subnets with {per_subnet:.2f} TAO each",
            "target_subnets": ["High growth potential subnets", "Momentum subnets"],
            "execution_timing": "Immediate deployment"
        })
    else:
        recommendations.append({
            "action": "STAKE_AGGRESSIVE_SINGLE",
            "allocation": 0.8,
            "amount": stake_amount,
            "reasoning": f"Aggressive single subnet concentration with {stake_amount:.2f} TAO",
            "target_subnet": "Highest momentum/growth subnet"
        })
    
    if volatility > 0.3:  # High volatility
        swing_amount = amount * 0.2
        recommendations.append({
            "action": "SWING_TRADE_RESERVE",
            "allocation": 0.2,
            "amount": swing_amount,
            "reasoning": f"Reserve {swing_amount:.2f} TAO for high volatility swing opportunities",
            "strategy": "Quick stake/unstake on significant price movements",
            "triggers": "Price moves >10% from recent average"
        })
    else:
        recommendations.append({
            "action": "HOLD_OPPORTUNITY_CASH",
            "allocation": 0.2,
            "amount": round(amount * 0.2, 2),
            "reasoning": "Reserve for immediate deployment on breakout signals"
        })
    
    return recommendations


@_lc_tool("generate_investment_strategy")
def _generate_investment_strategy_tool(
    analysis_summary_file: Optional[str] = None,
    strategy_type: str = "balanced",
    risk_tolerance: str = "moderate",
    time_horizon: str = "medium",
    investment_amount: Optional[float] = None,
    time_period_analyzed: Optional[str] = None,
    current_portfolio: Optional[Dict[str, Any]] = None,
    analysis_insights: Optional[Dict[str, Any]] = None,
    target_timeframe: Optional[str] = None,
    netuids: Optional[List[int]] = None,
    top_n: int = 5,
    use_risk_engine: bool = True,
    use_ml: bool = False,
    persist_features: bool = True,
) -> Dict[str, Any]:
    """LangChain tool wrapper for generate_investment_strategy.

    Exposes the full parameterized interface with a stable schema while
    delegating to the underlying implementation that contains logging and
    optional environment-driven fallbacks.
    """
    return generate_investment_strategy(
        analysis_summary_file=analysis_summary_file,
        strategy_type=strategy_type,
        risk_tolerance=risk_tolerance,
        time_horizon=time_horizon,
        investment_amount=investment_amount,
        time_period_analyzed=time_period_analyzed,
        current_portfolio=current_portfolio,
        analysis_insights=analysis_insights,
        target_timeframe=target_timeframe,
        netuids=netuids,
        top_n=top_n,
        use_risk_engine=use_risk_engine,
        use_ml=use_ml,
        persist_features=persist_features,
    )

def generate_balanced_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate balanced investment recommendations with optimal TAO diversification"""
    recommendations = []
    
    # Balanced: optimal diversification based on amount
    min_stake = 0.1
    optimal_subnets = min(int(amount / min_stake), 4)  # Balanced: up to 4 subnets
    
    primary_allocation = amount * 0.7
    if optimal_subnets > 2:
        # Split between growth and stability
        growth_amount = primary_allocation * 0.6
        stable_amount = primary_allocation * 0.4
        growth_per_subnet = growth_amount / min(optimal_subnets - 1, 2)
        
        recommendations.append({
            "action": "STAKE_GROWTH_PORTION",
            "allocation": 0.42,  # 60% of 70%
            "total_amount": growth_amount,
            "per_subnet_amount": round(growth_per_subnet, 2),
            "subnet_count": min(optimal_subnets - 1, 2),
            "reasoning": f"Growth-focused allocation: {growth_per_subnet:.2f} TAO each across high-performing subnets",
            "target_subnets": ["Top 2-3 performing subnets"],
            "execution_timing": "Phased over 2-3 days"
        })
        
        recommendations.append({
            "action": "STAKE_STABILITY_PORTION",
            "allocation": 0.28,  # 40% of 70%
            "amount": stable_amount,
            "reasoning": f"Stability allocation: {stable_amount:.2f} TAO to most stable subnet",
            "target_subnet": "Most consistent performing subnet"
        })
    else:
        per_subnet = primary_allocation / optimal_subnets
        recommendations.append({
            "action": "STAKE_BALANCED_SPLIT",
            "allocation": 0.7,
            "total_amount": primary_allocation,
            "per_subnet_amount": round(per_subnet, 2),
            "subnet_count": optimal_subnets,
            "reasoning": f"Balanced split: {per_subnet:.2f} TAO each across {optimal_subnets} well-performing subnets",
            "target_subnets": ["Mix of stable and growth subnets"]
        })
    
    recommendations.append({
        "action": "HOLD_REBALANCING_CASH",
        "allocation": 0.3,
        "amount": round(amount * 0.3, 2),
        "reasoning": "Maintain cash buffer for rebalancing opportunities and market corrections"
    })
    
    return recommendations


def generate_momentum_strategy(price_stats: Dict, volatility: float, amount: float) -> List[Dict]:
    """Generate momentum-based recommendations with TAO allocation strategy"""
    recommendations = []
    
    # Momentum: focus on trending subnets
    min_stake = 0.1
    momentum_subnets = min(int(amount / min_stake), 3)  # Focus on top 3 trending
    
    # Momentum strategy focuses on trend following
    primary_amount = amount * 0.75
    if momentum_subnets > 1:
        per_subnet = primary_amount / momentum_subnets
        recommendations.append({
            "action": "STAKE_MOMENTUM_TREND",
            "allocation": 0.75,
            "total_amount": primary_amount,
            "per_subnet_amount": round(per_subnet, 2),
            "subnet_count": momentum_subnets,
            "reasoning": f"Momentum trend following: {per_subnet:.2f} TAO each across {momentum_subnets} trending subnets",
            "target_subnets": ["Top momentum/trending subnets"],
            "momentum_threshold": "Recent 7-day price increase >10%",
            "exit_strategy": "Exit if trend reverses >15%",
            "execution_timing": "Quick deployment on confirmed trends"
        })
    else:
        recommendations.append({
            "action": "STAKE_SINGLE_MOMENTUM",
            "allocation": 0.75,
            "amount": primary_amount,
            "reasoning": f"Single momentum play: {primary_amount:.2f} TAO on strongest trending subnet",
            "target_subnet": "Highest momentum subnet"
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
    
    recommendations.append({
        "action": "HOLD_REVERSAL_CASH",
        "allocation": 0.1,
        "amount": round(amount * 0.1, 2),
        "reasoning": "Emergency reserve for trend reversal protection and quick exits"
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

# Provide a .invoke method for compatibility with callers expecting LangChain Tools
try:
    if not hasattr(generate_investment_strategy, 'invoke'):
        generate_investment_strategy.invoke = lambda payload: generate_investment_strategy(**(payload or {}))  # type: ignore[attr-defined]
except Exception:
    pass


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
@strategy_logger_wrapper("load_strategy_by_reference")
def load_strategy_by_reference(strategy_ref: str) -> Dict[str, Any]:
    """
    Load a strategy using a friendly reference like 'latest strategy'.

    Args:
        strategy_ref: Natural language reference to a strategy file

    Returns:
        Dict containing loaded strategy, or error if not found
    """
    try:
        if _resolve_file_ref_tool is None:
            return {"success": False, "error": "File resolver not available"}
        ref = _resolve_file_ref_tool.invoke({"file_ref": strategy_ref, "file_type": "strategies"})
        if not ref.get("success"):
            return {"success": False, "error": ref.get("error", "Unable to resolve strategy reference")}
        path = ref.get("file_path")
        if not path:
            return {"success": False, "error": "Resolved path is empty"}
        return load_strategy.invoke({"strategy_file_path": path})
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
