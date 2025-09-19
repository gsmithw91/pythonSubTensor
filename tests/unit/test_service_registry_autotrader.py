from services.service_registry import get_service_registry, ServiceCategory


def test_registry_has_automated_trader_service():
    reg = get_service_registry()
    info = reg.get_service("automated_trading_service")
    assert info is not None, "automated_trading_service should be registered"
    assert info.category == ServiceCategory.EXECUTION
    assert "AUTO_TRADER_INTERVAL_SECONDS" in (info.config_keys or [])

