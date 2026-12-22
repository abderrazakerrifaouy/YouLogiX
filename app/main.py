from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

from app.core.api import errors
from app.core.config import get_jwt_settings
from app.core.handlers import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.features.auth.router import router as auth
from app.features.chatbot.router import router as chatbot
from app.features.drivers.router import router as drivers
from app.features.notifications.router import router as notifications
from app.features.parcels.router import router as parcels
from app.features.recipients.router import router as recipients
from app.features.senders.router import router as senders
from app.features.tracking.router import public_router
from app.features.tracking.router import router as tracking
from app.features.zones.router import router as zones


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    get_jwt_settings()
    yield


configure_logging()
app = FastAPI(
    lifespan=lifespan,
    title="YouLogiX",
    version="2.0.0",
    description=(
        "Gestion logistique de l’enregistrement d’un colis à sa remise au destinataire. "
        "Les listes sont paginées et les erreurs incluent un identifiant de requête.\n\n"
        "Accès public à la santé, l’inscription expéditeur, la connexion, "
        "la consultation du statut et au chatbot. Exécuter POST /api/v1/auth/login, puis "
        "coller uniquement access_token dans **Authorize**. Un jeton absent ou "
        "invalide produit une erreur 401, un rôle interdit une erreur 403."
    ),
    openapi_tags=[
        {"name": "Health", "description": "Disponibilité du processus API."},
        {
            "name": "Authentication",
            "description": "Inscription expéditeur, connexion JWT, profil et mot de passe.",
        },
        {
            "name": "Zones",
            "description": "Secteurs et codes postaux gérés par le gestionnaire.",
        },
        {
            "name": "Senders",
            "description": "Fiches expéditeurs réservées au gestionnaire.",
        },
        {
            "name": "Recipients",
            "description": "Fiches destinataires réservées au gestionnaire.",
        },
        {
            "name": "Drivers",
            "description": "Livreurs, comptes, véhicules et zones gérés par le gestionnaire.",
        },
        {
            "name": "Parcels",
            "description": "Enregistrement, affectation et livraison des envois.",
        },
        {
            "name": "Tracking",
            "description": "Suivi limité et journal détaillé des étapes.",
        },
        {"name": "Notifications", "description": "Messages internes de l’expéditeur."},
        {
            "name": "Chatbot",
            "description": "Assistance générale sur les expéditions et la réception.",
        },
    ],
)
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)
api = APIRouter(prefix="/api/v1")


class Health(BaseModel):
    status: Literal["ok"]


@api.get(
    "/health",
    tags=["Health"],
    operation_id="get_health",
    response_model=Health,
    status_code=200,
    response_description="Le processus API répond.",
    responses=errors(500),
    summary="Vérifier la disponibilité de l’API",
    description="Contrôle public du processus, sans accès à la base de données ni au modèle.",
)
def get_health() -> Health:
    """Confirme que le processus répond."""
    return Health(status="ok")


for router in (
    auth,
    zones,
    senders,
    recipients,
    drivers,
    parcels,
    tracking,
    public_router,
    notifications,
    chatbot,
):
    api.include_router(router)

app.include_router(api)
