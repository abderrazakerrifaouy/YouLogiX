from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.core.handlers import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging

configure_logging()
app = FastAPI(title="YouLogiX", version="1.0.0")
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/api/v1/health", tags=["health"], operation_id="get_health")
def get_health() -> Health:
    return Health(status="ok")
