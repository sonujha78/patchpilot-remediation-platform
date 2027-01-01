from fastapi.testclient import TestClient
from app import app

client = TestClient(app)

def test_product():
    assert client.get("/products/1").json()["price"] == 1200
    assert client.get("/products/99").status_code == 404

def test_add_product():
    r = client.post("/products", data={"name": "Mouse", "price": 500})
    assert r.status_code == 201
