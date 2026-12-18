"""Adaptateur asynchrone de l'API E-Commerce Support AI."""

from typing import Literal, TypedDict

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.errors import (
    ChatbotInvalidResponseError,
    ChatbotUnavailableError,
    ExternalServiceTimeoutError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class ChatMessage(TypedDict):
    role: Literal["user", "assistant"]
    content: str


class _Message(BaseModel):
    role: Literal["assistant"]
    content: str = Field(min_length=1, max_length=4000, pattern=r"\S")


class _Choice(BaseModel):
    message: _Message
    finish_reason: str | None = None


class _Completion(BaseModel):
    choices: list[_Choice] = Field(min_length=1)


class _Health(BaseModel):
    status: str


class LLMClient:
    def __init__(self, http: httpx.AsyncClient, model: str) -> None:
        self.http = http
        self.model = model

    async def _request(
        self, method: str, path: str, payload: dict[str, object] | None = None
    ) -> httpx.Response:
        try:
            response = await self.http.request(method, path, json=payload)
            response.raise_for_status()
            return response
        except httpx.TimeoutException as exc:
            logger.warning("Délai du LLM dépassé")
            raise ExternalServiceTimeoutError() from exc
        except httpx.HTTPError as exc:
            logger.warning("LLM indisponible (%s)", type(exc).__name__)
            raise ChatbotUnavailableError() from exc

    async def complete(self, prompt: list[ChatMessage]) -> str:
        """Demande une réponse non diffusée en continu et vérifie sa structure."""
        response = await self._request(
            "POST",
            "/v1/chat/completions",
            {
                "model": self.model,
                "messages": prompt,
                "stream": False,
                "temperature": 0,
                "max_tokens": 96,
            },
        )
        try:
            choice = _Completion.model_validate_json(response.content).choices[0]
        except ValidationError as exc:
            logger.warning("Réponse du LLM invalide")
            raise ChatbotInvalidResponseError() from exc
        if choice.finish_reason == "length":
            logger.warning("Réponse du LLM tronquée")
            raise ChatbotInvalidResponseError()
        return choice.message.content.strip()

    async def check_health(self) -> bool:
        """Contrôle le service sans demander de génération."""
        response = await self._request("GET", "/health")
        try:
            return _Health.model_validate_json(response.content).status == "ok"
        except ValidationError as exc:
            logger.warning("Réponse de santé du LLM invalide")
            raise ChatbotInvalidResponseError() from exc
