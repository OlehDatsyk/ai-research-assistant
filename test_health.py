"""tests/test_health.py - sanity checks for the health endpoint."""

from __future__ import annotations


def test_health_check_returns_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "app_name" in body
    assert "version" in body
