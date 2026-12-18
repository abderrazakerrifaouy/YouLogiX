from app.features.notifications.model import Notification
from app.features.notifications.schema import NotificationRead


def to_read(notification: Notification) -> NotificationRead:
    """Expose le message et ses dates de création et de lecture."""
    return NotificationRead.model_validate(notification, from_attributes=True)
