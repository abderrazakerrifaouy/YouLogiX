from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.api import DETAIL, PROTECTED, ResourceId
from app.core.dependencies import get_notification_service, require_roles
from app.core.identity import ActorContext, Role
from app.features.notifications.schema import (
    NotificationPage,
    NotificationParams,
    NotificationRead,
)
from app.features.notifications.service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"], responses=PROTECTED)
Sender = Annotated[ActorContext, Depends(require_roles(Role.SENDER))]
Service = Annotated[NotificationService, Depends(get_notification_service)]


@router.get(
    "",
    response_model=NotificationPage,
    status_code=200,
    response_description="Page des notifications.",
    operation_id="get_notifications",
    summary="Consulter mes notifications",
    description="Liste les notifications de l’expéditeur connecté. La consultation conserve leur état de lecture.",
)
def list_notifications(
    actor: Sender,
    params: Annotated[NotificationParams, Query()],
    service: Service,
) -> NotificationPage:
    """Retourne les notifications du profil courant."""
    return service.get_all(actor.profile_id, params)


@router.patch(
    "/{id}/read",
    response_model=NotificationRead,
    status_code=200,
    response_description="Notification avec sa date de première lecture.",
    responses=DETAIL,
    operation_id="patch_notifications_by_id_read",
    summary="Marquer une notification comme lue",
    description="Réservé à l’expéditeur concerné. Plusieurs appels conservent la première date de lecture.",
)
def read_notification(
    actor: Sender,
    notification_id: ResourceId,
    service: Service,
) -> NotificationRead:
    """Enregistre la première lecture."""
    return service.mark_as_read(notification_id, actor.profile_id)
