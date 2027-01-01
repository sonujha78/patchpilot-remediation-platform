from fastapi import FastAPI
from jinja2 import Environment
from pydantic import BaseModel

app = FastAPI(title="notifications")
template = Environment(autoescape=True).from_string(
    "Hello {{ customer }}, order #{{ order_id }} is confirmed."
)

class Notice(BaseModel):
    order_id: int
    customer: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/notify")
def notify(notice: Notice):
    return {"message": template.render(**notice.model_dump())}
