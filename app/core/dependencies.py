"""Assemblage des services avec la session de la requête."""

from collections.abc import AsyncIterator, Callable
from typing import Annotated

import httpx
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import LLMSettings, get_llm_settings
from app.core.database import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.identity import ActorContext, Role
from app.core.security import AccessClaims, decode_access_token
from app.features.auth.repository import UserRepository
from app.features.auth.schema import UserRead
from app.features.auth.service import AuthService
from app.features.chatbot.client import LLMClient
from app.features.chatbot.service import ChatbotService
from app.features.drivers.repository import DriverRepository
from app.features.drivers.service import DriverService
from app.features.notifications.repository import NotificationRepository
from app.features.notifications.service import NotificationService
from app.features.parcels.repository import ParcelRepository
from app.features.parcels.service import ParcelService
from app.features.recipients.repository import RecipientRepository
from app.features.recipients.service import RecipientService
from app.features.senders.repository import SenderRepository
from app.features.senders.service import SenderService
from app.features.tracking.repository import StatusHistoryRepository
from app.features.tracking.service import StatusHistoryService
from app.features.zones.repository import ZoneRepository
from app.features.zones.service import ZoneService

Database = Annotated[Session, Depends(get_db)]

bearer = HTTPBearer(
    scheme_name="bearerAuth",
    auto_error=False,
    bearerFormat="JWT",
    description="Coller uniquement access_token obtenu via POST /api/v1/auth/login.",
)


def get_auth_service(db: Database) -> AuthService:
    return AuthService(UserRepository(db), SenderRepository(db), DriverRepository(db))


def get_token_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> AccessClaims:
    if credentials is None:
        raise UnauthorizedError()
    return decode_access_token(credentials.credentials)


def get_current_user(
    claims: Annotated[AccessClaims, Depends(get_token_claims)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRead:
    return service.get_current_user(claims)


def get_current_actor(
    user: Annotated[UserRead, Depends(get_current_user)],
) -> ActorContext:
    return ActorContext(role=user.role, profile_id=user.profile_id)


def require_roles(*allowed: Role) -> Callable[[ActorContext], ActorContext]:
    """Restreint l'opération aux rôles admis par le contrat."""

    def check(
        actor: Annotated[ActorContext, Depends(get_current_actor)],
    ) -> ActorContext:
        if actor.role not in allowed:
            raise ForbiddenError()
        return actor

    return check


manager_only = Depends(require_roles(Role.MANAGER))


def get_notification_service(db: Database) -> NotificationService:
    """Construit le service de consultation des notifications."""
    return NotificationService(NotificationRepository(db))


def get_zone_service(db: Database) -> ZoneService:
    """Construit le service des zones."""
    return ZoneService(ZoneRepository(db))


def get_sender_service(db: Database) -> SenderService:
    """Construit le service des expéditeurs."""
    return SenderService(SenderRepository(db))


def get_recipient_service(db: Database) -> RecipientService:
    """Construit le service des destinataires."""
    return RecipientService(RecipientRepository(db))


def get_driver_service(db: Database) -> DriverService:
    """Construit le service des livreurs."""
    return DriverService(
        DriverRepository(db), ZoneRepository(db), StatusHistoryRepository(db)
    )


def get_status_history_service(db: Database) -> StatusHistoryService:
    """Construit le journal des colis."""
    return StatusHistoryService(StatusHistoryRepository(db), ParcelRepository(db))


def get_parcel_service(db: Database) -> ParcelService:
    """Partage la session entre tous les participants à l'expédition."""
    return ParcelService(
        parcels=ParcelRepository(db),
        senders=SenderRepository(db),
        recipients=RecipientRepository(db),
        zones=ZoneRepository(db),
        drivers=DriverRepository(db),
        history=get_status_history_service(db),
        notifications=NotificationRepository(db),
    )


async def get_llm_client(
    settings: Annotated[LLMSettings, Depends(get_llm_settings)],
) -> AsyncIterator[LLMClient]:
    """Ferme le client HTTP à la fin de la requête."""
    async with httpx.AsyncClient(
        base_url=str(settings.base_url), timeout=settings.timeout, trust_env=False
    ) as http:
        yield LLMClient(http, settings.model)


def get_chatbot_service(
    client: Annotated[LLMClient, Depends(get_llm_client)],
) -> ChatbotService:
    """Construit le support sans accès à la base."""
    return ChatbotService(client)
