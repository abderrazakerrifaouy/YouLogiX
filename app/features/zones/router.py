from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response

from app.core.api import DETAIL, PROTECTED, WRITE, ResourceId
from app.core.dependencies import get_zone_service, manager_only
from app.features.zones.schema import (
    ZoneCreate,
    ZonePage,
    ZoneParams,
    ZonePatch,
    ZoneRead,
)
from app.features.zones.service import ZoneService

router = APIRouter(
    prefix="/zones", tags=["Zones"], dependencies=[manager_only], responses=PROTECTED
)
Service = Annotated[ZoneService, Depends(get_zone_service)]


@router.get(
    "",
    response_model=ZonePage,
    status_code=200,
    response_description="Page des zones.",
    operation_id="get_zones",
    summary="Lister les zones",
    description="Recherche sur le nom et le code postal, avec tri stable.",
)
def list_zones(params: Annotated[ZoneParams, Query()], service: Service) -> ZonePage:
    """Liste les zones pour le gestionnaire."""
    return service.get_page(params)


@router.post(
    "",
    response_model=ZoneRead,
    status_code=201,
    response_description="Fiche créée.",
    responses=WRITE,
    operation_id="post_zones",
    summary="Créer une zone",
    description="Le couple nom et code postal doit être unique.",
)
def create_zone(
    data: Annotated[
        ZoneCreate, Body(examples=[{"name": "Safi Centre", "postal_code": "46000"}])
    ],
    service: Service,
) -> ZoneRead:
    """Crée une zone."""
    return service.create(data)


@router.get(
    "/{id}",
    response_model=ZoneRead,
    status_code=200,
    response_description="Fiche demandée.",
    responses=DETAIL,
    operation_id="get_zones_by_id",
    summary="Consulter une zone",
    description="Retourne la zone correspondant à l’identifiant fourni.",
)
def get_zone(zone_id: ResourceId, service: Service) -> ZoneRead:
    """Consulte une zone."""
    return service.get_by_id(zone_id)


@router.patch(
    "/{id}",
    response_model=ZoneRead,
    status_code=200,
    response_description="Fiche mise à jour.",
    responses=WRITE,
    operation_id="patch_zones_by_id",
    summary="Modifier une zone",
    description="Les champs absents sont conservés. Le couple final reste unique.",
)
def update_zone(
    zone_id: ResourceId,
    data: Annotated[ZonePatch, Body(examples=[{"name": "Safi Port"}])],
    service: Service,
) -> ZoneRead:
    """Modifie une zone."""
    return service.update(zone_id, data)


@router.delete(
    "/{id}",
    response_model=None,
    status_code=204,
    response_description="Fiche supprimée.",
    responses=WRITE,
    operation_id="delete_zones_by_id",
    summary="Supprimer une zone",
    description="Suppression possible uniquement sans colis ni livreur rattaché.",
)
def delete_zone(zone_id: ResourceId, service: Service) -> Response:
    """Supprime une zone sans renvoyer de contenu."""
    service.delete(zone_id)
    return Response(status_code=204)
