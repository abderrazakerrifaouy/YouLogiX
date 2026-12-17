from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="YouLogiX", version="1.0.0")


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/api/v1/health", tags=["health"], operation_id="get_health")
def get_health() -> Health:
    return Health(status="ok")
