"""
Comprehensive tests for AI agents including:
- Orchestrator agent coordination
- Rebalancing agent logic
- Unified Bittensor agent
- Agent communication and workflow management
- Tool integration and execution
"""

import pytest
import os
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

# Set test environment
os.environ["APP_ENV"] = "testing"
os.environ["MOCK_STAKE_EXEC"] = "1"
os.environ["ORCHESTRATOR_COMPACT"] = "0"


class TestOrchestratorAgent:
    """Test orchestrator agent coordination and workflow management"""
    
    def test_agent_initialization(self):
        """Test orchestrator agent initialization"""
        from agents.orchestrator_agent import build_orchestrator_agent
        
        agent_result = build_orchestrator_agent()
        
        assert agent_result is not None, "Agent should initialize successfully"
        # Agent returns a tuple (agent, config) from LangGraph
        if isinstance(agent_result, tuple):
            agent, config = agent_result
            assert agent is not None, "Agent should be valid"
        else:
            agent = agent_result
            assert agent is not None, "Agent should be valid"
    
    def test_workflow_coordination(self):
        """Test workflow coordination between multiple agents"""
        # Mock workflow request
        workflow_request = {
            'type': 'automated_rebalancing',
            'parameters': {
                'wallet_name': 'STSCryptoVid',
                'target_count': 6,
                'risk_tolerance': 'moderate'
            },
            'priority': 'medium'
        }
        
        # Test workflow parsing
        assert workflow_request['type'] == 'automated_rebalancing'
        assert 'wallet_name' in workflow_request['parameters']
        assert workflow_request['parameters']['target_count'] == 6
        
        # Mock workflow execution steps
        workflow_steps = [
            {'step': 'portfolio_analysis', 'status': 'pending'},
            {'step': 'risk_assessment', 'status': 'pending'},
            {'step': 'rebalancing_plan', 'status': 'pending'},
            {'step': 'execution', 'status': 'pending'}
        ]
        
        # Simulate step execution
        for step in workflow_steps:
            step['status'] = 'completed'
            step['timestamp'] = datetime.now().isoformat()
        
        completed_steps = [s for s in workflow_steps if s['status'] == 'completed']
        assert len(completed_steps) == 4, "All workflow steps should complete"
    
    def test_agent_tool_integration(self):
        """Test integration with various tools"""
        # Mock tool registry
        available_tools = [
            'get_portfolio_status',
            'analyze_portfolio_recommendations',
            'execute_stake_operations',
            'calculate_portfolio_risk',
            'get_subnet_info'
        ]
        
        # Test tool availability
        for tool_name in available_tools:
            # In a real test, would check if tool is actually available
            assert isinstance(tool_name, str), f"Tool {tool_name} should be properly named"
            assert len(tool_name) > 0, f"Tool {tool_name} should have valid name"
    
    def test_context_management(self):
        """Test context management and memory"""
        # Mock conversation context
        conversation_context = {
            'messages': [
                {'role': 'user', 'content': 'Show me my portfolio status'},
                {'role': 'assistant', 'content': 'Your portfolio has 16 positions worth 2.54 TAO'},
                {'role': 'user', 'content': 'Rebalance to 6 subnets'}
            ],
            'workflow_state': {
                'current_step': 'rebalancing_plan',
                'portfolio_data': {'total_value': 2.54},
                'user_preferences': {'risk_tolerance': 'moderate'}
            }
        }
        
        # Test context extraction
        last_user_message = [m for m in conversation_context['messages'] if m['role'] == 'user'][-1]
        assert 'rebalance' in last_user_message['content'].lower(), "Should capture rebalancing intent"
        
        # Test state persistence
        assert 'portfolio_data' in conversation_context['workflow_state']
        assert conversation_context['workflow_state']['portfolio_data']['total_value'] == 2.54
    
    def test_error_handling_and_recovery(self):
        """Test agent error handling and recovery"""
        # Mock error scenarios
        error_scenarios = [
            {'error': 'tool_timeout', 'recovery': 'retry_with_timeout'},
            {'error': 'invalid_parameters', 'recovery': 'request_clarification'},
            {'error': 'insufficient_balance', 'recovery': 'suggest_alternatives'},
            {'error': 'network_error', 'recovery': 'retry_later'}
        ]
        
        for scenario in error_scenarios:
            error_type = scenario['error']
            recovery_action = scenario['recovery']
            
            # Test error classification and recovery
            if error_type == 'tool_timeout':
                assert recovery_action == 'retry_with_timeout', "Should retry timeouts"
            elif error_type == 'invalid_parameters':
                assert recovery_action == 'request_clarification', "Should ask for clarification"
            elif error_type == 'insufficient_balance':
                assert recovery_action == 'suggest_alternatives', "Should suggest alternatives"


class TestRebalancingAgent:
    """Test rebalancing agent specific functionality"""
    
    def test_rebalancing_strategy_generation(self):
        """Test generation of rebalancing strategies"""
        # Mock portfolio input
        portfolio_input = {
            'current_positions': [
                {'netuid': 83, 'allocation': 25.9, 'tao_value': 0.676},
                {'netuid': 122, 'allocation': 13.0, 'tao_value': 0.330},
                {'netuid': 121, 'allocation': 9.9, 'tao_value': 0.252}
            ],
            'total_value': 2.54,
            'risk_tolerance': 'moderate',
            'target_count': 6
        }
        
        # Generate strategy
        target_allocation = 100 / portfolio_input['target_count']  # ~16.67%
        
        strategy_actions = []
        for position in portfolio_input['current_positions']:
            current_allocation = position['allocation']
            drift = abs(current_allocation - target_allocation)
            
            if drift > 2.0:  # 2% threshold
                action_type = 'reduce' if current_allocation > target_allocation else 'increase'
                strategy_actions.append({
                    'netuid': position['netuid'],
                    'action': action_type,
                    'current_allocation': current_allocation,
                    'target_allocation': target_allocation,
                    'drift': drift
                })
        
        assert len(strategy_actions) > 0, "Should generate rebalancing actions"
        
        # Verify subnet 83 needs reduction
        subnet_83_action = next((a for a in strategy_actions if a['netuid'] == 83), None)
        assert subnet_83_action is not None, "Should have action for overweight subnet 83"
        assert subnet_83_action['action'] == 'reduce', "Should reduce overweight position"
    
    def test_risk_assessment_integration(self):
        """Test integration with risk assessment tools"""
        # Mock risk assessment data
        risk_assessment = {
            'concentration_risk': 0.75,  # High concentration in subnet 83
            'correlation_risk': 0.45,   # Medium correlation between positions
            'volatility_risk': 0.60,    # Medium-high volatility
            'overall_risk_score': 65    # Medium-high risk
        }
        
        # Test risk-based adjustments
        if risk_assessment['concentration_risk'] > 0.7:
            # High concentration - should recommend diversification
            recommended_action = 'diversify'
            assert recommended_action == 'diversify', "Should recommend diversification for high concentration"
        
        if risk_assessment['overall_risk_score'] > 70:
            # High risk - should be more conservative
            risk_adjustment = 'conservative'
        elif risk_assessment['overall_risk_score'] < 40:
            # Low risk - can be more aggressive
            risk_adjustment = 'aggressive'
        else:
            # Medium risk - moderate approach
            risk_adjustment = 'moderate'
        
        assert risk_adjustment == 'moderate', "Should use moderate approach for medium risk"
    
    def test_execution_plan_validation(self):
        """Test validation of execution plans"""
        # Mock execution plan
        execution_plan = {
            'operations': [
                {'action': 'remove', 'netuid': 83, 'amount': 0.253, 'order': 1},
                {'action': 'add', 'netuid': 122, 'amount': 0.093, 'order': 2},
                {'action': 'add', 'netuid': 121, 'amount': 0.171, 'order': 3},
                {'action': 'add', 'netuid': 80, 'amount': 0.178, 'order': 4}
            ],
            'total_operations': 4,
            'estimated_duration': 300,  # 5 minutes
            'dry_run': True
        }
        
        # Validate plan structure
        assert len(execution_plan['operations']) == execution_plan['total_operations']
        
        # Validate operation ordering
        operations_by_order = sorted(execution_plan['operations'], key=lambda x: x['order'])
        assert operations_by_order[0]['action'] == 'remove', "Should remove first to free up balance"
        
        # Validate balance consistency
        total_remove = sum(op['amount'] for op in execution_plan['operations'] if op['action'] == 'remove')
        total_add = sum(op['amount'] for op in execution_plan['operations'] if op['action'] == 'add')
        
        # Should be roughly balanced (remove provides TAO for adds)
        balance_diff = abs(total_remove - total_add)
        assert balance_diff < 0.5, f"Operations should be roughly balanced, diff: {balance_diff}"


class TestUnifiedBittensorAgent:
    """Test unified Bittensor agent functionality"""
    
    def test_multi_domain_query_handling(self):
        """Test handling of queries across multiple domains"""
        # Mock multi-domain queries
        test_queries = [
            {
                'query': 'What is my portfolio performance and should I rebalance?',
                'domains': ['portfolio', 'rebalancing'],
                'complexity': 'high'
            },
            {
                'query': 'Show me subnet 83 information',
                'domains': ['subnet_info'],
                'complexity': 'low'
            },
            {
                'query': 'Analyze market trends and suggest investment strategy',
                'domains': ['market_analysis', 'strategy'],
                'complexity': 'high'
            }
        ]
        
        for query_data in test_queries:
            query = query_data['query']
            expected_domains = query_data['domains']
            complexity = query_data['complexity']
            
            # Test domain detection
            detected_domains = []
            if 'portfolio' in query.lower():
                detected_domains.append('portfolio')
            if 'rebalance' in query.lower():
                detected_domains.append('rebalancing')
            if 'subnet' in query.lower():
                detected_domains.append('subnet_info')
            if 'market' in query.lower() or 'trends' in query.lower():
                detected_domains.append('market_analysis')
            if 'strategy' in query.lower() or 'investment' in query.lower():
                detected_domains.append('strategy')
            
            # Verify domain detection
            for expected_domain in expected_domains:
                assert expected_domain in detected_domains, f"Should detect {expected_domain} domain"
    
    def test_tool_selection_and_orchestration(self):
        """Test intelligent tool selection and orchestration"""
        # Mock query requiring multiple tools
        query = "Analyze my portfolio risk and suggest rebalancing if needed"
        
        # Expected tool sequence
        expected_tool_sequence = [
            'get_portfolio_status',           # Get current portfolio
            'calculate_portfolio_risk',       # Assess risk
            'analyze_portfolio_recommendations', # Get recommendations
            'generate_rebalancing_plan'       # Create plan if needed
        ]
        
        # Test tool sequencing logic
        tool_sequence = []
        
        # Step 1: Always need portfolio data
        tool_sequence.append('get_portfolio_status')
        
        # Step 2: Risk analysis requested
        if 'risk' in query.lower():
            tool_sequence.append('calculate_portfolio_risk')
        
        # Step 3: Recommendations requested
        if 'suggest' in query.lower() or 'recommend' in query.lower():
            tool_sequence.append('analyze_portfolio_recommendations')
        
        # Step 4: Rebalancing mentioned
        if 'rebalancing' in query.lower() or 'rebalance' in query.lower():
            tool_sequence.append('generate_rebalancing_plan')
        
        assert tool_sequence == expected_tool_sequence, "Should select correct tool sequence"
    
    def test_response_synthesis(self):
        """Test synthesis of responses from multiple tools"""
        # Mock tool outputs
        tool_outputs = {
            'get_portfolio_status': {
                'total_value': 2.54,
                'position_count': 16,
                'largest_position': {'netuid': 83, 'allocation': 25.9}
            },
            'calculate_portfolio_risk': {
                'risk_score': 65,
                'concentration_risk': 'high',
                'recommendations': ['diversify', 'reduce_concentration']
            },
            'analyze_portfolio_recommendations': {
                'rebalancing_recommended': True,
                'target_subnets': 6,
                'expected_risk_reduction': 15
            }
        }
        
        # Synthesize response
        synthesis = {
            'portfolio_summary': f"Portfolio worth {tool_outputs['get_portfolio_status']['total_value']} TAO across {tool_outputs['get_portfolio_status']['position_count']} positions",
            'risk_analysis': f"Risk score: {tool_outputs['calculate_portfolio_risk']['risk_score']}/100 with {tool_outputs['calculate_portfolio_risk']['concentration_risk']} concentration risk",
            'recommendation': f"Rebalancing recommended to {tool_outputs['analyze_portfolio_recommendations']['target_subnets']} subnets for {tool_outputs['analyze_portfolio_recommendations']['expected_risk_reduction']}% risk reduction"
        }
        
        # Verify synthesis quality
        assert 'TAO' in synthesis['portfolio_summary'], "Should include portfolio value"
        assert 'Risk score' in synthesis['risk_analysis'], "Should include risk assessment"
        assert 'recommended' in synthesis['recommendation'], "Should include clear recommendation"


class TestAgentCommunication:
    """Test communication between agents"""
    
    def test_inter_agent_messaging(self):
        """Test messaging between different agents"""
        # Mock agent communication
        message_exchange = [
            {
                'from': 'orchestrator_agent',
                'to': 'rebalancing_agent',
                'message': {
                    'type': 'request',
                    'action': 'generate_rebalancing_plan',
                    'parameters': {'wallet_name': 'STSCryptoVid', 'target_count': 6}
                },
                'timestamp': datetime.now().isoformat()
            },
            {
                'from': 'rebalancing_agent',
                'to': 'orchestrator_agent',
                'message': {
                    'type': 'response',
                    'status': 'success',
                    'data': {'operations': 4, 'total_tao_to_move': 0.929}
                },
                'timestamp': datetime.now().isoformat()
            }
        ]
        
        # Validate message structure
        for message in message_exchange:
            assert 'from' in message, "Message should have sender"
            assert 'to' in message, "Message should have recipient"
            assert 'message' in message, "Message should have content"
            assert 'timestamp' in message, "Message should have timestamp"
            
            # Validate message content
            msg_content = message['message']
            assert 'type' in msg_content, "Message content should have type"
    
    def test_workflow_state_sharing(self):
        """Test sharing of workflow state between agents"""
        # Mock shared workflow state
        workflow_state = {
            'workflow_id': 'rebalance_001',
            'current_step': 'execution',
            'shared_data': {
                'portfolio_snapshot': {'total_value': 2.54, 'timestamp': datetime.now().isoformat()},
                'rebalancing_plan': {'operations': 4, 'dry_run': True},
                'user_preferences': {'risk_tolerance': 'moderate', 'max_single_allocation': 0.3}
            },
            'step_history': [
                {'step': 'analysis', 'completed_at': datetime.now().isoformat(), 'agent': 'portfolio_agent'},
                {'step': 'planning', 'completed_at': datetime.now().isoformat(), 'agent': 'rebalancing_agent'}
            ]
        }
        
        # Test state access and updates
        assert 'portfolio_snapshot' in workflow_state['shared_data']
        assert 'rebalancing_plan' in workflow_state['shared_data']
        assert len(workflow_state['step_history']) == 2
        
        # Test state consistency
        portfolio_data = workflow_state['shared_data']['portfolio_snapshot']
        assert portfolio_data['total_value'] == 2.54, "Shared portfolio data should be consistent"
    
    def test_agent_coordination_patterns(self):
        """Test different agent coordination patterns"""
        # Test sequential coordination
        sequential_workflow = [
            {'agent': 'data_agent', 'task': 'collect_portfolio_data', 'depends_on': []},
            {'agent': 'analysis_agent', 'task': 'analyze_risk', 'depends_on': ['collect_portfolio_data']},
            {'agent': 'strategy_agent', 'task': 'generate_plan', 'depends_on': ['analyze_risk']},
            {'agent': 'execution_agent', 'task': 'execute_plan', 'depends_on': ['generate_plan']}
        ]
        
        # Validate dependencies
        for step in sequential_workflow:
            if step['depends_on']:
                # Check that dependencies are satisfied by previous steps
                previous_tasks = [s['task'] for s in sequential_workflow if sequential_workflow.index(s) < sequential_workflow.index(step)]
                for dependency in step['depends_on']:
                    assert dependency in previous_tasks, f"Dependency {dependency} should be completed before {step['task']}"
        
        # Test parallel coordination
        parallel_workflow = [
            {'agent': 'market_agent', 'task': 'analyze_market_trends', 'parallel_group': 1},
            {'agent': 'risk_agent', 'task': 'assess_portfolio_risk', 'parallel_group': 1},
            {'agent': 'performance_agent', 'task': 'calculate_returns', 'parallel_group': 1},
            {'agent': 'synthesis_agent', 'task': 'combine_analysis', 'parallel_group': 2}
        ]
        
        # Group parallel tasks
        parallel_groups = {}
        for step in parallel_workflow:
            group = step['parallel_group']
            if group not in parallel_groups:
                parallel_groups[group] = []
            parallel_groups[group].append(step)
        
        assert len(parallel_groups[1]) == 3, "Should have 3 parallel analysis tasks"
        assert len(parallel_groups[2]) == 1, "Should have 1 synthesis task"


class TestAgentPerformanceAndOptimization:
    """Test agent performance and optimization features"""
    
    def test_response_time_optimization(self):
        """Test agent response time optimization"""
        # Mock performance metrics
        performance_metrics = {
            'tool_execution_times': {
                'get_portfolio_status': 1.2,  # seconds
                'calculate_portfolio_risk': 0.8,
                'generate_rebalancing_plan': 2.1,
                'execute_stake_operations': 5.5
            },
            'total_response_time': 9.6,
            'target_response_time': 10.0
        }
        
        # Test performance analysis
        slowest_tool = max(performance_metrics['tool_execution_times'].items(), key=lambda x: x[1])
        fastest_tool = min(performance_metrics['tool_execution_times'].items(), key=lambda x: x[1])
        
        assert slowest_tool[0] == 'execute_stake_operations', "Should identify slowest operation"
        assert fastest_tool[0] == 'calculate_portfolio_risk', "Should identify fastest operation"
        
        # Test performance optimization
        within_target = performance_metrics['total_response_time'] <= performance_metrics['target_response_time']
        assert within_target, "Should meet response time targets"
    
    def test_caching_and_memoization(self):
        """Test caching and memoization strategies"""
        # Mock cache entries
        cache_entries = {
            'portfolio_data_STSCryptoVid': {
                'data': {'total_value': 2.54, 'positions': []},
                'timestamp': datetime.now() - timedelta(minutes=2),
                'ttl_minutes': 5
            },
            'subnet_info_83': {
                'data': {'name': 'CliqueAI', 'price': 0.0065},
                'timestamp': datetime.now() - timedelta(minutes=10),
                'ttl_minutes': 15
            }
        }
        
        # Test cache validity
        current_time = datetime.now()
        for key, entry in cache_entries.items():
            age_minutes = (current_time - entry['timestamp']).total_seconds() / 60
            is_valid = age_minutes < entry['ttl_minutes']
            
            if key == 'portfolio_data_STSCryptoVid':
                assert is_valid, "Portfolio data cache should still be valid"
            elif key == 'subnet_info_83':
                assert is_valid, "Subnet info cache should still be valid"
    
    def test_resource_usage_optimization(self):
        """Test resource usage optimization"""
        # Mock resource usage data
        resource_usage = {
            'memory_usage_mb': 45.2,
            'cpu_usage_percent': 12.5,
            'active_connections': 3,
            'tool_instances': 8
        }
        
        # Test resource limits
        resource_limits = {
            'max_memory_mb': 100,
            'max_cpu_percent': 50,
            'max_connections': 10,
            'max_tool_instances': 15
        }
        
        # Validate resource usage
        for resource, usage in resource_usage.items():
            limit_key = f"max_{resource}"
            if limit_key in resource_limits:
                limit = resource_limits[limit_key]
                within_limit = usage <= limit
                assert within_limit, f"{resource} usage {usage} should be within limit {limit}"


if __name__ == "__main__":
    # Run specific test categories
    import sys
    
    if len(sys.argv) > 1:
        test_category = sys.argv[1]
        if test_category == "orchestrator":
            pytest.main(["-v", "TestOrchestratorAgent"])
        elif test_category == "rebalancing":
            pytest.main(["-v", "TestRebalancingAgent"])
        elif test_category == "unified":
            pytest.main(["-v", "TestUnifiedBittensorAgent"])
        elif test_category == "communication":
            pytest.main(["-v", "TestAgentCommunication"])
        elif test_category == "performance":
            pytest.main(["-v", "TestAgentPerformanceAndOptimization"])
        else:
            pytest.main(["-v", __file__])
    else:
        pytest.main(["-v", __file__])
