from collections.abc import Callable

import httpx
import pytest

from app.core.dependencies import get_llm_client
from app.core.identity import Role
from app.features.chatbot.client import LLMClient
from app.main import app

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    "case,status,code",
    [
        ("ok", 200, None),
        ("empty", 422, "VALIDATION_ERROR"),
        ("unavailable", 503, "CHATBOT_UNAVAILABLE"),
        ("bad_payload", 502, "CHATBOT_INVALID_RESPONSE"),
        ("timeout", 504, "EXTERNAL_SERVICE_TIMEOUT"),
        ("unexpected", 500, "INTERNAL_ERROR"),
    ],
)
async def test_support_route(
    client: httpx.AsyncClient,
    as_role: Callable[[Role, int], None],
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    status: int,
    code: str | None,
) -> None:
    as_role(Role.SENDER, 10)
    answer = "Le colis est en cours de transport."
    calls: list[str] = []

    def provider(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if case == "timeout":
            raise httpx.ReadTimeout("information privée")
        if case == "unavailable":
            return httpx.Response(503, text="information privée")
        if case == "bad_payload":
            return httpx.Response(200, json={"other": "information privée"})
        if case == "unexpected":
            raise RuntimeError("information privée")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": answer}}]},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(provider), base_url="http://llm:8000"
    ) as http:
        monkeypatch.setitem(
            app.dependency_overrides,
            get_llm_client,
            lambda: LLMClient(http, "e-commerce-support"),
        )
        question = " " if case == "empty" else "Que signifie en transit ?"
        response = await client.post("chatbot", json={"question": question})
        assert response.status_code == status
        assert calls == ([] if case == "empty" else ["/v1/chat/completions"])
        if code:
            assert response.json()["code"] == code
            assert response.json()["request_id"] == response.headers["X-Request-ID"]
            assert "information privée" not in response.text
        else:
            assert response.json() == {"answer": answer}
        as_role(Role.RECIPIENT, 31)
        local = await client.post("chatbot", json={"question": "Où est mon colis ?"})
        assert local.status_code == 200 and "suivi" in local.json()["answer"]
