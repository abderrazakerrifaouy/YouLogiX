from app.core.errors import NotificationNotFoundError
from app.core.logging import get_logger
from app.features.notifications.mapper import to_read
from app.features.notifications.repository import NotificationRepository
from app.features.notifications.schema import (
    NotificationPage,
    NotificationParams,
    NotificationRead,
)
from app.shared.transaction import transaction

logger = get_logger(__name__)


class NotificationService:
    def __init__(self, notifications: NotificationRepository) -> None:
        self.notifications = notifications

    def get_all(self, sender_id: int, params: NotificationParams) -> NotificationPage:
        """Filtre la page et le total par expéditeur et état de lecture."""
        is_read = False if params.unread else None
        rows = self.notifications.get_by_sender_id(
            sender_id, is_read=is_read, **params.options()
        )
        return NotificationPage.build(
            params,
            [to_read(row) for row in rows],
            lambda: self.notifications.count_by_sender_id(sender_id, is_read=is_read),
        )

    def get_by_id(self, notification_id: int, sender_id: int) -> NotificationRead:
        """Masque les notifications qui appartiennent à un autre profil."""
        row = self.notifications.get_by_id_and_sender_id(notification_id, sender_id)
        if row is None:
            raise NotificationNotFoundError()
        return to_read(row)

    def mark_as_read(self, notification_id: int, sender_id: int) -> NotificationRead:
        """Préserve la date de première lecture, même en cas de répétition."""
        with transaction(self.notifications.session):
            row = self.notifications.mark_as_read(notification_id, sender_id)
            if row is None:
                raise NotificationNotFoundError()
            result = to_read(row)
        logger.info("Notification marquée comme lue")
        return result
