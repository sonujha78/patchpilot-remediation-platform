from fastapi import FastAPI, Form, HTTPException

app = FastAPI(title="catalog")
products = {1: {"id": 1, "name": "Keyboard", "price": 1200}}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/products/{product_id}")
def get_product(product_id: int):
    if product_id not in products:
        raise HTTPException(404, "product not found")
    return products[product_id]

@app.post("/products", status_code=201)
def add_product(name: str = Form(), price: int = Form(gt=0)):
    product_id = max(products) + 1
    products[product_id] = {"id": product_id, "name": name, "price": price}
    return products[product_id]
