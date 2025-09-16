
import os
import pytest
import json
from unittest.mock import patch, MagicMock

from server.app_factory import create_app

@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("APP_ENV", "testing")
    app = create_app()
    app.config.update({"TESTING": True})
    return app

@pytest.fixture()
def client(app):
    return app.test_client()

@patch('server.routes.services.get_generic_db_service')
@patch('server.routes.services._resolve_service_instance')
def test_toggle_price_alert_service_enables(mock_resolve_service, mock_gdb_service, client):
    """Test toggling the price alert service to an enabled state."""
    # Mock the service instance
    mock_service_instance = MagicMock()
    mock_resolve_service.return_value = mock_service_instance

    # Mock the database query to return a disabled config
    mock_gdb_instance = MagicMock()
    mock_gdb_instance.query.return_value = {
        "rows": [{"config": json.dumps({"enabled": False})}]
    }
    mock_gdb_service.return_value = mock_gdb_instance

    # Call the endpoint
    rv = client.post("/api/services/price_alert_service/toggle")
    data = rv.get_json()

    # Assertions
    assert rv.status_code == 200
    assert data["success"] is True
    assert data["service"] == "price_alert_service"
    assert data["enabled"] is True

    # Verify mocks
    mock_gdb_instance.upsert_rows.assert_called_once()
    args, kwargs = mock_gdb_instance.upsert_rows.call_args
    updated_config = json.loads(args[1][0]["config"])
    assert updated_config["enabled"] is True
    
    mock_service_instance.start.assert_called_once()
    mock_service_instance.stop.assert_not_called()

@patch('server.routes.services.get_generic_db_service')
@patch('server.routes.services._resolve_service_instance')
def test_toggle_price_alert_service_disables(mock_resolve_service, mock_gdb_service, client):
    """Test toggling the price alert service to a disabled state."""
    # Mock the service instance
    mock_service_instance = MagicMock()
    mock_resolve_service.return_value = mock_service_instance

    # Mock the database query to return an enabled config
    mock_gdb_instance = MagicMock()
    mock_gdb_instance.query.return_value = {
        "rows": [{"config": json.dumps({"enabled": True})}]
    }
    mock_gdb_service.return_value = mock_gdb_instance

    # Call the endpoint
    rv = client.post("/api/services/price_alert_service/toggle")
    data = rv.get_json()

    # Assertions
    assert rv.status_code == 200
    assert data["success"] is True
    assert data["service"] == "price_alert_service"
    assert data["enabled"] is False

    # Verify mocks
    mock_gdb_instance.upsert_rows.assert_called_once()
    args, kwargs = mock_gdb_instance.upsert_rows.call_args
    updated_config = json.loads(args[1][0]["config"])
    assert updated_config["enabled"] is False

    mock_service_instance.stop.assert_called_once()
    mock_service_instance.start.assert_not_called()
