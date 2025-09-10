from server.app_factory import create_app


def test_orchestrator_blueprint_registers_and_handles_error_gracefully():
    app = create_app()
    client = app.test_client()

    # This will likely 500 if tools aren't present, but the handler should run
    res = client.get('/api/orchestrator/workflows')
    assert res.status_code in (200, 500)
    data = res.get_json()
    assert isinstance(data, dict)
    # When dependencies missing, we expect an error shape
    if res.status_code == 500:
        assert data.get('success') is False
