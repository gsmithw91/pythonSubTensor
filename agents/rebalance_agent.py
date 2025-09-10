"""
Rebalance Agent – intelligent portfolio rebalancing based on performance analysis and market conditions.

Provides comprehensive rebalancing tools:
- rebalance_status: compute drift vs targets and report summary
- rebalance_now: execute auto_rebalance_portfolio (dry_run by default)
- analyze_rebalancing_opportunities: identify rebalancing opportunities from performance data
- generate_rebalancing_plan: create detailed rebalancing plan based on analysis
- execute_performance_based_rebalancing: rebalance based on performance analysis results
- validate_rebalancing_plan: validate feasibility and risk of rebalancing actions
"""

from __future__ import annotations

from typing import Dict, Any, Optional, List

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(f):
        return f

from config.logging_config import get_logger
rebalance_logger = get_logger("rebalance_agent", extra={"service":"rebalance"})


def _load_targets(wallet_name: Optional[str] = None, snapshot_id: Optional[str] = None) -> Dict[int, float]:
    from tools.tools_database import list_rebalance_targets
    # Default wallet name from env/config if not provided
    try:
        if not wallet_name:
            from config.config import get_default_wallet_name
            wallet_name = get_default_wallet_name()
    except Exception:
        pass
    # If snapshot_id not provided, respect global alert setting (profit_targets_snapshot_id)
    try:
        if snapshot_id is None:
            from tools.tools_database import get_alert_settings
            sret = get_alert_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(get_alert_settings, 'invoke') else get_alert_settings(keys=["profit_targets_snapshot_id"])
            snapshot_id = (sret.get("settings") or {}).get("profit_targets_snapshot_id")
    except Exception:
        pass
    payload = {}
    if wallet_name:
        payload["wallet_name"] = wallet_name
    if snapshot_id is not None:
        payload["snapshot_id"] = snapshot_id
    ret = list_rebalance_targets.invoke(payload) if hasattr(list_rebalance_targets, 'invoke') else list_rebalance_targets(**payload)
    targets: Dict[int,float] = {}
    for t in (ret.get("targets") or []):
        try:
            targets[int(t.get("netuid"))] = float(t.get("target_pct"))
        except Exception:
            continue
    return targets


def _portfolio_allocation() -> Dict[int, float]:
    from tools.tools_stake_enhanced import get_portfolio_status
    res = get_portfolio_status.invoke({"include_performance": False, "include_risk_metrics": False}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status(include_performance=False, include_risk_metrics=False)
    alloc = ((res.get("data") or {}).get("portfolio") or {}).get("allocation", {}) if isinstance(res, dict) else {}
    out: Dict[int, float] = {}
    for k, v in (alloc or {}).items():
        try:
            out[int(k)] = float(v)
        except Exception:
            continue
    return out


@_lc_tool
def rebalance_status(snapshot_id: Optional[str] = None) -> Dict[str, Any]:
    """Report drift vs targets per netuid and summary statistics."""
    try:
        targets = _load_targets(snapshot_id=snapshot_id)
        alloc = _portfolio_allocation()
        drifts = []
        for n, target in targets.items():
            cur = float(alloc.get(n, 0.0))
            drifts.append({"netuid": n, "current_pct": cur, "target_pct": target, "drift_pct": abs(cur - target)})
        drifts = sorted(drifts, key=lambda x: x["drift_pct"], reverse=True)
        return {"success": True, "targets": targets, "alloc": alloc, "drifts": drifts, "max_drift": (drifts[0]["drift_pct"] if drifts else 0.0)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def rebalance_now(snapshot_id: Optional[str] = None, dry_run: bool = True) -> Dict[str, Any]:
    """Execute auto_rebalance_portfolio using stored targets (dry_run default)."""
    try:
        targets = _load_targets(snapshot_id=snapshot_id)
        if not targets:
            return {"success": False, "error": "no_targets"}
        from tools.tools_stake_enhanced import auto_rebalance_portfolio
        payload = {"target_allocations": targets, "dry_run": bool(dry_run)}
        ret = auto_rebalance_portfolio.invoke(payload) if hasattr(auto_rebalance_portfolio, 'invoke') else auto_rebalance_portfolio(**payload)
        return ret if isinstance(ret, dict) else {"success": True, "result": ret}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def analyze_rebalancing_opportunities(
    performance_data: Dict[str, Any],
    current_portfolio: Optional[Dict[str, Any]] = None,
    rebalancing_threshold: float = 0.05,
    risk_tolerance: str = "moderate"
) -> Dict[str, Any]:
    """Analyze performance data to identify rebalancing opportunities.
    
    Args:
        performance_data: Performance analysis results from analysis_agent
        current_portfolio: Current portfolio status (fetched if not provided)
        rebalancing_threshold: Minimum performance difference to trigger rebalancing
        risk_tolerance: Risk tolerance for rebalancing decisions
        
    Returns:
        Dict containing rebalancing opportunities and recommendations
    """
    try:
        rebalance_logger.info("Analyzing rebalancing opportunities from performance data")
        
        # Get current portfolio if not provided
        if not current_portfolio:
            from tools.tools_stake_enhanced import get_portfolio_status
            portfolio_result = get_portfolio_status.invoke({"include_performance": True}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status(include_performance=True)
            current_portfolio = portfolio_result.get("data", {})
        
        # Extract performance insights
        insights = performance_data.get("insights", {})
        subnet_performance = performance_data.get("subnet_performance", {})
        recommendations = performance_data.get("recommendations", [])
        
        # Identify underperforming and overperforming subnets
        current_stakes = current_portfolio.get("stakes", {})
        opportunities = []
        
        for subnet_id, stake_info in current_stakes.items():
            subnet_perf = subnet_performance.get(str(subnet_id), {})
            current_allocation = stake_info.get("allocation_percentage", 0)
            performance_score = subnet_perf.get("performance_score", 0)
            
            # Check if significant rebalancing opportunity exists
            if performance_score < -rebalancing_threshold:  # Underperforming
                opportunities.append({
                    "subnet_id": int(subnet_id),
                    "action": "reduce",
                    "current_allocation": current_allocation,
                    "performance_score": performance_score,
                    "reason": f"Underperforming by {abs(performance_score):.2%}",
                    "priority": "high" if performance_score < -0.1 else "medium"
                })
            elif performance_score > rebalancing_threshold:  # Overperforming
                opportunities.append({
                    "subnet_id": int(subnet_id),
                    "action": "increase",
                    "current_allocation": current_allocation,
                    "performance_score": performance_score,
                    "reason": f"Outperforming by {performance_score:.2%}",
                    "priority": "high" if performance_score > 0.1 else "medium"
                })
        
        # Sort by priority and performance impact
        opportunities.sort(key=lambda x: (x["priority"] == "high", abs(x["performance_score"])), reverse=True)
        
        return {
            "success": True,
            "opportunities": opportunities,
            "total_opportunities": len(opportunities),
            "high_priority_count": len([o for o in opportunities if o["priority"] == "high"]),
            "rebalancing_recommended": len(opportunities) > 0,
            "analysis_summary": {
                "underperforming_subnets": len([o for o in opportunities if o["action"] == "reduce"]),
                "overperforming_subnets": len([o for o in opportunities if o["action"] == "increase"]),
                "threshold_used": rebalancing_threshold
            }
        }
        
    except Exception as e:
        rebalance_logger.error(f"Error analyzing rebalancing opportunities: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def generate_rebalancing_plan(
    opportunities: Dict[str, Any],
    max_rebalance_amount: Optional[float] = None,
    preserve_cash_reserve: float = 0.1
) -> Dict[str, Any]:
    """Generate detailed rebalancing plan from identified opportunities.
    
    Args:
        opportunities: Rebalancing opportunities from analyze_rebalancing_opportunities
        max_rebalance_amount: Maximum TAO to rebalance (None for no limit)
        preserve_cash_reserve: Minimum cash reserve to maintain (10% default)
        
    Returns:
        Dict containing detailed rebalancing plan with specific actions
    """
    try:
        rebalance_logger.info("Generating detailed rebalancing plan")
        
        if not opportunities.get("rebalancing_recommended"):
            return {
                "success": True,
                "rebalancing_needed": False,
                "message": "No significant rebalancing opportunities identified"
            }
        
        # Get current portfolio for calculations
        from tools.tools_stake_enhanced import get_portfolio_status
        portfolio_result = get_portfolio_status.invoke({"include_performance": True}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status(include_performance=True)
        current_portfolio = portfolio_result.get("data", {})
        
        total_staked = current_portfolio.get("total_staked_tao", 0)
        available_balance = current_portfolio.get("available_balance_tao", 0)
        
        # Generate specific rebalancing actions
        rebalancing_actions = []
        total_to_unstake = 0
        total_to_stake = 0
        
        opps = opportunities.get("opportunities", [])
        
        # Process reduction opportunities first
        for opp in opps:
            if opp["action"] == "reduce" and opp["priority"] == "high":
                current_stake = current_portfolio.get("stakes", {}).get(str(opp["subnet_id"]), {}).get("stake_tao", 0)
                # Reduce by percentage based on performance score
                reduction_pct = min(0.5, abs(opp["performance_score"]) * 2)  # Max 50% reduction
                reduction_amount = current_stake * reduction_pct
                
                if reduction_amount > 0.01:  # Minimum meaningful reduction
                    rebalancing_actions.append({
                        "action": "unstake",
                        "subnet_id": opp["subnet_id"],
                        "amount": round(reduction_amount, 3),
                        "reason": opp["reason"],
                        "priority": opp["priority"]
                    })
                    total_to_unstake += reduction_amount
        
        # Process increase opportunities
        available_for_staking = available_balance + total_to_unstake - (total_staked * preserve_cash_reserve)
        
        for opp in opps:
            if opp["action"] == "increase" and available_for_staking > 0.01:
                # Allocate based on performance score and available funds
                allocation_pct = min(0.3, opp["performance_score"])  # Max 30% of available
                stake_amount = min(available_for_staking * allocation_pct, available_for_staking * 0.5)
                
                if stake_amount > 0.01:  # Minimum meaningful stake
                    rebalancing_actions.append({
                        "action": "stake",
                        "subnet_id": opp["subnet_id"],
                        "amount": round(stake_amount, 3),
                        "reason": opp["reason"],
                        "priority": opp["priority"]
                    })
                    total_to_stake += stake_amount
                    available_for_staking -= stake_amount
        
        # Apply max rebalance limit if specified
        if max_rebalance_amount and (total_to_unstake + total_to_stake) > max_rebalance_amount:
            scale_factor = max_rebalance_amount / (total_to_unstake + total_to_stake)
            for action in rebalancing_actions:
                action["amount"] = round(action["amount"] * scale_factor, 3)
        
        return {
            "success": True,
            "rebalancing_needed": len(rebalancing_actions) > 0,
            "actions": rebalancing_actions,
            "summary": {
                "total_actions": len(rebalancing_actions),
                "unstake_actions": len([a for a in rebalancing_actions if a["action"] == "unstake"]),
                "stake_actions": len([a for a in rebalancing_actions if a["action"] == "stake"]),
                "total_amount_to_move": round(sum(a["amount"] for a in rebalancing_actions), 3),
                "estimated_impact": "Optimizes portfolio based on recent performance analysis"
            },
            "risk_assessment": {
                "cash_reserve_maintained": preserve_cash_reserve,
                "max_single_action": max([a["amount"] for a in rebalancing_actions]) if rebalancing_actions else 0,
                "diversification_maintained": len(set(a["subnet_id"] for a in rebalancing_actions if a["action"] == "stake")) > 1
            }
        }
        
    except Exception as e:
        rebalance_logger.error(f"Error generating rebalancing plan: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def execute_performance_based_rebalancing(
    performance_analysis: Dict[str, Any],
    dry_run: bool = True,
    rebalancing_threshold: float = 0.05,
    max_rebalance_amount: Optional[float] = None
) -> Dict[str, Any]:
    """Execute complete performance-based rebalancing workflow.
    
    Args:
        performance_analysis: Performance analysis results from analysis_agent
        dry_run: Whether to execute in dry-run mode (default True)
        rebalancing_threshold: Minimum performance difference to trigger rebalancing
        max_rebalance_amount: Maximum TAO to rebalance
        
    Returns:
        Dict containing complete rebalancing execution results
    """
    try:
        rebalance_logger.info(f"Executing performance-based rebalancing (dry_run={dry_run})")
        
        # Step 1: Analyze opportunities
        opportunities = analyze_rebalancing_opportunities(
            performance_data=performance_analysis,
            rebalancing_threshold=rebalancing_threshold
        )
        
        if not opportunities.get("success"):
            return opportunities
        
        # Step 2: Generate rebalancing plan
        plan = generate_rebalancing_plan(
            opportunities=opportunities,
            max_rebalance_amount=max_rebalance_amount
        )
        
        if not plan.get("success") or not plan.get("rebalancing_needed"):
            return {
                "success": True,
                "rebalancing_executed": False,
                "message": "No rebalancing actions needed based on performance analysis",
                "opportunities": opportunities,
                "plan": plan
            }
        
        # Step 3: Execute rebalancing actions
        execution_results = []
        
        if not dry_run:
            from tools.tools_stake_enhanced import batch_stake_operations
            
            # Convert plan to batch operations format
            batch_operations = []
            for action in plan.get("actions", []):
                batch_operations.append({
                    "operation": action["action"],
                    "subnet_id": action["subnet_id"],
                    "amount": action["amount"],
                    "reason": action["reason"]
                })
            
            # Execute batch operations
            batch_result = batch_stake_operations.invoke({"operations": batch_operations}) if hasattr(batch_stake_operations, 'invoke') else batch_stake_operations(operations=batch_operations)
            execution_results.append(batch_result)
        
        return {
            "success": True,
            "rebalancing_executed": not dry_run,
            "dry_run": dry_run,
            "opportunities": opportunities,
            "plan": plan,
            "execution_results": execution_results,
            "summary": {
                "actions_planned": len(plan.get("actions", [])),
                "total_amount_moved": plan.get("summary", {}).get("total_amount_to_move", 0),
                "performance_threshold": rebalancing_threshold,
                "execution_mode": "dry_run" if dry_run else "live"
            }
        }
        
    except Exception as e:
        rebalance_logger.error(f"Error executing performance-based rebalancing: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def validate_rebalancing_plan(rebalancing_plan: Dict[str, Any]) -> Dict[str, Any]:
    """Validate feasibility and risk of a rebalancing plan.
    
    Args:
        rebalancing_plan: Rebalancing plan from generate_rebalancing_plan
        
    Returns:
        Dict containing validation results and risk assessment
    """
    try:
        rebalance_logger.info("Validating rebalancing plan")
        
        if not rebalancing_plan.get("rebalancing_needed"):
            return {
                "success": True,
                "valid": True,
                "message": "No rebalancing needed - plan is valid by default"
            }
        
        actions = rebalancing_plan.get("actions", [])
        validation_issues = []
        warnings = []
        
        # Get current portfolio for validation
        from tools.tools_stake_enhanced import get_portfolio_status
        portfolio_result = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
        current_portfolio = portfolio_result.get("data", {})
        
        available_balance = current_portfolio.get("available_balance_tao", 0)
        current_stakes = current_portfolio.get("stakes", {})
        
        total_stake_amount = sum(a["amount"] for a in actions if a["action"] == "stake")
        total_unstake_amount = sum(a["amount"] for a in actions if a["action"] == "unstake")
        
        # Validation checks
        if total_stake_amount > (available_balance + total_unstake_amount):
            validation_issues.append("Insufficient balance for planned stake operations")
        
        for action in actions:
            if action["action"] == "unstake":
                current_stake = current_stakes.get(str(action["subnet_id"]), {}).get("stake_tao", 0)
                if action["amount"] > current_stake:
                    validation_issues.append(f"Cannot unstake {action['amount']} TAO from subnet {action['subnet_id']} (only {current_stake} staked)")
                elif action["amount"] > current_stake * 0.8:
                    warnings.append(f"Large unstake planned for subnet {action['subnet_id']} ({action['amount']}/{current_stake} TAO)")
        
        # Risk assessment
        risk_level = "low"
        if total_stake_amount + total_unstake_amount > current_portfolio.get("total_staked_tao", 0) * 0.3:
            risk_level = "high"
            warnings.append("Large rebalancing operation (>30% of portfolio)")
        elif total_stake_amount + total_unstake_amount > current_portfolio.get("total_staked_tao", 0) * 0.1:
            risk_level = "medium"
        
        return {
            "success": True,
            "valid": len(validation_issues) == 0,
            "validation_issues": validation_issues,
            "warnings": warnings,
            "risk_assessment": {
                "risk_level": risk_level,
                "total_amount_to_move": round(total_stake_amount + total_unstake_amount, 3),
                "percentage_of_portfolio": round((total_stake_amount + total_unstake_amount) / max(current_portfolio.get("total_staked_tao", 1), 1) * 100, 1)
            },
            "recommendation": "Proceed with caution" if risk_level == "high" else "Safe to proceed" if len(validation_issues) == 0 else "Address validation issues before proceeding"
        }
        
    except Exception as e:
        rebalance_logger.error(f"Error validating rebalancing plan: {e}")
        return {"success": False, "error": str(e)}
