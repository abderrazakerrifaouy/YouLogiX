from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response

from app.core.api import DETAIL, PROTECTED, WRITE, ResourceId
from app.core.dependencies import get_sender_service, manager_only
from app.features.senders.schema import (
    SenderCreate,
    SenderPage,
    SenderPatch,
    SenderRead,
)
from app.features.senders.service import SenderService
from app.shared.pagination import ContactParams

router = APIRouter(
    prefix="/senders",
    tags=["Senders"],
    dependencies=[manager_only],
    responses=PROTECTED,
)
Service = Annotated[SenderService, Depends(get_sender_service)]


@router.get(
    "",
    response_model=SenderPage,
    status_code=200,
    response_description="Page des expéditeurs.",
    operation_id="get_senders",
    summary="Lister les expéditeurs",
    description="Recherche par nom, téléphone ou adresse électronique.",
)
def list_senders(
    params: Annotated[ContactParams, Query()], service: Service
) -> SenderPage:
    """Liste les expéditeurs pour le gestionnaire."""
    return service.get_page(params)


@router.post(
    "",
    response_model=SenderRead,
    status_code=201,
    response_description="Fiche créée.",
    responses=WRITE,
    operation_id="post_senders",
    summary="Créer un expéditeur",
    description="Enregistre les coordonnées utilisées pour les expéditions.",
)
def create_sender(
    data: Annotated[
        SenderCreate,
        Body(
            examples=[
                {
                    "first_name": "Salma",
                    "last_name": "Exemple",
                    "phone": "+212000000001",
                    "email": "salma@example.org",
                    "address": "12 rue Exemple, Casablanca",
                }
            ]
        ),
    ],
    service: Service,
) -> SenderRead:
    """Crée un expéditeur."""
    return service.create(data)


@router.get(
    "/{id}",
    response_model=SenderRead,
    status_code=200,
    response_description="Fiche demandée.",
    responses=DETAIL,
    operation_id="get_senders_by_id",
    summary="Consulter un expéditeur",
    description="Retourne l’expéditeur correspondant à l’identifiant fourni.",
)
def get_sender(sender_id: ResourceId, service: Service) -> SenderRead:
    """Consulte un expéditeur."""
    return service.get_by_id(sender_id)


@router.patch(
    "/{id}",
    response_model=SenderRead,
    status_code=200,
    response_description="Fiche mise à jour.",
    responses=WRITE,
    operation_id="patch_senders_by_id",
    summary="Modifier un expéditeur",
    description="Corrige uniquement les champs transmis. Un e-mail nul efface cette adresse.",
)
def update_sender(
    sender_id: ResourceId,
    data: Annotated[
        SenderPatch, Body(examples=[{"address": "3 avenue Fictive, Rabat"}])
    ],
    service: Service,
) -> SenderRead:
    """Modifie un expéditeur."""
    return service.update(sender_id, data)


@router.delete(
    "/{id}",
    response_model=None,
    status_code=204,
    response_description="Fiche supprimée.",
    responses=WRITE,
    operation_id="delete_senders_by_id",
    summary="Supprimer un expéditeur",
    description="Un envoi, même archivé, protège la fiche contre la suppression.",
)
def delete_sender(sender_id: ResourceId, service: Service) -> Response:
    """Supprime un expéditeur sans renvoyer de contenu."""
    service.delete(sender_id)
    return Response(status_code=204)
