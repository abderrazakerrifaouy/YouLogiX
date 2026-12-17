from typing import Unpack

from sqlalchemy import Select, func, select, update

from app.core.models import Notification
from app.shared.base_repository import AppendRepository, PageOptions


class NotificationRepository(AppendRepository[Notification]):
    model = Notification
    sort_fields = ("id", "created_at")

    def _for_sender(
        self, sender_id: int, is_read: bool | None = None
    ) -> Select[tuple[Notification]]:
        query = select(Notification).where(Notification.sender_id == sender_id)
        if is_read is True:
            return query.where(Notification.read_at.is_not(None))
        if is_read is False:
            return query.where(Notification.read_at.is_(None))
        return query

    def get_by_sender_id(
        self,
        sender_id: int,
        *,
        is_read: bool | None = None,
        **page: Unpack[PageOptions],
    ) -> list[Notification]:
        return self._page(self._for_sender(sender_id, is_read), **page)

    def get_by_id_and_sender_id(
        self, notification_id: int, sender_id: int
    ) -> Notification | None:
        query = self._for_sender(sender_id).where(
            Notification.id == notification_id
        )
        return self.session.scalar(query)

    def get_unread_by_sender_id(
        self, sender_id: int, **page: Unpack[PageOptions]
    ) -> list[Notification]:
        return self.get_by_sender_id(sender_id, is_read=False, **page)

    def count_by_sender_id(
        self, sender_id: int, *, is_read: bool | None = None
    ) -> int:
        return self._count(self._for_sender(sender_id, is_read))

    def count_unread_by_sender_id(self, sender_id: int) -> int:
        return self.count_by_sender_id(sender_id, is_read=False)

    def get_by_parcel_id(
        self, parcel_id: int, **page: Unpack[PageOptions]
    ) -> list[Notification]:
        query = select(Notification).where(Notification.parcel_id == parcel_id)
        return self._page(query, **page)

    def count_by_parcel_id(self, parcel_id: int) -> int:
        return self._count(
            select(Notification).where(Notification.parcel_id == parcel_id)
        )

    def get_by_history_id(self, history_id: int) -> Notification | None:
        query = select(Notification).where(
            Notification.history_id == history_id
        )
        return self.session.execute(query).scalar_one_or_none()

    def mark_as_read(
        self, notification_id: int, sender_id: int
    ) -> Notification | None:
        """Preserve the first read time even under concurrent requests."""
        statement = (
            update(Notification)
            .where(
                Notification.id == notification_id,
                Notification.sender_id == sender_id,
            )
            .values(read_at=func.coalesce(Notification.read_at, func.now()))
            .returning(Notification)
            .execution_options(populate_existing=True)
        )
        return self.session.scalar(statement)
