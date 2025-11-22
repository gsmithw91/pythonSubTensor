from __future__ import annotations

import os

from server.app_factory import create_app


def test_services_directory_and_bus_topics():
    os.environ.setdefault("FLASK_ENV", "testing")
    app = create_app()
    client = app.test_client()

    r1 = client.get("/api/services/directory")
    assert r1.status_code in (200,)
    data1 = r1.get_json()
    assert data1 and data1.get("success") is True

    r2 = client.get("/api/bus/topics")
    assert r2.status_code == 200
    data2 = r2.get_json()
    assert data2 and data2.get("success") is True

