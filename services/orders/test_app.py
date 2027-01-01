from unittest.mock import Mock
import requests
from fastapi.testclient import TestClient
import app as orders

client = TestClient(orders.app)

def test_order_total(monkeypatch):
    fake = Mock(status_code=200, json=lambda: {"price": 100})
    monkeypatch.setattr(orders.requests, "get", lambda *a, **k: fake)
    assert client.post("/orders?product_id=1&qty=3").json()["total"] == 300

def test_catalog_down(monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(orders.requests, "get", fail)
    assert client.post("/orders?product_id=1&qty=1").status_code == 503
