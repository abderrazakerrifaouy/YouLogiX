from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.pagination import Page, PageParams
from app.shared.schema import Identifier


class NotificationRead(BaseModel):
    """Notification sans identifiants internes de profil et d'événement."""

    model_config = ConfigDict(extra="forbid")
    id: Identifier
    parcel_id: Identifier
    message: str = Field(
        min_length=1, max_length=250, examples=["Le colis 42 est en transit."]
    )
    created_at: datetime
    read_at: datetime | None


class NotificationParams(PageParams):
    sort: Literal["id", "created_at"] = Field(
        default="id", description="Trier par identifiant ou date."
    )
    unread: bool = Field(
        default=False, description="Limiter aux notifications non lues."
    )


class NotificationPage(Page[NotificationRead]):
    """Page de notifications du seul expéditeur connecté."""
