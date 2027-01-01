from fastapi.testclient import TestClient
from app import app

def test_notify():
    r = TestClient(app).post("/notify", json={"order_id": 7, "customer": "Sonu"})
    assert "order #7" in r.json()["message"]
