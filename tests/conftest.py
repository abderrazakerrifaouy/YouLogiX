"""Client ASGI et identités fictives réservés aux tests HTTP."""

from collections.abc import AsyncIterator, Callable, Iterator
from secrets import token_hex

import httpx
import pytest

from app.core.config import get_jwt_settings
from app.core.database import get_db
from app.core.dependencies import get_current_actor
from app.core.identity import ActorContext, Role
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def jwt_config() -> Iterator[None]:
    """Isole les signatures de test des secrets locaux."""
    with pytest.MonkeyPatch.context() as env:
        env.setenv("JWT_SECRET_KEY", token_hex(32))
        env.setenv("JWT_ALGORITHM", "HS256")
        env.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
        get_jwt_settings.cache_clear()
        yield
        get_jwt_settings.cache_clear()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    """Interdit tout accès implicite à la base configurée pour l'application."""

    def no_database() -> None:
        pytest.fail("Un test HTTP doit injecter la base isolée.")

    monkeypatch.setitem(app.dependency_overrides, get_db, no_database)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test/api/v1/"
    ) as http:
        yield http


@pytest.fixture
def as_role(monkeypatch: pytest.MonkeyPatch) -> Callable[[Role, int], None]:
    """Remplace la vérification d'identité pour la durée d'un test."""

    def identify(role: Role, profile_id: int) -> None:
        actor = ActorContext(role=role, profile_id=profile_id)
        monkeypatch.setitem(app.dependency_overrides, get_current_actor, lambda: actor)

    return identify
