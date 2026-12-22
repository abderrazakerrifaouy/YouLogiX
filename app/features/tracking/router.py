from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.api import DETAIL, PROTECTED, ResourceId, errors
from app.core.dependencies import (
    get_parcel_service,
    get_status_history_service,
    manager_only,
    require_roles,
)
from app.core.identity import ActorContext, Role
from app.features.parcels.service import ParcelService
from app.features.tracking.schema import HistoryList, PublicParcelStatus, TrackingRead
from app.features.tracking.service import StatusHistoryService

router = APIRouter(prefix="/parcels", tags=["Tracking"], responses=PROTECTED)
public_router = APIRouter(prefix="/public/colis", tags=["Tracking"])


@public_router.get(
    "/{id}/statut",
    response_model=PublicParcelStatus,
    responses=errors(404, 422, 500),
    operation_id="get_public_parcel_status",
    summary="Consulter le statut public",
    description="Sans compte, retourne le dernier statut enregistré, sa date et la ville de destination.",
)
def public_status(
    parcel_id: ResourceId,
    service: Annotated[StatusHistoryService, Depends(get_status_history_service)],
) -> PublicParcelStatus:
    return service.get_public_status(parcel_id)


@router.get(
    "/{id}/tracking",
    response_model=TrackingRead,
    status_code=200,
    response_description="Étapes visibles du colis.",
    responses=DETAIL,
    operation_id="get_parcels_by_id_tracking",
    summary="Suivre un colis",
    description="Le gestionnaire et l’expéditeur de l’envoi voient les étapes horodatées sans les coordonnées des tiers.",
)
def track_parcel(
    actor: Annotated[ActorContext, Depends(require_roles(Role.MANAGER, Role.SENDER))],
    parcel_id: ResourceId,
    service: Annotated[ParcelService, Depends(get_parcel_service)],
) -> TrackingRead:
    """Retourne le suivi limité au colis visible."""
    return service.get_tracking(parcel_id, actor=actor)


@router.get(
    "/{id}/history",
    response_model=HistoryList,
    status_code=200,
    response_description="Historique chronologique complet.",
    responses=DETAIL,
    dependencies=[manager_only],
    operation_id="get_parcels_by_id_history",
    summary="Consulter le journal complet",
    description="Le gestionnaire consulte les cinq événements au maximum, du plus ancien au plus récent, y compris après archivage.",
)
def parcel_history(
    parcel_id: ResourceId,
    service: Annotated[StatusHistoryService, Depends(get_status_history_service)],
) -> HistoryList:
    """Consulte le journal détaillé en lecture seule."""
    return HistoryList(items=service.get_by_parcel_id(parcel_id))
