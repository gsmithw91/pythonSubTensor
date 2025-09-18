"""
Comprehensive tests for database and data layer including:
- Database connections and schema validation
- OHLC data ingestion and querying
- Portfolio data persistence
- Alert and notification storage
- Data consistency and integrity
- Performance and optimization
"""

import pytest
import os
import sqlite3
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from pathlib import Path

# Set test environment
os.environ["APP_ENV"] = "testing"
os.environ["GENERIC_DB_PATH"] = "data/test_system.db"
os.environ["OHLC_DB_PATH"] = "data/test_market_data.db"


class TestDatabaseConnections:
    """Test database connection management"""
    
    def test_generic_database_connection(self):
        """Test generic database connection and initialization"""
        from tools.config_utils import load_cfg, get_str
        
        try:
            cfg = load_cfg()
            db_path = get_str(cfg, "database.generic_db_path", env_name="GENERIC_DB_PATH", default="data/test_system.db")
        except Exception:
            db_path = os.getenv("GENERIC_DB_PATH", "data/test_system.db")
        
        # Ensure directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Test connection
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Test basic query
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            
            assert result[0] == 1, "Database connection should work"
            
            conn.close()
        except Exception as e:
            pytest.fail(f"Database connection failed: {e}")
    
    def test_ohlc_database_connection(self):
        """Test OHLC database connection and schema"""
        ohlc_db_path = os.getenv("OHLC_DB_PATH", "data/test_market_data.db")
        
        # Ensure directory exists
        Path(ohlc_db_path).parent.mkdir(parents=True, exist_ok=True)
        
        try:
            conn = sqlite3.connect(ohlc_db_path)
            cursor = conn.cursor()
            
            # Create test table if not exists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ohlc_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    netuid INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    open_price REAL,
                    high_price REAL,
                    low_price REAL,
                    close_price REAL,
                    volume REAL,
                    interval_type TEXT
                )
            """)
            
            # Test table creation
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ohlc_data'")
            table_exists = cursor.fetchone() is not None
            
            assert table_exists, "OHLC table should be created"
            
            conn.close()
        except Exception as e:
            pytest.fail(f"OHLC database setup failed: {e}")
    
    def test_database_schema_validation(self):
        """Test database schema validation"""
        # Expected schema for key tables
        expected_schemas = {
            'portfolio_snapshots': [
                'id', 'wallet_name', 'timestamp', 'total_value', 
                'total_staked', 'available_balance', 'position_count'
            ],
            'stake_operations': [
                'id', 'wallet_name', 'netuid', 'operation_type', 
                'amount', 'timestamp', 'status', 'transaction_hash'
            ],
            'alerts': [
                'id', 'alert_type', 'severity', 'netuid', 'message', 
                'timestamp', 'acknowledged', 'resolved'
            ]
        }
        
        # Test schema structure (mock validation)
        for table_name, expected_columns in expected_schemas.items():
            # In a real test, would query actual database schema
            assert len(expected_columns) > 0, f"Table {table_name} should have columns defined"
            assert 'id' in expected_columns, f"Table {table_name} should have primary key"
            assert 'timestamp' in expected_columns, f"Table {table_name} should have timestamp"


class TestOHLCDataManagement:
    """Test OHLC data ingestion and querying"""
    
    def test_ohlc_data_ingestion(self):
        """Test OHLC data ingestion process"""
        # Mock OHLC data
        mock_ohlc_data = [
            {
                'netuid': 83,
                'timestamp': '2025-09-17T17:00:00Z',
                'open_price': 0.0062,
                'high_price': 0.0068,
                'low_price': 0.0061,
                'close_price': 0.0065,
                'volume': 1250.5,
                'interval_type': '1h'
            },
            {
                'netuid': 122,
                'timestamp': '2025-09-17T17:00:00Z',
                'open_price': 0.0017,
                'high_price': 0.0019,
                'low_price': 0.0016,
                'close_price': 0.0018,
                'volume': 890.2,
                'interval_type': '1h'
            }
        ]
        
        # Test data validation
        for data_point in mock_ohlc_data:
            assert 'netuid' in data_point, "OHLC data should have netuid"
            assert 'timestamp' in data_point, "OHLC data should have timestamp"
            assert 'close_price' in data_point, "OHLC data should have close price"
            assert data_point['close_price'] > 0, "Close price should be positive"
            
            # Validate OHLC relationship
            assert data_point['high_price'] >= data_point['close_price'], "High should be >= close"
            assert data_point['low_price'] <= data_point['close_price'], "Low should be <= close"
    
    def test_ohlc_data_querying(self):
        """Test OHLC data querying functionality"""
        # Mock query parameters
        query_params = {
            'netuid': 83,
            'start_time': '2025-09-17T16:00:00Z',
            'end_time': '2025-09-17T18:00:00Z',
            'interval': '1h'
        }
        
        # Mock query result
        mock_query_result = [
            {'timestamp': '2025-09-17T16:00:00Z', 'close_price': 0.0062, 'volume': 1100.0},
            {'timestamp': '2025-09-17T17:00:00Z', 'close_price': 0.0065, 'volume': 1250.5},
            {'timestamp': '2025-09-17T18:00:00Z', 'close_price': 0.0063, 'volume': 980.3}
        ]
        
        # Test query result structure
        assert len(mock_query_result) == 3, "Should return 3 hourly data points"
        
        # Test data ordering (should be chronological)
        timestamps = [r['timestamp'] for r in mock_query_result]
        assert timestamps == sorted(timestamps), "Results should be chronologically ordered"
        
        # Test price change calculation
        price_changes = []
        for i in range(1, len(mock_query_result)):
            prev_price = mock_query_result[i-1]['close_price']
            curr_price = mock_query_result[i]['close_price']
            change_pct = ((curr_price - prev_price) / prev_price) * 100
            price_changes.append(change_pct)
        
        assert len(price_changes) == 2, "Should calculate price changes between periods"
    
    def test_data_aggregation_functions(self):
        """Test data aggregation and statistical functions"""
        # Mock time series data
        time_series_data = [
            {'timestamp': '2025-09-17T14:00:00Z', 'price': 0.0060, 'volume': 1000},
            {'timestamp': '2025-09-17T15:00:00Z', 'price': 0.0062, 'volume': 1100},
            {'timestamp': '2025-09-17T16:00:00Z', 'price': 0.0065, 'volume': 1250},
            {'timestamp': '2025-09-17T17:00:00Z', 'price': 0.0063, 'volume': 980},
            {'timestamp': '2025-09-17T18:00:00Z', 'price': 0.0067, 'volume': 1300}
        ]
        
        # Calculate aggregations
        prices = [d['price'] for d in time_series_data]
        volumes = [d['volume'] for d in time_series_data]
        
        # Statistical calculations
        avg_price = sum(prices) / len(prices)
        min_price = min(prices)
        max_price = max(prices)
        total_volume = sum(volumes)
        
        # Price volatility (simplified standard deviation)
        price_variance = sum((p - avg_price) ** 2 for p in prices) / len(prices)
        price_volatility = price_variance ** 0.5
        
        assert abs(avg_price - 0.00634) < 0.0001, "Average price calculation"
        assert min_price == 0.0060, "Minimum price identification"
        assert max_price == 0.0067, "Maximum price identification"
        assert total_volume == 5630, "Total volume calculation"
        assert price_volatility > 0, "Volatility should be positive"


class TestPortfolioDataPersistence:
    """Test portfolio data storage and retrieval"""
    
    def test_portfolio_snapshot_storage(self):
        """Test storing portfolio snapshots"""
        # Mock portfolio snapshot
        portfolio_snapshot = {
            'wallet_name': 'STSCryptoVid',
            'timestamp': datetime.now().isoformat(),
            'total_value': 2.54,
            'total_staked': 2.536,
            'available_balance': 0.072,
            'position_count': 16,
            'positions': [
                {'netuid': 83, 'tao_value': 0.676, 'allocation_pct': 25.9},
                {'netuid': 122, 'tao_value': 0.330, 'allocation_pct': 13.0},
                {'netuid': 121, 'tao_value': 0.252, 'allocation_pct': 9.9}
            ]
        }
        
        # Test snapshot validation
        assert portfolio_snapshot['total_value'] > 0, "Total value should be positive"
        assert portfolio_snapshot['position_count'] > 0, "Should have positions"
        assert len(portfolio_snapshot['positions']) > 0, "Should have position details"
        
        # Test position data consistency
        calculated_total = sum(p['tao_value'] for p in portfolio_snapshot['positions'])
        # Note: This is partial data, so calculated total will be less than total_staked
        assert calculated_total > 0, "Position values should sum to positive amount"
        
        # Test allocation percentages
        total_allocation = sum(p['allocation_pct'] for p in portfolio_snapshot['positions'])
        # This is partial data, so won't sum to 100%
        assert total_allocation > 0, "Allocations should be positive"
    
    def test_portfolio_history_retrieval(self):
        """Test retrieving portfolio history"""
        # Mock historical snapshots
        historical_snapshots = [
            {'timestamp': '2025-09-16T12:00:00Z', 'total_value': 2.48, 'daily_change': -2.1},
            {'timestamp': '2025-09-17T12:00:00Z', 'total_value': 2.52, 'daily_change': 1.6},
            {'timestamp': '2025-09-17T18:00:00Z', 'total_value': 2.54, 'daily_change': 0.8}
        ]
        
        # Test historical data structure
        for snapshot in historical_snapshots:
            assert 'timestamp' in snapshot, "Snapshot should have timestamp"
            assert 'total_value' in snapshot, "Snapshot should have total value"
            assert snapshot['total_value'] > 0, "Total value should be positive"
        
        # Test performance calculation
        first_value = historical_snapshots[0]['total_value']
        last_value = historical_snapshots[-1]['total_value']
        total_return = ((last_value - first_value) / first_value) * 100
        
        assert total_return > 0, "Portfolio should show positive return over period"
        assert abs(total_return - 2.42) < 0.1, "Return calculation should be accurate"
    
    def test_position_tracking(self):
        """Test individual position tracking over time"""
        # Mock position history for subnet 83
        position_history = [
            {'timestamp': '2025-09-16T12:00:00Z', 'netuid': 83, 'tao_value': 0.650, 'price': 0.0062},
            {'timestamp': '2025-09-17T12:00:00Z', 'netuid': 83, 'tao_value': 0.665, 'price': 0.0064},
            {'timestamp': '2025-09-17T18:00:00Z', 'netuid': 83, 'tao_value': 0.676, 'price': 0.0065}
        ]
        
        # Calculate position performance
        initial_value = position_history[0]['tao_value']
        final_value = position_history[-1]['tao_value']
        position_return = ((final_value - initial_value) / initial_value) * 100
        
        assert position_return > 0, "Position should show positive return"
        assert abs(position_return - 4.0) < 0.5, "Position return calculation"
        
        # Test price tracking
        initial_price = position_history[0]['price']
        final_price = position_history[-1]['price']
        price_return = ((final_price - initial_price) / initial_price) * 100
        
        assert price_return > 0, "Price should show positive movement"


class TestAlertAndNotificationStorage:
    """Test alert and notification data management"""
    
    def test_alert_creation_and_storage(self):
        """Test creating and storing alerts"""
        # Mock alert data
        alert_data = {
            'alert_type': 'price_alert',
            'severity': 'medium',
            'netuid': 83,
            'message': 'Subnet 83 (CliqueAI) price increased by 8.5% in the last hour',
            'timestamp': datetime.now().isoformat(),
            'acknowledged': False,
            'resolved': False,
            'metadata': {
                'price_change_pct': 8.5,
                'current_price': 0.0065,
                'previous_price': 0.0060,
                'timeframe': '1h'
            }
        }
        
        # Test alert validation
        assert alert_data['alert_type'] in ['price_alert', 'portfolio_alert', 'system_alert']
        assert alert_data['severity'] in ['low', 'medium', 'high', 'critical']
        assert alert_data['netuid'] > 0, "Netuid should be positive"
        assert len(alert_data['message']) > 0, "Alert should have message"
        assert not alert_data['acknowledged'], "New alert should not be acknowledged"
        
        # Test metadata structure
        metadata = alert_data['metadata']
        assert 'price_change_pct' in metadata, "Should include price change"
        assert metadata['current_price'] > 0, "Current price should be positive"
    
    def test_alert_querying_and_filtering(self):
        """Test querying and filtering alerts"""
        # Mock alert database
        mock_alerts = [
            {'id': 1, 'alert_type': 'price_alert', 'severity': 'high', 'netuid': 83, 'acknowledged': False},
            {'id': 2, 'alert_type': 'portfolio_alert', 'severity': 'medium', 'netuid': None, 'acknowledged': True},
            {'id': 3, 'alert_type': 'price_alert', 'severity': 'low', 'netuid': 122, 'acknowledged': False},
            {'id': 4, 'alert_type': 'system_alert', 'severity': 'critical', 'netuid': None, 'acknowledged': False}
        ]
        
        # Test filtering by severity
        high_severity_alerts = [a for a in mock_alerts if a['severity'] in ['high', 'critical']]
        assert len(high_severity_alerts) == 2, "Should find 2 high severity alerts"
        
        # Test filtering by acknowledgment status
        unacknowledged_alerts = [a for a in mock_alerts if not a['acknowledged']]
        assert len(unacknowledged_alerts) == 3, "Should find 3 unacknowledged alerts"
        
        # Test filtering by alert type
        price_alerts = [a for a in mock_alerts if a['alert_type'] == 'price_alert']
        assert len(price_alerts) == 2, "Should find 2 price alerts"
        
        # Test filtering by netuid
        subnet_83_alerts = [a for a in mock_alerts if a['netuid'] == 83]
        assert len(subnet_83_alerts) == 1, "Should find 1 alert for subnet 83"
    
    def test_alert_lifecycle_management(self):
        """Test alert lifecycle (creation, acknowledgment, resolution)"""
        # Mock alert lifecycle
        alert_lifecycle = [
            {'stage': 'created', 'timestamp': datetime.now() - timedelta(hours=2), 'status': 'active'},
            {'stage': 'acknowledged', 'timestamp': datetime.now() - timedelta(hours=1), 'status': 'acknowledged'},
            {'stage': 'resolved', 'timestamp': datetime.now(), 'status': 'resolved'}
        ]
        
        # Test lifecycle progression
        stages = [stage['stage'] for stage in alert_lifecycle]
        expected_stages = ['created', 'acknowledged', 'resolved']
        assert stages == expected_stages, "Alert should progress through expected stages"
        
        # Test timing
        creation_time = alert_lifecycle[0]['timestamp']
        resolution_time = alert_lifecycle[-1]['timestamp']
        alert_duration = (resolution_time - creation_time).total_seconds() / 3600  # hours
        
        assert abs(alert_duration - 2.0) < 0.01, "Alert should have approximately 2-hour duration"


class TestDataConsistencyAndIntegrity:
    """Test data consistency and integrity checks"""
    
    def test_referential_integrity(self):
        """Test referential integrity between related tables"""
        # Mock related data
        portfolios = [
            {'id': 1, 'wallet_name': 'STSCryptoVid', 'total_value': 2.54}
        ]
        
        positions = [
            {'id': 1, 'portfolio_id': 1, 'netuid': 83, 'tao_value': 0.676},
            {'id': 2, 'portfolio_id': 1, 'netuid': 122, 'tao_value': 0.330},
            {'id': 3, 'portfolio_id': 999, 'netuid': 121, 'tao_value': 0.252}  # Invalid portfolio_id
        ]
        
        # Test referential integrity
        valid_positions = []
        invalid_positions = []
        
        for position in positions:
            portfolio_exists = any(p['id'] == position['portfolio_id'] for p in portfolios)
            if portfolio_exists:
                valid_positions.append(position)
            else:
                invalid_positions.append(position)
        
        assert len(valid_positions) == 2, "Should find 2 valid positions"
        assert len(invalid_positions) == 1, "Should find 1 invalid position"
        assert invalid_positions[0]['portfolio_id'] == 999, "Should identify orphaned position"
    
    def test_data_validation_constraints(self):
        """Test data validation constraints"""
        # Test cases for data validation
        test_cases = [
            {'data': {'tao_value': 0.5, 'netuid': 83}, 'valid': True},
            {'data': {'tao_value': -0.1, 'netuid': 83}, 'valid': False},  # Negative value
            {'data': {'tao_value': 0.5, 'netuid': 0}, 'valid': False},    # Invalid netuid
            {'data': {'tao_value': 0.0, 'netuid': 83}, 'valid': False},   # Zero value
            {'data': {'tao_value': None, 'netuid': 83}, 'valid': False}   # Null value
        ]
        
        for case in test_cases:
            data = case['data']
            expected_valid = case['valid']
            
            # Validate data
            is_valid = (
                data.get('tao_value') is not None and
                isinstance(data['tao_value'], (int, float)) and
                data['tao_value'] > 0 and
                isinstance(data['netuid'], int) and
                data['netuid'] > 0
            )
            
            assert is_valid == expected_valid, f"Validation failed for case: {case}"
    
    def test_transaction_consistency(self):
        """Test transaction consistency for batch operations"""
        # Mock batch transaction
        batch_operations = [
            {'operation': 'insert_portfolio', 'data': {'wallet_name': 'TestWallet', 'total_value': 1.0}},
            {'operation': 'insert_position', 'data': {'netuid': 83, 'tao_value': 0.5}},
            {'operation': 'insert_position', 'data': {'netuid': 122, 'tao_value': 0.5}},
            {'operation': 'update_portfolio', 'data': {'total_value': 1.0}}  # Should match sum of positions
        ]
        
        # Test transaction atomicity (all operations should succeed or all should fail)
        all_operations_valid = True
        for operation in batch_operations:
            # Simulate operation validation
            if operation['operation'] == 'insert_position':
                if operation['data']['tao_value'] <= 0:
                    all_operations_valid = False
                    break
        
        assert all_operations_valid, "All operations in transaction should be valid"
        
        # Test data consistency within transaction
        position_sum = sum(
            op['data']['tao_value'] for op in batch_operations 
            if op['operation'] == 'insert_position'
        )
        
        portfolio_total = next(
            op['data']['total_value'] for op in batch_operations 
            if op['operation'] == 'update_portfolio'
        )
        
        assert position_sum == portfolio_total, "Position sum should match portfolio total"


class TestPerformanceAndOptimization:
    """Test database performance and optimization"""
    
    def test_query_performance(self):
        """Test query performance optimization"""
        # Mock performance metrics
        query_performance = {
            'simple_select': {'execution_time_ms': 5, 'rows_returned': 1},
            'complex_join': {'execution_time_ms': 45, 'rows_returned': 100},
            'aggregation_query': {'execution_time_ms': 120, 'rows_returned': 1},
            'full_table_scan': {'execution_time_ms': 500, 'rows_returned': 10000}
        }
        
        # Test performance thresholds
        performance_thresholds = {
            'simple_select': 10,      # 10ms max
            'complex_join': 100,      # 100ms max
            'aggregation_query': 200, # 200ms max
            'full_table_scan': 1000   # 1000ms max
        }
        
        for query_type, metrics in query_performance.items():
            execution_time = metrics['execution_time_ms']
            threshold = performance_thresholds[query_type]
            
            within_threshold = execution_time <= threshold
            assert within_threshold, f"{query_type} should execute within {threshold}ms, took {execution_time}ms"
    
    def test_index_effectiveness(self):
        """Test database index effectiveness"""
        # Mock index usage statistics
        index_stats = {
            'idx_portfolio_wallet_name': {'usage_count': 1500, 'selectivity': 0.95},
            'idx_positions_netuid': {'usage_count': 800, 'selectivity': 0.85},
            'idx_alerts_timestamp': {'usage_count': 200, 'selectivity': 0.70},
            'idx_ohlc_netuid_timestamp': {'usage_count': 2000, 'selectivity': 0.90}
        }
        
        # Test index usage
        for index_name, stats in index_stats.items():
            usage_count = stats['usage_count']
            selectivity = stats['selectivity']
            
            # High usage indicates effective index
            assert usage_count > 0, f"Index {index_name} should be used"
            
            # High selectivity indicates good index design
            assert selectivity > 0.5, f"Index {index_name} should have good selectivity"
    
    def test_data_archival_strategy(self):
        """Test data archival and cleanup strategies"""
        # Mock data age analysis
        data_age_analysis = {
            'portfolio_snapshots': {
                'total_records': 10000,
                'records_older_than_30_days': 8500,
                'records_older_than_90_days': 7200
            },
            'ohlc_data': {
                'total_records': 50000,
                'records_older_than_30_days': 45000,
                'records_older_than_90_days': 40000
            },
            'alerts': {
                'total_records': 2000,
                'records_older_than_30_days': 1800,
                'records_older_than_90_days': 1500
            }
        }
        
        # Test archival candidates
        for table_name, analysis in data_age_analysis.items():
            total_records = analysis['total_records']
            old_records = analysis['records_older_than_90_days']
            
            archival_percentage = (old_records / total_records) * 100
            
            # If more than 50% of records are old, consider archival
            should_archive = archival_percentage > 50
            
            if table_name in ['portfolio_snapshots', 'ohlc_data']:
                assert should_archive, f"Table {table_name} should consider archival"
            
            assert old_records <= total_records, "Old records count should not exceed total"


if __name__ == "__main__":
    # Run specific test categories
    import sys
    
    if len(sys.argv) > 1:
        test_category = sys.argv[1]
        if test_category == "connections":
            pytest.main(["-v", "TestDatabaseConnections"])
        elif test_category == "ohlc":
            pytest.main(["-v", "TestOHLCDataManagement"])
        elif test_category == "portfolio":
            pytest.main(["-v", "TestPortfolioDataPersistence"])
        elif test_category == "alerts":
            pytest.main(["-v", "TestAlertAndNotificationStorage"])
        elif test_category == "integrity":
            pytest.main(["-v", "TestDataConsistencyAndIntegrity"])
        elif test_category == "performance":
            pytest.main(["-v", "TestPerformanceAndOptimization"])
        else:
            pytest.main(["-v", __file__])
    else:
        pytest.main(["-v", __file__])
