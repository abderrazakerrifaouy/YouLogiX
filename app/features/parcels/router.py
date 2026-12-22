from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response

from app.core.api import DETAIL, PROTECTED, WRITE, ResourceId
from app.core.dependencies import get_parcel_service, manager_only, require_roles
from app.core.identity import ActorContext, Role
from app.features.parcels.schema import (
    Assignment,
    DriverParcelRead,
    ParcelCreate,
    ParcelPage,
    ParcelParams,
    ParcelPatch,
    ParcelRead,
    SenderParcelRead,
    StatusChange,
    VisibleParcel,
)
from app.features.parcels.service import ParcelService

router = APIRouter(prefix="/parcels", tags=["Parcels"], responses=PROTECTED)
Service = Annotated[ParcelService, Depends(get_parcel_service)]
Reader = Annotated[
    ActorContext, Depends(require_roles(Role.MANAGER, Role.SENDER, Role.DRIVER))
]


@router.get(
    "",
    response_model=ParcelPage,
    status_code=200,
    response_description="Page des colis visibles.",
    operation_id="get_parcels",
    summary="Lister les colis visibles",
    description=(
        "Le gestionnaire voit tous les colis actifs ou livrés. L’expéditeur voit ses "
        "envois et le livreur ses affectations. "
        "Les filtres se cumulent sur ce périmètre."
    ),
)
def list_parcels(
    actor: Reader,
    params: Annotated[ParcelParams, Query()],
    service: Service,
) -> ParcelPage:
    """Retourne les envois accessibles au profil."""
    return service.get_page(params, actor)


@router.post(
    "",
    response_model=ParcelRead | SenderParcelRead,
    status_code=201,
    response_description="Envoi et historique initial enregistrés.",
    responses=WRITE,
    operation_id="post_parcels",
    summary="Créer un envoi",
    description=(
        "Le gestionnaire indique sender_id. L’expéditeur omet sender_id et priority. "
        "Fournir soit une fiche accessible avec recipient_id, soit les coordonnées "
        "du nouveau destinataire avec recipient. Le poids est exprimé en kilogrammes."
    ),
)
def create_parcel(
    actor: Annotated[ActorContext, Depends(require_roles(Role.MANAGER, Role.SENDER))],
    data: Annotated[
        ParcelCreate,
        Body(
            openapi_examples={
                "gestionnaire": {
                    "summary": "Envoi vers Safi pour un destinataire connu",
                    "value": {
                        "sender_id": 12,
                        "recipient_id": 31,
                        "zone_id": 3,
                        "description": "Deux livres",
                        "destination_city": "Safi",
                        "weight_kg": 1.25,
                        "priority": "normal",
                    },
                },
                "expediteur": {
                    "summary": "Nouveau destinataire à Rabat",
                    "value": {
                        "recipient": {
                            "first_name": "Nour",
                            "last_name": "Exemple",
                            "phone": "+212000000004",
                            "address": "8 rue Fictive, Rabat",
                        },
                        "zone_id": 4,
                        "description": "Cahiers",
                        "destination_city": "Rabat",
                        "weight_kg": 2.5,
                    },
                },
            }
        ),
    ],
    service: Service,
) -> VisibleParcel:
    """Crée une expédition selon le profil vérifié."""
    return service.create(data, actor=actor)


@router.get(
    "/{id}",
    response_model=VisibleParcel,
    status_code=200,
    response_description="Fiche du colis.",
    responses=DETAIL,
    operation_id="get_parcels_by_id",
    summary="Consulter un colis",
    description="Le gestionnaire voit la fiche complète. L’expéditeur voit ses envois sans identifiant du livreur. Le livreur voit ses affectations sans identifiants des contacts.",
)
def get_parcel(actor: Reader, parcel_id: ResourceId, service: Service) -> VisibleParcel:
    """Consulte la fiche du colis."""
    return service.get_by_id(parcel_id, actor=actor)


@router.patch(
    "/{id}",
    response_model=ParcelRead,
    status_code=200,
    response_description="Envoi corrigé.",
    responses=WRITE,
    dependencies=[manager_only],
    operation_id="patch_parcels_by_id",
    summary="Corriger un envoi avant collecte",
    description="Le gestionnaire peut corriger la description, le poids, la zone, la ville et la priorité. L’affectation et le statut ont des opérations dédiées.",
)
def update_parcel(
    parcel_id: ResourceId,
    data: Annotated[
        ParcelPatch, Body(examples=[{"weight_kg": 1.5, "priority": "high"}])
    ],
    service: Service,
) -> ParcelRead:
    """Corrige les informations logistiques."""
    return service.update(parcel_id, data)


@router.delete(
    "/{id}",
    response_model=None,
    status_code=204,
    response_description="Colis archivé.",
    responses=WRITE,
    dependencies=[manager_only],
    operation_id="delete_parcels_by_id",
    summary="Archiver un colis",
    description="Le gestionnaire peut archiver un colis créé sans livreur. Son journal reste consultable.",
)
def archive_parcel(parcel_id: ResourceId, service: Service) -> Response:
    """Archive l'envoi et conserve le journal."""
    service.delete(parcel_id)
    return Response(status_code=204)


@router.put(
    "/{id}/assignment",
    response_model=ParcelRead,
    status_code=200,
    response_description="Affectation enregistrée.",
    responses=WRITE,
    dependencies=[manager_only],
    operation_id="put_parcels_by_id_assignment",
    summary="Affecter ou remplacer le livreur",
    description="Le gestionnaire choisit un livreur de la zone du colis avant collecte. Le statut reste inchangé.",
)
def assign_driver(
    parcel_id: ResourceId, data: Assignment, service: Service
) -> ParcelRead:
    """Affecte le livreur demandé."""
    return service.assign_driver(parcel_id, data.driver_id)


@router.delete(
    "/{id}/assignment",
    response_model=None,
    status_code=204,
    response_description="Affectation retirée.",
    responses=WRITE,
    dependencies=[manager_only],
    operation_id="delete_parcels_by_id_assignment",
    summary="Retirer le livreur",
    description="Le gestionnaire peut retirer une affectation avant la collecte du colis.",
)
def unassign_driver(parcel_id: ResourceId, service: Service) -> Response:
    """Retire l'affectation sans modifier le statut."""
    service.assign_driver(parcel_id, None)
    return Response(status_code=204)


@router.patch(
    "/{id}/status",
    response_model=DriverParcelRead,
    status_code=200,
    response_description="Statut courant du colis.",
    responses=WRITE,
    operation_id="patch_parcels_by_id_status",
    summary="Enregistrer une étape de livraison",
    description=(
        "Seul le livreur affecté peut avancer d’une étape. Le parcours suit "
        "created → collected → in_stock → in_transit → delivered. "
        "Répéter le statut courant ne crée aucun événement supplémentaire."
    ),
)
def change_status(
    actor: Annotated[ActorContext, Depends(require_roles(Role.DRIVER))],
    parcel_id: ResourceId,
    data: StatusChange,
    service: Service,
) -> VisibleParcel:
    """Applique la transition au nom du livreur vérifié."""
    return service.change_status(parcel_id, data.status, actor=actor)
