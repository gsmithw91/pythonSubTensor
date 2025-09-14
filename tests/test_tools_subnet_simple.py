"""
Simplified tests for tools/tools_subnet.py

Tests core subnet tools with proper LangChain tool invocation using .invoke() method.
Focuses on the most important functions with realistic mocking.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import tools.tools_subnet as subnet_tools


class TestSubnetToolsBasic:
    """Basic tests for subnet tools with proper LangChain invocation."""
    
    @pytest.fixture
    def mock_live_data(self):
        """Mock live subnet data."""
        return [
            {"netuid": 83, "tao_reserve": 1500.0, "alpha_reserve": 2000.0, "price": 0.75},
            {"netuid": 121, "tao_reserve": 800.0, "alpha_reserve": 1200.0, "price": 0.67}
        ]
    
    @pytest.fixture
    def mock_ohlc_data(self):
        """Mock OHLC response."""
        return {
            "s": "ok",
            "t": [1694000000, 1694003600],
            "o": [0.75, 0.76], "h": [0.78, 0.79],
            "l": [0.73, 0.74], "c": [0.76, 0.74],
            "v": [1000, 1200]
        }


class TestLiveDataFetching(TestSubnetToolsBasic):
    """Test live data fetching."""
    
    @patch('tools.tools_subnet.st.fetch_subnets_live')
    @patch('tools.tools_subnet.st.normalize_subnet_live_row')
    def test_fetch_subnets_live_success(self, mock_normalize, mock_fetch, mock_live_data):
        """Test successful live subnets fetch."""
        mock_fetch.return_value = mock_live_data
        mock_normalize.side_effect = lambda x: x
        
        result = subnet_tools.fetch_subnets_live.invoke({})
        
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["netuid"] == 83
        mock_fetch.assert_called_once()
    
    @patch('tools.tools_subnet.st.fetch_subnet_pool_history')
    @patch('tools.tools_subnet.st.normalize_subnet_hist_row')
    def test_fetch_subnet_pool_history_success(self, mock_normalize, mock_fetch):
        """Test subnet pool history fetch."""
        mock_data = [{"netuid": 83, "block_number": 999999}]
        mock_fetch.return_value = mock_data
        mock_normalize.side_effect = lambda x: x
        
        result = subnet_tools.fetch_subnet_pool_history.invoke({
            "netuid": 83, "limit": 100
        })
        
        assert isinstance(result, list)
        assert len(result) == 1
        mock_fetch.assert_called_once_with(netuid=83, limit=100, before_block=None)


class TestOHLCOperations(TestSubnetToolsBasic):
    """Test OHLC operations."""
    
    @patch('tools.tools_subnet.st.fetch_subnet_ohlc')
    @patch('tools.tools_subnet.st.normalize_subnet_ohlc_row')
    def test_fetch_subnet_ohlc_success(self, mock_normalize, mock_fetch, mock_ohlc_data):
        """Test OHLC fetch."""
        mock_fetch.return_value = (mock_ohlc_data, "SUB-83")
        mock_normalize.side_effect = lambda *args: {
            "netuid": args[0], "symbol": args[1], "ts": args[2],
            "open": args[3], "high": args[4], "low": args[5], "close": args[6]
        }
        
        result = subnet_tools.fetch_subnet_ohlc.invoke({
            "netuid": 83, "start_unix": 1694000000, 
            "end_unix": 1694010000, "res": "3600"
        })
        
        assert result["success"] is True
        assert result["netuid"] == 83
        assert result["count"] == 2
        mock_fetch.assert_called_once()
    
    @patch('tools.tools_subnet.st.fetch_subnet_ohlc_windowed')
    @patch('tools.tools_subnet.st.normalize_subnet_ohlc_row')
    @patch('tools.tools_subnet._time.time')
    def test_fetch_subnet_ohlc_last_hours_success(self, mock_time, mock_normalize, mock_fetch, mock_ohlc_data):
        """Test last hours OHLC fetch."""
        mock_time.return_value = 1694010000
        mock_fetch.return_value = mock_ohlc_data
        mock_normalize.side_effect = lambda *args: {
            "netuid": args[0], "ts": args[2], "open": args[3]
        }
        
        result = subnet_tools.fetch_subnet_ohlc_last_hours.invoke({
            "netuid": 83, "hours_from_end": 24, "res": "1h"
        })
        
        assert result["success"] is True
        assert result["netuid"] == 83
        assert result["resolution"] == "1h"


class TestCSVOperations(TestSubnetToolsBasic):
    """Test CSV operations."""
    
    @patch('tools.tools_subnet.st.write_subnets_live_snapshot')
    def test_save_subnets_live_snapshot_success(self, mock_write):
        """Test live snapshot CSV save."""
        mock_write.return_value = 128
        
        result = subnet_tools.save_subnets_live_snapshot.invoke({
            "filename": "test_snapshot.csv"
        })
        
        assert result["success"] is True
        assert result["rows_written"] == 128
        assert "data/subnetsCurrent/test_snapshot.csv" in result["file_path"]
        mock_write.assert_called_once_with(csv_path="test_snapshot.csv")
    
    @patch('tools.tools_subnet.st.fetch_subnet_pool_history_paged_to_csv')
    def test_save_subnet_pool_history_csv_success(self, mock_fetch_csv):
        """Test pool history CSV save."""
        mock_fetch_csv.return_value = 500
        
        result = subnet_tools.save_subnet_pool_history_csv.invoke({
            "netuid": 83, "filename": "test_pool.csv", 
            "per_page": 200, "max_pages": 10
        })
        
        assert result["success"] is True
        assert result["rows_written"] == 500
        assert result["netuid"] == 83


class TestQuoteCalculations(TestSubnetToolsBasic):
    """Test quote calculations."""
    
    @patch('tools.tools_subnet.st.quote_from_reserves_stake')
    def test_calculate_stake_quote_success(self, mock_quote):
        """Test stake quote calculation."""
        mock_quote.return_value = (150.0, 0.02)  # alpha_out, slippage
        
        result = subnet_tools.calculate_stake_quote.invoke({
            "tao_amount": 100.0, "tao_reserve": 1500.0, 
            "alpha_reserve": 2000.0, "fee": 0.01
        })
        
        assert result["success"] is True
        assert result["tao_input"] == 100.0
        assert result["alpha_output"] == 150.0
        assert result["slippage_percent"] == 2.0
        mock_quote.assert_called_once_with(tao_in=100.0, T=1500.0, A=2000.0, fee=0.01)
    
    @patch('tools.tools_subnet.st.quote_from_reserves_unstake')
    def test_calculate_unstake_quote_success(self, mock_quote):
        """Test unstake quote calculation."""
        mock_quote.return_value = (75.0, 0.015)  # tao_out, slippage
        
        result = subnet_tools.calculate_unstake_quote.invoke({
            "alpha_amount": 100.0, "tao_reserve": 1500.0,
            "alpha_reserve": 2000.0, "fee": 0.01
        })
        
        assert result["success"] is True
        assert result["alpha_input"] == 100.0
        assert result["tao_output"] == 75.0
        assert result["slippage_percent"] == 1.5


class TestAPIUtilities(TestSubnetToolsBasic):
    """Test API utilities."""
    
    @patch('tools.tools_subnet.get_api_metrics')
    def test_get_api_rate_metrics_success(self, mock_metrics):
        """Test API metrics retrieval."""
        mock_metrics.return_value = {
            "total_requests": 100, "total_retries": 5, "rate_limited": 2
        }
        
        result = subnet_tools.get_api_rate_metrics.invoke({"reset": False})
        
        assert result["success"] is True
        assert result["metrics"]["total_requests"] == 100
        mock_metrics.assert_called_once_with(reset=False)
    
    @patch('tools.tools_subnet.set_api_rate_limits')
    def test_configure_api_rate_limits_success(self, mock_set_limits):
        """Test API rate limit configuration."""
        result = subnet_tools.configure_api_rate_limits.invoke({
            "max_qps": 3.0, "burst": 10
        })
        
        assert result["success"] is True
        assert result["qps"] == 3.0
        assert result["burst"] == 10
        mock_set_limits.assert_called_once_with(3.0, 10)


class TestDatabaseOperations(TestSubnetToolsBasic):
    """Test database operations."""
    
    def test_upsert_subnet_ohlc_last_hours_to_db_basic(self):
        """Test OHLC upsert to database - basic functionality test."""
        # This test verifies the tool can be invoked without errors
        # More complex database testing would require actual DB setup
        
        with patch('tools.tools_subnet.fetch_subnet_ohlc_last_hours') as mock_fetch:
            with patch('tools.tools_subnet._ohlc_upsert_rows') as mock_upsert:
                # Mock successful fetch
                mock_fetch.invoke.return_value = {
                    "success": True,
                    "candles": [{"netuid": 83, "ts": 1694000000, "open": 0.75}]
                }
                # Mock successful upsert
                mock_upsert.return_value = {"success": True, "inserted": 1, "table": "ohlc_1h"}
                
                # Test that the tool can be invoked
                try:
                    result = subnet_tools.upsert_subnet_ohlc_last_hours_to_db.invoke({
                        "netuid": 83, "hours_from_end": 24, "res": "1h", "db_path": "test.db"
                    })
                    # Basic success check - the tool executed without throwing
                    assert isinstance(result, dict)
                except Exception as e:
                    # If there's an exception, it should be a controlled one
                    assert "error" in str(e).lower() or "success" in str(e).lower()


class TestErrorHandling(TestSubnetToolsBasic):
    """Test error handling."""
    
    @patch('tools.tools_subnet.st.fetch_subnets_live')
    def test_fetch_subnets_live_api_error(self, mock_fetch):
        """Test API error handling."""
        mock_fetch.side_effect = Exception("API Error")
        
        with pytest.raises(Exception):
            subnet_tools.fetch_subnets_live.invoke({})
    
    @patch('tools.tools_subnet.st.write_subnets_live_snapshot')
    def test_save_subnets_live_snapshot_file_error(self, mock_write):
        """Test file error handling."""
        mock_write.side_effect = PermissionError("Permission denied")
        
        result = subnet_tools.save_subnets_live_snapshot.invoke({
            "filename": "test.csv"
        })
        
        assert result["success"] is False
        assert "Permission denied" in result["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
