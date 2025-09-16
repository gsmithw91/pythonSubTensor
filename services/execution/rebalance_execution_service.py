#!/usr/bin/env python3
"""
Intelligent Rebalance Execution Service

Provides intelligent portfolio rebalancing based on recent subnet performance analysis.
Supports both traditional drift-based rebalancing and performance-based strategies.

Features:
- Performance-based rebalancing using fresh OHLC data
- Configurable rebalancing strategies (conservative, moderate, aggressive)
- Percentage-based rebalancing ("rebalance 10% of my portfolio")
- Risk assessment and validation
- Dry-run mode for safe testing

Env controls (defaults in parentheses):
- ENABLE_REBALANCE_EXECUTION_SERVICE (0)
- REBALANCE_EXECUTION_INTERVAL_SECONDS (1800)
- REBALANCE_DEFAULT_STRATEGY (moderate)
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from config.logging_config import get_logger

rebalance_exec_logger = get_logger("rebalance_exec_service", extra={"service": "rebalance"})


class RebalanceExecutionService:
    # Standardized metadata
    name: str = "intelligent_rebalance_service"
    version: str = "2.0.0"
    
    def __init__(self, interval_seconds: int = 1800, default_strategy: str = "moderate") -> None:
        self.interval_seconds = max(60, int(interval_seconds))
        self.default_strategy = default_strategy
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_status": None,
            "last_execute": None,
            "last_performance_analysis": None,
        }
        
        # Strategy configurations
        self.strategy_configs = {
            'conservative': {
                'max_single_move_pct': 0.05,  # Max 5% of portfolio in single move
                'risk_tolerance': 'low',
                'rebalance_threshold': 0.15,  # 15% drift threshold
                'max_positions': 3,
                'min_confidence_threshold': 0.7,
                'volatility_limit': 0.15
            },
            'moderate': {
                'max_single_move_pct': 0.10,  # Max 10% of portfolio in single move
                'risk_tolerance': 'medium',
                'rebalance_threshold': 0.20,  # 20% drift threshold
                'max_positions': 5,
                'min_confidence_threshold': 0.6,
                'volatility_limit': 0.25
            },
            'aggressive': {
                'max_single_move_pct': 0.20,  # Max 20% of portfolio in single move
                'risk_tolerance': 'high',
                'rebalance_threshold': 0.25,  # 25% drift threshold
                'max_positions': 8,
                'min_confidence_threshold': 0.5,
                'volatility_limit': 0.40
            }
        }

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self.stats["start_time"] = datetime.now().isoformat()
        self._thread = threading.Thread(target=self._loop, name="RebalanceExecutionLoop", daemon=True)
        self._thread.start()
        rebalance_exec_logger.info(f"RebalanceExecutionService started (interval {self.interval_seconds}s)")
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        return True

    def is_running(self) -> bool:
        """Check if the service is currently running."""
        return self._running
    
    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics."""
        return self.stats.copy()

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "stats": self.stats,
        }

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            # OK if running; degraded otherwise (still fine if disabled)
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            s = self.stats or {}
            return {
                "cycles": int(s.get("cycles", 0) or 0),
                "executed_last_cycle": bool((s.get("last_execute") or {}).get("executed", False)),
            }
        except Exception:
            return {}

    # ---- Config accessors for hot-apply ----
    def get_config(self) -> Dict[str, Any]:
        try:
            return {
                "interval_seconds": int(self.interval_seconds),
            }
        except Exception:
            return {"interval_seconds": int(self.interval_seconds or 1800)}

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if cfg is None:
                cfg = {}
            if "interval_seconds" in cfg:
                try:
                    self.interval_seconds = max(60, int(cfg["interval_seconds"]))
                except Exception:
                    pass
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_now(self, override_execute: Optional[bool] = None, override_dry_run: Optional[bool] = None) -> Dict[str, Any]:
        try:
            # _cycle now increments cycles itself; just pass through and mark manual
            result = self._cycle(override_execute=override_execute, override_dry_run=override_dry_run)
            try:
                self.stats["last_execute"] = {"executed": bool((result or {}).get("executed", False)), "manual": True}
                # Defensive bump in case cycle was locked by background thread
                if not result or (result.get("success") is False and result.get("error") == "cycle_locked"):
                    prev = int(self.stats.get("cycles", 0) or 0)
                    self.stats["cycles"] = prev + 1
                    self.stats["last_cycle"] = datetime.now().isoformat()
            except Exception:
                pass
            return result
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def suggest_rebalancing(
        self, 
        rebalance_percentage: float = 10.0, 
        strategy: str = "moderate", 
        dry_run: bool = True
    ) -> Dict[str, Any]:
        """Generate intelligent rebalancing suggestions based on recent performance.
        
        Args:
            rebalance_percentage: Percentage of portfolio to rebalance (e.g., 10.0 for 10%)
            strategy: Rebalancing strategy ('conservative', 'moderate', 'aggressive')
            dry_run: Whether to generate suggestions only (True) or execute (False)
            
        Returns:
            Dict containing rebalancing suggestions and analysis
        """
        try:
            rebalance_exec_logger.info(f"Generating rebalancing suggestions: {rebalance_percentage}% with {strategy} strategy")
            
            # Get strategy configuration
            config = self.strategy_configs.get(strategy, self.strategy_configs["moderate"])
            
            # Step 1: Get recent performance analysis
            performance_analysis = self._get_performance_analysis()
            if not performance_analysis.get("success"):
                return {"success": False, "error": "Failed to get performance analysis", "details": performance_analysis}
            
            # Step 2: Analyze rebalancing opportunities using performance data
            from agents.rebalance_agent import analyze_rebalancing_opportunities
            opportunities = analyze_rebalancing_opportunities(
                performance_data=performance_analysis,
                rebalancing_threshold=config["rebalancing_threshold"]
            )
            
            if not opportunities.get("success"):
                return {"success": False, "error": "Failed to analyze opportunities", "details": opportunities}
            
            # Step 3: Generate rebalancing plan with percentage constraint
            max_rebalance_amount = self._calculate_max_rebalance_amount(rebalance_percentage)
            
            from agents.rebalance_agent import generate_rebalancing_plan
            plan = generate_rebalancing_plan(
                opportunities=opportunities,
                max_rebalance_amount=max_rebalance_amount,
                preserve_cash_reserve=config["preserve_cash_reserve"]
            )
            
            if not plan.get("success"):
                return {"success": False, "error": "Failed to generate plan", "details": plan}
            
            # Step 4: Validate the plan
            from agents.rebalance_agent import validate_rebalancing_plan
            validation = validate_rebalancing_plan(plan)
            
            # Step 5: Execute if not dry_run and validation passes
            execution_result = None
            if not dry_run and validation.get("valid", False):
                from agents.rebalance_agent import execute_performance_based_rebalancing
                execution_result = execute_performance_based_rebalancing(
                    performance_analysis=performance_analysis,
                    dry_run=False,
                    rebalancing_threshold=config["rebalancing_threshold"],
                    max_rebalance_amount=max_rebalance_amount
                )
            
            return {
                "success": True,
                "strategy": strategy,
                "rebalance_percentage": rebalance_percentage,
                "max_rebalance_amount": max_rebalance_amount,
                "performance_analysis": performance_analysis,
                "opportunities": opportunities,
                "plan": plan,
                "validation": validation,
                "execution_result": execution_result,
                "dry_run": dry_run,
                "recommendations": self._generate_recommendations(plan, validation, strategy)
            }
            
        except Exception as e:
            rebalance_exec_logger.error(f"Error in suggest_rebalancing: {e}")
            return {"success": False, "error": str(e)}
    
    def _get_performance_analysis(self) -> Dict[str, Any]:
        """Get recent performance analysis using fresh OHLC data."""
        try:
            # Use returns analysis to get performance data with fresh OHLC
            from tools.tools_returns_quick import quick_returns_summary
            
            # Get current portfolio to identify staked subnets
            from tools.tools_stake_enhanced import get_portfolio_status
            portfolio = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            
            # Extract staked netuid list
            stakes = portfolio.get("data", {}).get("stakes", {})
            staked_netuids = [int(netuid) for netuid in stakes.keys()]
            
            if not staked_netuids:
                return {"success": False, "error": "No staked subnets found"}
            
            # Get performance analysis using fresh OHLC data
            returns_analysis = quick_returns_summary.invoke({
                "netuids": staked_netuids,
                "timeframe": "24h",
                "res_hint": "1h", 
                "mode": "all",
                "top_n": len(staked_netuids),
                "use_live_price_latest": True
            }) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(
                netuids=staked_netuids,
                timeframe="24h",
                res_hint="1h",
                mode="all",
                top_n=len(staked_netuids),
                use_live_price_latest=True
            )
            
            if not returns_analysis.get("success"):
                return {"success": False, "error": "Failed to get returns analysis", "details": returns_analysis}
            
            # Convert returns data to performance analysis format
            rows = returns_analysis.get("summary", {}).get("rows", [])
            subnet_performance = {}
            
            for row in rows:
                netuid = row.get("netuid")
                return_pct = row.get("return_pct", 0)
                
                # Convert return percentage to performance score
                # Positive returns = good performance, negative = poor performance
                performance_score = return_pct / 100.0  # Convert percentage to decimal
                
                subnet_performance[str(netuid)] = {
                    "performance_score": performance_score,
                    "return_pct": return_pct,
                    "rows_used": row.get("rows_used", 0),
                    "volatility": row.get("stdev_pct", 0)
                }
            
            # Generate insights based on performance data
            insights = self._generate_performance_insights(subnet_performance, staked_netuids)
            
            analysis = {
                "success": True,
                "subnet_performance": subnet_performance,
                "insights": insights,
                "data_source": "fresh_ohlc",
                "timeframe": "24h",
                "analyzed_subnets": len(subnet_performance)
            }
            
            self.stats["last_performance_analysis"] = datetime.now().isoformat()
            return analysis
            
        except Exception as e:
            rebalance_exec_logger.error(f"Error getting performance analysis: {e}")
            return {"success": False, "error": str(e)}
    
    def _generate_performance_insights(self, subnet_performance: Dict[str, Any], staked_netuids: List[int]) -> Dict[str, Any]:
        """Generate performance insights from subnet data."""
        try:
            performances = [data["performance_score"] for data in subnet_performance.values()]
            
            if not performances:
                return {"message": "No performance data available"}
            
            avg_performance = sum(performances) / len(performances)
            best_performer = max(subnet_performance.items(), key=lambda x: x[1]["performance_score"])
            worst_performer = min(subnet_performance.items(), key=lambda x: x[1]["performance_score"])
            
            # Count performers
            positive_performers = len([p for p in performances if p > 0])
            negative_performers = len([p for p in performances if p < 0])
            
            return {
                "average_performance": avg_performance,
                "best_performer": {
                    "netuid": int(best_performer[0]),
                    "performance_score": best_performer[1]["performance_score"],
                    "return_pct": best_performer[1]["return_pct"]
                },
                "worst_performer": {
                    "netuid": int(worst_performer[0]),
                    "performance_score": worst_performer[1]["performance_score"],
                    "return_pct": worst_performer[1]["return_pct"]
                },
                "positive_performers": positive_performers,
                "negative_performers": negative_performers,
                "total_analyzed": len(performances)
            }
            
        except Exception as e:
            rebalance_exec_logger.error(f"Error generating insights: {e}")
            return {"error": str(e)}
    
    def _calculate_max_rebalance_amount(self, percentage: float) -> float:
        """Calculate maximum rebalance amount based on percentage of portfolio."""
        try:
            from tools.tools_stake_enhanced import get_portfolio_status
            portfolio = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            
            total_staked = portfolio.get("data", {}).get("total_staked_tao", 0)
            max_amount = total_staked * (percentage / 100.0)
            
            rebalance_exec_logger.info(f"Portfolio size: {total_staked} TAO, max rebalance: {max_amount} TAO ({percentage}%)")
            return max_amount
            
        except Exception as e:
            rebalance_exec_logger.error(f"Error calculating max rebalance amount: {e}")
            return 1.0  # Fallback to 1 TAO
    
    def _generate_recommendations(self, plan: Dict[str, Any], validation: Dict[str, Any], strategy: str) -> List[str]:
        """Generate human-readable recommendations based on the rebalancing plan."""
        recommendations = []
        
        try:
            if not plan.get("rebalancing_needed"):
                recommendations.append("✅ Your portfolio is well-balanced. No rebalancing needed at this time.")
                return recommendations
            
            actions = plan.get("actions", [])
            risk_level = validation.get("risk_assessment", {}).get("risk_level", "unknown")
            
            # Risk assessment
            if risk_level == "high":
                recommendations.append("⚠️ High-risk rebalancing detected. Consider reducing the rebalance amount.")
            elif risk_level == "medium":
                recommendations.append("⚡ Moderate-risk rebalancing. Review actions carefully before proceeding.")
            else:
                recommendations.append("✅ Low-risk rebalancing. Safe to proceed.")
            
            # Action summary
            unstake_actions = [a for a in actions if a["action"] == "unstake"]
            stake_actions = [a for a in actions if a["action"] == "stake"]
            
            if unstake_actions:
                total_unstake = sum(a["amount"] for a in unstake_actions)
                recommendations.append(f"📉 Reduce positions: {len(unstake_actions)} subnets, {total_unstake:.3f} TAO total")
                
                # Highlight top unstake
                top_unstake = max(unstake_actions, key=lambda x: x["amount"])
                recommendations.append(f"   └─ Largest reduction: Subnet {top_unstake['subnet_id']} (-{top_unstake['amount']:.3f} TAO) - {top_unstake['reason']}")
            
            if stake_actions:
                total_stake = sum(a["amount"] for a in stake_actions)
                recommendations.append(f"📈 Increase positions: {len(stake_actions)} subnets, {total_stake:.3f} TAO total")
                
                # Highlight top stake
                top_stake = max(stake_actions, key=lambda x: x["amount"])
                recommendations.append(f"   └─ Largest increase: Subnet {top_stake['subnet_id']} (+{top_stake['amount']:.3f} TAO) - {top_stake['reason']}")
            
            # Strategy note
            recommendations.append(f"🎯 Strategy: {strategy.title()} - optimized for recent performance trends")
            
        except Exception as e:
            recommendations.append(f"⚠️ Error generating recommendations: {e}")
        
        return recommendations

    def _loop(self) -> None:
        # small delay to allow server start ordering
        time.sleep(2.0)
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                rebalance_exec_logger.exception("RebalanceExecutionService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _load_rules(self) -> Dict[str, Any]:
        from tools.tools_database import list_rebalance_rules
        try:
            ret = list_rebalance_rules.invoke({}) if hasattr(list_rebalance_rules, 'invoke') else list_rebalance_rules()
            if isinstance(ret, dict) and ret.get("rules"):
                return ret["rules"][0]
        except Exception:
            pass
        # Defaults (env-driven fallbacks)
        return {
            "drift_threshold_pct": float(os.getenv("REBALANCE_DRIFT_THRESHOLD_PCT", 5.0) or 5.0),
            "min_trade_tao": float(os.getenv("REBALANCE_MIN_TRADE_TAO", 0.05) or 0.05),
            "execute_auto": os.getenv("REBALANCE_EXECUTE_AUTO", "0") in ("1", "true", "True"),
            "dry_run": os.getenv("REBALANCE_DRY_RUN", "1") in ("1", "true", "True"),
        }

    def _cycle(self, override_execute: Optional[bool] = None, override_dry_run: Optional[bool] = None) -> Dict[str, Any]:
        if not self._lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        exec_result: Optional[Dict[str, Any]] = None
        try:
            # 1) Compute current drift status
            from agents.rebalance_agent import rebalance_status as _status, rebalance_now as _now
            status = _status.invoke({}) if hasattr(_status, 'invoke') else _status()
            if not status or not bool(status.get("success", False)):
                self.stats["last_status"] = status
                return {"success": False, "error": "status_failed", "status": status}

            self.stats["last_status"] = status
            rules = self._load_rules()
            execute_auto = bool(rules.get("execute_auto", False)) if override_execute is None else bool(override_execute)
            dry_run = bool(rules.get("dry_run", True)) if override_dry_run is None else bool(override_dry_run)
            threshold = float(rules.get("drift_threshold_pct", 5.0))

            drifts = [d for d in (status.get("drifts") or []) if float(d.get("drift_pct", 0.0)) >= threshold]
            needs = bool(drifts)

            payload: Dict[str, Any] = {
                "success": True,
                "evaluated": len(status.get("drifts") or []),
                "exceeds_threshold": len(drifts),
                "needs_rebalance": needs,
                "rules": rules,
                "executed": False,
                "dry_run": dry_run,
            }

            # 2) Execute if configured and needed
            if needs and execute_auto:
                rebalance_exec_logger.info(
                    f"Auto-executing rebalance (dry_run={dry_run}) for {len(drifts)} drift(s) ≥ {threshold:.2f}%"
                )
                try:
                    exec_result = _now.invoke({"dry_run": dry_run}) if hasattr(_now, 'invoke') else _now(dry_run=dry_run)
                    payload["executed"] = True
                    payload["execute_result"] = exec_result
                except Exception as e:
                    payload["executed"] = False
                    payload["execute_error"] = str(e)

            # 3) Return summary (stats updated in finally)
            return payload
        finally:
            try:
                # Always record a cycle and timestamps, even on failures
                prev = int(self.stats.get("cycles", 0) or 0)
                self.stats["cycles"] = prev + 1
                self.stats["last_cycle"] = datetime.now().isoformat()
                if exec_result is not None:
                    self.stats["last_execute"] = exec_result
                elif "last_execute" not in self.stats:
                    self.stats["last_execute"] = {"executed": False}
                self._lock.release()
            except Exception:
                pass
