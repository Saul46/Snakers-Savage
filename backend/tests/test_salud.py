def test_health_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_validacion_422_en_espanol(client):
    res = client.post("/api/v1/auth/login", json={})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)
