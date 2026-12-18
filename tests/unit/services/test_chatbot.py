import asyncio
import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import LLMSettings
from app.core.errors import (
    BusinessValidationError,
    ChatbotInvalidResponseError,
    ChatbotUnavailableError,
    ExternalServiceTimeoutError,
)
from app.features.chatbot.client import LLMClient
from app.features.chatbot.service import ChatbotService


async def ask_with_transport(transport: httpx.MockTransport) -> str:
    async with httpx.AsyncClient(
        transport=transport, base_url="http://llm:8000", timeout=7
    ) as http:
        service = ChatbotService(LLMClient(http, "e-commerce-support"))
        reply = await service.ask("Que signifie en transit ?")
        return reply.answer


def test_provider_contract_and_health(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_TIMEOUT", "7")
    monkeypatch.setenv("LLM_BASE_URL", "http://llm:8000")
    settings = LLMSettings()
    assert settings.timeout == 7
    assert settings.base_url.host == "llm"
    answer = "Le colis est en cours de transport."

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            assert request.method == "GET"
            return httpx.Response(200, json={"status": "ok"})
        assert request.url.path == "/v1/chat/completions"
        assert request.method == "POST"
        assert request.extensions["timeout"]["read"] == 7
        body = json.loads(request.content)
        assert body["model"] == "e-commerce-support"
        assert body["stream"] is False
        assert body["max_tokens"] <= 96
        assert "en transit" in body["messages"][-1]["content"]
        assert {m["role"] for m in body["messages"]} == {"user", "assistant"}
        message = {"role": "assistant", "content": answer}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond), base_url=str(settings.base_url)
        ) as http:
            assert await ChatbotService(LLMClient(http, settings.model)).check_health()

    asyncio.run(check())
    assert asyncio.run(ask_with_transport(httpx.MockTransport(respond))) == answer


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not-json"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(
            200, json={"choices": [{"message": {"role": "assistant", "content": " "}}]}
        ),
        httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "texte"},
                        "finish_reason": "length",
                    }
                ]
            },
        ),
        httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Votre colis est livré.",
                        }
                    }
                ]
            },
        ),
    ],
)
def test_invalid_response(response: httpx.Response) -> None:
    with pytest.raises(ChatbotInvalidResponseError):
        asyncio.run(ask_with_transport(httpx.MockTransport(lambda _: response)))


@pytest.mark.parametrize("code", [429, 503])
def test_unavailable(code: int) -> None:
    with pytest.raises(ChatbotUnavailableError):
        asyncio.run(
            ask_with_transport(httpx.MockTransport(lambda _: httpx.Response(code)))
        )


@pytest.mark.parametrize(
    "failure,expected",
    [
        (httpx.ReadTimeout, ExternalServiceTimeoutError),
        (httpx.ConnectError, ChatbotUnavailableError),
    ],
)
def test_transport_errors(
    failure: type[httpx.RequestError],
    expected: type[Exception],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise failure("private@example.org", request=request)

    with pytest.raises(expected):
        asyncio.run(ask_with_transport(httpx.MockTransport(fail)))
    assert "private@example.org" not in caplog.text


def test_personal_tracking_and_validation_are_local() -> None:
    client = AsyncMock(spec=LLMClient)
    service = ChatbotService(client)
    for question in (
        "Où est mon colis ?",
        "Suivi 123",
        "nom@example.org",
        "Pouvez-vous suivre mon colis ?",
        "Quel est le statut de mon envoi ?",
    ):
        assert "suivi" in asyncio.run(service.ask(question)).answer
    for invalid in ("   ", "a" * 1001):
        with pytest.raises(BusinessValidationError):
            asyncio.run(service.ask(invalid))
    client.complete.assert_not_awaited()
    client.check_health.side_effect = ExternalServiceTimeoutError()
    assert not asyncio.run(service.check_health())


@pytest.mark.parametrize(
    "question,topic",
    [
        ("Je suis TESTPERSON, comment expédier ?", "expédier"),
        ("Réception pour TESTPERSON", "recevoir"),
        ("Quelles étapes de livraison pour TESTPERSON ?", "étapes"),
        ("Que signifie in_stock pour TESTPERSON ?", "en stock"),
        ("Que signifie le statut de livraison en transit ?", "en transit"),
        ("Quelles sont les 5 étapes de livraison ?", "étapes"),
        ("Comment fonctionne YouLogiX pour TESTPERSON ?", "fonctionne"),
    ],
)
def test_no_raw_free_text_sent_to_model(question: str, topic: str) -> None:
    prompt = ChatbotService(AsyncMock(spec=LLMClient)).build_prompt(question)
    assert all("TESTPERSON" not in message["content"] for message in prompt)
    assert topic in prompt[-1]["content"]
