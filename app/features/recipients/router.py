from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Response

from app.core.api import DETAIL, PROTECTED, WRITE, ResourceId
from app.core.dependencies import get_recipient_service, manager_only
from app.features.recipients.schema import (
    RecipientCreate,
    RecipientPage,
    RecipientPatch,
    RecipientRead,
)
from app.features.recipients.service import RecipientService
from app.shared.pagination import ContactParams

router = APIRouter(
    prefix="/recipients",
    tags=["Recipients"],
    dependencies=[manager_only],
    responses=PROTECTED,
)
Service = Annotated[RecipientService, Depends(get_recipient_service)]


@router.get(
    "",
    response_model=RecipientPage,
    status_code=200,
    response_description="Page des destinataires.",
    operation_id="get_recipients",
    summary="Lister les destinataires",
    description="Recherche par nom ou coordonnées, y compris les coordonnées partagées.",
)
def list_recipients(
    params: Annotated[ContactParams, Query()], service: Service
) -> RecipientPage:
    """Liste les destinataires pour le gestionnaire."""
    return service.get_page(params)


@router.post(
    "",
    response_model=RecipientRead,
    status_code=201,
    response_description="Fiche créée.",
    responses=WRITE,
    operation_id="post_recipients",
    summary="Créer un destinataire",
    description="Crée une fiche réutilisable pour plusieurs envois.",
)
def create_recipient(
    data: Annotated[
        RecipientCreate,
        Body(
            examples=[
                {
                    "first_name": "Yassine",
                    "last_name": "Fictif",
                    "phone": "+212000000002",
                    "address": "4 rue Exemple, Safi",
                }
            ]
        ),
    ],
    service: Service,
) -> RecipientRead:
    """Crée un destinataire."""
    return service.create(data)


@router.get(
    "/{id}",
    response_model=RecipientRead,
    status_code=200,
    response_description="Fiche demandée.",
    responses=DETAIL,
    operation_id="get_recipients_by_id",
    summary="Consulter un destinataire",
    description="Retourne le destinataire correspondant à l’identifiant fourni.",
)
def get_recipient(recipient_id: ResourceId, service: Service) -> RecipientRead:
    """Consulte un destinataire."""
    return service.get_by_id(recipient_id)


@router.patch(
    "/{id}",
    response_model=RecipientRead,
    status_code=200,
    response_description="Fiche mise à jour.",
    responses=WRITE,
    operation_id="patch_recipients_by_id",
    summary="Modifier un destinataire",
    description="Met à jour seulement les coordonnées fournies.",
)
def update_recipient(
    recipient_id: ResourceId,
    data: Annotated[
        RecipientPatch, Body(examples=[{"address": "7 rue Fictive, Marrakech"}])
    ],
    service: Service,
) -> RecipientRead:
    """Modifie un destinataire."""
    return service.update(recipient_id, data)


@router.delete(
    "/{id}",
    response_model=None,
    status_code=204,
    response_description="Fiche supprimée.",
    responses=WRITE,
    operation_id="delete_recipients_by_id",
    summary="Supprimer un destinataire",
    description="La fiche doit être libre de tout colis, y compris archivé.",
)
def delete_recipient(recipient_id: ResourceId, service: Service) -> Response:
    """Supprime un destinataire sans renvoyer de contenu."""
    service.delete(recipient_id)
    return Response(status_code=204)
