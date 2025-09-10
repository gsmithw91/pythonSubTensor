import json

from server.app_factory import create_app


def test_logging_admin_endpoints_smoke():
    app = create_app()
    client = app.test_client()

    # get current config
    r = client.get('/api/admin/logging/level')
    assert r.status_code == 200
    data = r.get_json()
    assert data and data.get('success') is True
    assert 'root_level' in data and 'format' in data

    # set level
    r2 = client.post('/api/admin/logging/level', data=json.dumps({'level': 'WARNING'}), content_type='application/json')
    assert r2.status_code == 200
    cfg = r2.get_json()
    assert cfg and cfg.get('success') is True

    # set module levels
    r3 = client.post('/api/admin/logging/modules', data=json.dumps({'levels': {'werkzeug': 'ERROR'}}), content_type='application/json')
    assert r3.status_code == 200
    cfg2 = r3.get_json()
    assert cfg2 and cfg2.get('success') is True

    # toggle format
    r4 = client.post('/api/admin/logging/format', data=json.dumps({'format': 'json'}), content_type='application/json')
    assert r4.status_code == 200
    cfg3 = r4.get_json()
    assert cfg3 and cfg3.get('success') is True

