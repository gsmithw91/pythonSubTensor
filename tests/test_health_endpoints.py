from server.app_factory import create_app


def test_health_endpoints_smoke():
    app = create_app()
    client = app.test_client()

    r = client.get('/api/health')
    assert r.status_code == 200
    data = r.get_json()
    assert data and data.get('success') is True
    assert 'services' in data and 'overall' in data

    r2 = client.get('/api/health/checklist')
    assert r2.status_code == 200
    data2 = r2.get_json()
    assert data2 and data2.get('success') is True
    assert 'checks' in data2
