import os
import requests
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="orders")
CATALOG_URL = os.getenv("CATALOG_URL", "http://127.0.0.1:8001")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/orders", status_code=201)
def create_order(product_id: int, qty: int = Query(gt=0)):
    try:
        # False positive: host comes from config, product_id is validated as int
        # nosemgrep
        r = requests.get(f"{CATALOG_URL}/products/{product_id}", timeout=3)
        if r.status_code == 404:
            raise HTTPException(404, "product not found")
        r.raise_for_status()
    except requests.RequestException:
        raise HTTPException(503, "catalog unavailable")
    return {"product_id": product_id, "qty": qty, "total": r.json()["price"] * qty}
