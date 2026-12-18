"""Assemblage des services avec la session de la requête."""

from collections.abc import AsyncIterator
from typing import Annotated

import httpx
from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import LLMSettings, get_llm_settings
from app.core.database import get_db
from app.features.chatbot.client import LLMClient
from app.features.chatbot.service import ChatbotService
from app.features.drivers.repository import DriverRepository
from app.features.drivers.service import DriverService
from app.features.notifications.repository import NotificationRepository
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
