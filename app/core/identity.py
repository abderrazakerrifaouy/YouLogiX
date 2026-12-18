"""Identité applicative fournie exclusivement par une source de confiance."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.shared.schema import Identifier


class Role(StrEnum):
    MANAGER = "manager"
    DRIVER = "driver"
    SENDER = "sender"
    RECIPIENT = "recipient"


class ActorContext(BaseModel):
    """Rôle et identifiant de profil vérifiés côté serveur."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    role: Role
    profile_id: Identifier
