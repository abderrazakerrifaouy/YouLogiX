from sqlalchemy import select

from app.core.models import StatusHistory
from app.shared.base_repository import AppendRepository, Direction


class StatusHistoryRepository(AppendRepository[StatusHistory]):
    model = StatusHistory
    sort_fields = ("changed_at",)

    def get_all(
        self, *, limit: int = 20, offset: int = 0, direction: Direction = "asc"
    ) -> list[StatusHistory]:
        """Liste les événements de tous les colis par date."""
        return self._page(
            select(StatusHistory),
            limit=limit,
            offset=offset,
            sort="changed_at",
            direction=direction,
        )

    def get_by_parcel_id(
        self,
        parcel_id: int,
        *,
        limit: int = 20,
        offset: int = 0,
        direction: Direction = "asc",
    ) -> list[StatusHistory]:
        query = select(StatusHistory).where(
            StatusHistory.parcel_id == parcel_id
        )
        return self._page(
            query,
            limit=limit,
            offset=offset,
            sort="changed_at",
            direction=direction,
        )

    def get_latest_status(self, parcel_id: int) -> StatusHistory | None:
        events = self.get_by_parcel_id(parcel_id, limit=1, direction="desc")
        return events[0] if events else None

    def get_by_driver_id(
        self,
        driver_id: int,
        *,
        limit: int = 20,
        offset: int = 0,
        direction: Direction = "asc",
    ) -> list[StatusHistory]:
        query = select(StatusHistory).where(
            StatusHistory.driver_id == driver_id
        )
        return self._page(
            query,
            limit=limit,
            offset=offset,
            sort="changed_at",
            direction=direction,
        )

    def exists_by_parcel_and_status(
        self, parcel_id: int, status: str
    ) -> bool:
        query = select(StatusHistory).where(
            StatusHistory.parcel_id == parcel_id,
            StatusHistory.new_status == status,
        )
        return self._exists(query)

    def count_by_parcel_id(self, parcel_id: int) -> int:
        return self._count(
            select(StatusHistory).where(StatusHistory.parcel_id == parcel_id)
        )

    def count_by_driver_id(self, driver_id: int) -> int:
        return self._count(
            select(StatusHistory).where(StatusHistory.driver_id == driver_id)
        )
