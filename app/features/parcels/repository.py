from datetime import datetime
from typing import ClassVar, TypedDict, Unpack

from sqlalchemy import Select, func, select, update

from app.core.models import Parcel
from app.shared.base_repository import (
    Direction,
    EditableRepository,
    PageOptions,
    contains_pattern,
)


class ParcelScope(TypedDict, total=False):
    sender_id: int
    driver_id: int


class ParcelFilters(ParcelScope, total=False):
    parcel_id: int
    recipient_id: int
    zone_id: int
    status: str
    priority: str
    destination_city: str
    created_from: datetime
    created_to: datetime
    include_archived: bool


class ParcelPage(PageOptions, total=False):
    include_archived: bool


class ParcelRepository(EditableRepository[Parcel]):
    model = Parcel
    sort_fields = ("id", "created_at", "weight_kg")
    writable_fields = frozenset(
        {
            "description",
            "weight_kg",
            "zone_id",
            "destination_city",
            "priority",
            "driver_id",
            "status",
        }
    )
    _exact_filters: ClassVar = {
        "parcel_id": Parcel.id,
        "sender_id": Parcel.sender_id,
        "recipient_id": Parcel.recipient_id,
        "driver_id": Parcel.driver_id,
        "zone_id": Parcel.zone_id,
        "status": Parcel.status,
        "priority": Parcel.priority,
        "destination_city": Parcel.destination_city,
    }

    def _query(
        self, q: str | None = None, **filters: Unpack[ParcelFilters]
    ) -> Select[tuple[Parcel]]:
        """Match a literal description and a half-open creation interval."""
        query = select(Parcel)
        if filters.pop("include_archived", False) is not True:
            query = query.where(Parcel.archived_at.is_(None))

        if q:
            query = query.where(
                Parcel.description.ilike(contains_pattern(q), escape="/")
            )
        if start := filters.pop("created_from", None):
            query = query.where(Parcel.created_at >= start)
        if end := filters.pop("created_to", None):
            query = query.where(Parcel.created_at < end)
        for name, value in filters.items():
            if name not in self._exact_filters:
                raise ValueError("Unsupported parcel filter")
            query = query.where(self._exact_filters[name] == value)
        return query

    def get_by_id(
        self,
        entity_id: int,
        *,
        include_archived: bool = False,
        **scope: Unpack[ParcelScope],
    ) -> Parcel | None:
        query = self._query(
            parcel_id=entity_id, include_archived=include_archived, **scope
        )
        return self.session.scalar(query)

    def lock_by_id(
        self,
        parcel_id: int,
        *,
        include_archived: bool = False,
        **scope: Unpack[ParcelScope],
    ) -> Parcel | None:
        query = self._query(
            parcel_id=parcel_id, include_archived=include_archived, **scope
        )
        return self._lock(query)

    def exists(self, parcel_id: int, *, include_archived: bool = False) -> bool:
        query = self._query(parcel_id=parcel_id, include_archived=include_archived)
        return self._exists(query)

    def exists_for_contacts(self, sender_id: int, recipient_id: int) -> bool:
        """Vérifie le lien entre deux fiches sans compter tous leurs envois."""
        return self._exists(self._query(sender_id=sender_id, recipient_id=recipient_id))

    def search(
        self,
        q: str | None = None,
        *,
        limit: int = 20,
        offset: int = 0,
        sort: str = "id",
        direction: Direction = "desc",
        **filters: Unpack[ParcelFilters],
    ) -> list[Parcel]:
        return self._page(
            self._query(q, **filters),
            limit=limit,
            offset=offset,
            sort=sort,
            direction=direction,
        )

    get_all = search

    def count(self, q: str | None = None, **filters: Unpack[ParcelFilters]) -> int:
        return self._count(self._query(q, **filters))

    def archive(self, parcel_id: int) -> Parcel | None:
        statement = (
            update(Parcel)
            .where(Parcel.id == parcel_id, Parcel.archived_at.is_(None))
            .values(archived_at=func.now())
            .returning(Parcel)
            .execution_options(populate_existing=True)
        )
        return self.session.scalar(statement)

    def get_by_sender_id(
        self, sender_id: int, **page: Unpack[ParcelPage]
    ) -> list[Parcel]:
        return self.search(sender_id=sender_id, **page)

    def get_by_recipient_id(
        self, recipient_id: int, **page: Unpack[ParcelPage]
    ) -> list[Parcel]:
        return self.search(recipient_id=recipient_id, **page)

    def get_by_driver_id(
        self, driver_id: int, **page: Unpack[ParcelPage]
    ) -> list[Parcel]:
        return self.search(driver_id=driver_id, **page)

    def get_by_zone_id(self, zone_id: int, **page: Unpack[ParcelPage]) -> list[Parcel]:
        return self.search(zone_id=zone_id, **page)

    def get_by_status(self, status: str, **page: Unpack[ParcelPage]) -> list[Parcel]:
        return self.search(status=status, **page)

    def get_by_priority(
        self, priority: str, **page: Unpack[ParcelPage]
    ) -> list[Parcel]:
        return self.search(priority=priority, **page)

    def get_by_destination_city(
        self, destination_city: str, **page: Unpack[ParcelPage]
    ) -> list[Parcel]:
        return self.search(destination_city=destination_city, **page)

    def count_by_status(self, status: str, *, include_archived: bool = False) -> int:
        return self.count(status=status, include_archived=include_archived)

    def count_by_driver_id(
        self, driver_id: int, *, include_archived: bool = False
    ) -> int:
        return self.count(driver_id=driver_id, include_archived=include_archived)

    def count_by_sender_id(
        self, sender_id: int, *, include_archived: bool = False
    ) -> int:
        return self.count(sender_id=sender_id, include_archived=include_archived)
