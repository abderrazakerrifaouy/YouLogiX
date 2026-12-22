"""Compare le routage FastAPI et le contrat de conception versionné."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute

from app.core.identity import Role
from app.main import app

pytestmark = pytest.mark.anyio
CONTRACT = Path(__file__).parents[2] / "docs/system_design/lld/openapi.json"
REFERENCE = json.loads(CONTRACT.read_text(encoding="utf-8"))
PUBLIC = {
    ("get", "/health"),
    ("post", "/auth/register"),
    ("post", "/auth/login"),
    ("get", "/public/colis/{id}/statut"),
    ("post", "/chatbot"),
}
OPERATIONS = [
    (method, path)
    for path, group in REFERENCE["paths"].items()
    for method in group
    if (method, path) not in PUBLIC
]


def declared_routes(routes: list[BaseRoute]) -> Iterator[APIRoute]:
    """Compte aussi les routes incluses par les versions récentes de FastAPI."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif router := getattr(route, "original_router", None):
            yield from declared_routes(router.routes)


async def test_documentation_and_health(client: httpx.AsyncClient) -> None:
    for path in ("/docs", "/redoc"):
        response = await client.get(f"http://test{path}")
        assert response.status_code == 200
        assert "YouLogiX" in response.text and "/openapi.json" in response.text
    response = await client.get("health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


async def test_openapi_contract(client: httpx.AsyncClient) -> None:
    response = await client.get("http://test/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    prefix = REFERENCE["servers"][0]["url"]
    paths = spec["paths"]
    expected_ids = {
        (prefix + path, method): operation["operationId"]
        for path, group in REFERENCE["paths"].items()
        for method, operation in group.items()
    }
    assert {
        (path, method): operation["operationId"]
        for path, group in paths.items()
        for method, operation in group.items()
    } == expected_ids
    assert {
        (method, path.removeprefix(prefix))
        for path, group in paths.items()
        for method, operation in group.items()
        if not operation.get("security", spec.get("security"))
    } == PUBLIC
    assert spec["components"]["securitySchemes"]["bearerAuth"]["bearerFormat"] == "JWT"
    assert set(paths) == {prefix + path for path in REFERENCE["paths"]}
    routes = list(declared_routes(app.routes))
    assert len(routes) == len({r.operation_id for r in routes}) == len(expected_ids)
    assert {r.operation_id for r in routes} == set(expected_ids.values())
    assert (
        spec["components"]["schemas"]["Role"]["enum"]
        == ["manager", "driver", "sender"]
        == REFERENCE["components"]["schemas"]["UserRead"]["properties"]["role"]["enum"]
    )
    assert [tag["name"] for tag in spec["tags"]] == [
        "Health",
        "Authentication",
        "Zones",
        "Senders",
        "Recipients",
        "Drivers",
        "Parcels",
        "Tracking",
        "Notifications",
        "Chatbot",
    ]
    for path, group in REFERENCE["paths"].items():
        assert paths[prefix + path].keys() == group.keys()
        for method, expected in group.items():
            operation = paths[prefix + path][method]
            assert operation["operationId"] == expected["operationId"]
            assert operation["summary"] and operation["description"]
            assert operation.get("security", []) == expected.get(
                "security", REFERENCE["security"]
            )
            params = {p["name"]: p for p in operation.get("parameters", [])}
            assert all(p.get("description") for p in params.values())
            for param in expected.get("parameters", []):
                actual = params[param["name"]]
                assert actual["in"] == param["in"]
                assert actual["required"] == param["required"]
                # OpenAPI 3.1 exprime les paramètres facultatifs avec anyOf.
                schema = actual["schema"]
                if "anyOf" in schema:
                    schema = next(s for s in schema["anyOf"] if s.get("type") != "null")
                if "$ref" in schema:
                    schema = spec["components"]["schemas"][
                        schema["$ref"].split("/")[-1]
                    ]
                for key in ("default", "enum", "minimum", "maximum"):
                    if key in param["schema"]:
                        assert schema[key] == param["schema"][key]
            assert expected["responses"].keys() == operation["responses"].keys()
            for code, original in expected["responses"].items():
                result = operation["responses"][code]
                if code == "401":
                    assert "WWW-Authenticate" in result["headers"]
                if code == "204":
                    assert "content" not in result
                else:
                    assert (
                        result["content"]["application/json"]["schema"]
                        == original["content"]["application/json"]["schema"]
                    )
            if "requestBody" in expected:
                request = operation["requestBody"]["content"]["application/json"]
                assert (
                    request["schema"]["$ref"]
                    == expected["requestBody"]["content"]["application/json"]["schema"][
                        "$ref"
                    ]
                )
    for name, original in REFERENCE["components"]["schemas"].items():
        actual = spec["components"]["schemas"][name]
        assert actual["properties"].keys() == original["properties"].keys()
        assert set(actual.get("required", [])) == set(original.get("required", []))


@pytest.mark.parametrize("method,path", OPERATIONS)
async def test_protected_routes_deny_unverified_identity(
    client: httpx.AsyncClient, method: str, path: str
) -> None:
    for headers in (
        {},
        {"Authorization": "Bearer arbitrary", "X-Role": "manager", "X-Profile-Id": "1"},
    ):
        response = await client.request(
            method, path.format(id=1).lstrip("/"), headers=headers
        )
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
        assert response.json()["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    "method,path",
    [
        (method, path)
        for method, path in OPERATIONS
        if not path.startswith("/auth/")
        and (method, path) not in {("get", "/parcels"), ("get", "/parcels/{id}")}
    ],
)
async def test_unauthorized_role_never_reaches_the_database(
    client: httpx.AsyncClient,
    as_role: Callable[[Role, int], None],
    method: str,
    path: str,
) -> None:
    wrong_role = Role.SENDER if path.endswith("/status") else Role.DRIVER
    as_role(wrong_role, 1)
    response = await client.request(method, path.format(id=1).lstrip("/"))
    assert response.status_code == 403
    assert set(response.json()) == {"code", "message", "request_id"}
