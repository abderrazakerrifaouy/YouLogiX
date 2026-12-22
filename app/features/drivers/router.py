from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response

from app.core.api import DETAIL, PROTECTED, WRITE, ResourceId
from app.core.dependencies import get_auth_service, get_driver_service, manager_only
from app.features.auth.schema import (
    AccountCreate,
    DriverAccountPatch,
    DriverAccountRead,
)
from app.features.auth.service import AuthService
from app.features.drivers.schema import (
    DriverCreate,
    DriverPage,
    DriverParams,
    DriverPatch,
    DriverRead,
)
from app.features.drivers.service import DriverService

router = APIRouter(
    prefix="/drivers",
    tags=["Drivers"],
    dependencies=[manager_only],
    responses=PROTECTED,
)
Service = Annotated[DriverService, Depends(get_driver_service)]
Accounts = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/{id}/account",
    response_model=DriverAccountRead,
    status_code=201,
    responses=WRITE,
    operation_id="create_driver_account",
    summary="Créer un compte livreur",
    description="Le gestionnaire associe un compte actif à une fiche livreur existante et sans compte.",
)
def create_driver_account(
    driver_id: ResourceId, data: AccountCreate, service: Accounts
) -> DriverAccountRead:
    return service.create_driver_account(driver_id, data)


@router.patch(
    "/{id}/account",
    response_model=DriverAccountRead,
    responses=DETAIL,
    operation_id="set_driver_active",
    summary="Activer ou désactiver un compte livreur",
    description="La désactivation révoque les jetons du livreur, même après réactivation.",
)
def set_driver_active(
    driver_id: ResourceId, data: DriverAccountPatch, service: Accounts
) -> DriverAccountRead:
    return service.set_driver_active(driver_id, data.is_active)


@router.get(
    "",
    response_model=DriverPage,
    status_code=200,
    response_description="Page des livreurs.",
    operation_id="get_drivers",
    summary="Lister les livreurs",
    description="Recherche sur les fiches des livreurs et filtre par zone de livraison.",
)
def list_drivers(
    params: Annotated[DriverParams, Query()], service: Service
) -> DriverPage:
    """Liste les livreurs pour le gestionnaire."""
    return service.get_page(params)


@router.post(
    "",
    response_model=DriverRead,
    status_code=201,
    response_description="Fiche créée.",
    responses=WRITE,
    operation_id="post_drivers",
    summary="Créer un livreur",
    description="La zone affectée au livreur doit déjà exister.",
)
def create_driver(
    data: Annotated[
        DriverCreate,
        Body(
            examples=[
                {
                    "first_name": "Amal",
                    "last_name": "Exemple",
                    "phone": "+212000000003",
                    "vehicle": "Fourgon",
                    "zone_id": 1,
                }
            ]
        ),
    ],
    service: Service,
) -> DriverRead:
    """Crée un livreur."""
    return service.create(data)


@router.get(
    "/{id}",
    response_model=DriverRead,
    status_code=200,
    response_description="Fiche demandée.",
    responses=DETAIL,
    operation_id="get_drivers_by_id",
    summary="Consulter un livreur",
    description="Retourne le livreur correspondant à l’identifiant fourni.",
)
def get_driver(driver_id: ResourceId, service: Service) -> DriverRead:
    """Consulte un livreur."""
    return service.get_by_id(driver_id)


@router.patch(
    "/{id}",
    response_model=DriverRead,
    status_code=200,
    response_description="Fiche mise à jour.",
    responses=WRITE,
    operation_id="patch_drivers_by_id",
    summary="Modifier un livreur",
    description="Le changement de zone est bloqué si le livreur a des colis actifs.",
)
def update_driver(
    driver_id: ResourceId,
    data: Annotated[DriverPatch, Body(examples=[{"vehicle": "Utilitaire"}])],
    service: Service,
) -> DriverRead:
    """Modifie un livreur."""
    return service.update(driver_id, data)


@router.delete(
    "/{id}",
    response_model=None,
    status_code=204,
    response_description="Fiche supprimée.",
    responses=WRITE,
    operation_id="delete_drivers_by_id",
    summary="Supprimer un livreur",
    description="La suppression protège les références des colis et du journal.",
)
def delete_driver(driver_id: ResourceId, service: Service) -> Response:
    """Supprime un livreur sans renvoyer de contenu."""
    service.delete(driver_id)
    return Response(status_code=204)
