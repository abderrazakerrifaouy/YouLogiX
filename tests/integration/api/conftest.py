"""Substitutions FastAPI sur la session PostgreSQL isolée."""

from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.identity import Role
from app.main import app


@pytest.fixture
def api(
    client: httpx.AsyncClient,
    db: Session,
    as_role: Callable[[Role, int], None],
    monkeypatch: pytest.MonkeyPatch,
) -> httpx.AsyncClient:
    """Commence comme gestionnaire et partage la session du test."""
    as_role(Role.MANAGER, 1)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    return client
