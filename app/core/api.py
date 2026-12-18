"""Paramètres et réponses HTTP communs aux routes de YouLogiX."""

from typing import Annotated, Any

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field

ResourceId = Annotated[
    int,
    Path(
        alias="id",
        ge=1,
        le=2**63 - 1,
        description="Identifiant de la ressource, attribué lors de sa création.",
        examples=[42],
    ),
]


class Error(BaseModel):
    """Erreur publique corrélée aux journaux par request_id."""

    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=60, examples=["PARCEL_NOT_FOUND"])
    message: str = Field(min_length=1, max_length=400, examples=["Colis introuvable."])
    request_id: str = Field(min_length=1, max_length=80, examples=["req-demo-0042"])


ERRORS = {
    401: "Identifiants incorrects ou jeton absent, invalide ou expiré.",
    403: "Action interdite à ce rôle.",
    404: "Ressource absente ou non visible.",
    409: "Conflit avec l’état actuel de la ressource.",
    422: "Paramètres ou corps de requête invalides.",
    500: "Erreur interne.",
    502: "Réponse du modèle invalide.",
    503: "Service de support indisponible.",
    504: "Délai de réponse du modèle dépassé.",
}


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    """Décrit les erreurs produites par les handlers centralisés."""
    responses: dict[int | str, dict[str, Any]] = {
        code: {"model": Error, "description": ERRORS[code]} for code in codes
    }
    if 401 in responses:
        responses[401]["headers"] = {
            "WWW-Authenticate": {"schema": {"type": "string", "example": "Bearer"}}
        }
    return responses


PROTECTED = errors(401, 403, 422, 500)
DETAIL = errors(404)
WRITE = errors(404, 409)
