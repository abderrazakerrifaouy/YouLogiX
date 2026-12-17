"""Shared SQLAlchemy operations. The caller owns the transaction."""

from collections.abc import Mapping
from typing import Generic, Literal, TypedDict, TypeVar, Unpack

from sqlalchemy import Select, asc, desc, func, inspect, or_, select
from sqlalchemy.orm import Session

from app.core.database import Base

ModelT = TypeVar("ModelT", bound=Base)
Direction = Literal["asc", "desc"]


class PageOptions(TypedDict, total=False):
    limit: int
    offset: int
    sort: str
    direction: Direction


def contains_pattern(value: str) -> str:
    """Escape LIKE metacharacters for use with ilike(..., escape="/")."""
    literal = value.replace("/", "//").replace("%", "/%").replace("_", "/_")
    return f"%{literal}%"


class AppendRepository(Generic[ModelT]):
    """Only insertion and lookup by primary key are public here."""

    model: type[ModelT]
    sort_fields: tuple[str, ...] = ("id",)

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, entity_id: int) -> ModelT | None:
        return self.session.get(self.model, entity_id)

    def create(self, entity: ModelT) -> ModelT:
        if not isinstance(entity, self.model) or not inspect(entity).transient:
            raise ValueError("Expected a new entity of the repository model")
        self.session.add(entity)
        self.session.flush()
        return entity

    def _page(
        self,
        query: Select[tuple[ModelT]],
        *,
        limit: int = 20,
        offset: int = 0,
        sort: str = "id",
        direction: Direction = "desc",
    ) -> list[ModelT]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Expected 1 <= limit <= 100 and offset >= 0")
        if sort not in self.sort_fields or direction not in ("asc", "desc"):
            raise ValueError("Unsupported sort field or direction")

        columns = self.model.__table__.c
        keys = [columns[sort]]
        if sort != "id":
            keys.append(columns.id)
        order = desc if direction == "desc" else asc
        ordered = query.order_by(*(order(key) for key in keys))
        statement = ordered.limit(limit).offset(offset)
        return list(self.session.scalars(statement))

    def _count(self, query: Select[tuple[ModelT]]) -> int:
        statement = query.with_only_columns(
            func.count(), maintain_column_froms=True
        )
        return self.session.execute(statement).scalar_one()

    def _exists(self, query: Select[tuple[ModelT]]) -> bool:
        return self.session.execute(select(query.exists())).scalar_one()


class EditableRepository(AppendRepository[ModelT]):
    """Updates are limited to explicitly writable mapped attributes."""

    writable_fields: frozenset[str] = frozenset()

    def _check_persistent(self, entity: ModelT) -> None:
        if not isinstance(entity, self.model):
            raise TypeError("Unexpected model")
        state = inspect(entity)
        if state.session is not self.session or not state.persistent:
            raise ValueError("Expected a persistent entity in this session")
        if state.attrs.id.history.has_changes():
            raise ValueError("Primary keys cannot be changed")

    def update(
        self, entity: ModelT, changes: Mapping[str, object]
    ) -> ModelT:
        self._check_persistent(entity)
        if "id" in changes or not changes.keys() <= self.writable_fields:
            raise ValueError("Unsupported update field")
        for field, value in changes.items():
            setattr(entity, field, value)
        self.session.flush()
        return entity

    def _lock(self, query: Select[tuple[ModelT]]) -> ModelT | None:
        # Refresh cached attributes after waiting for another transaction.
        statement = query.with_for_update().execution_options(
            populate_existing=True
        )
        return self.session.scalar(statement)


class BaseRepository(EditableRepository[ModelT]):
    """Full CRUD for reference data that supports physical deletion."""

    filter_fields: tuple[str, ...] = ()
    search_fields: tuple[str, ...] = ()

    def _query(
        self, q: str | None, filters: Mapping[str, str | int | None]
    ) -> Select[tuple[ModelT]]:
        if not filters.keys() <= set(self.filter_fields):
            raise ValueError("Unsupported filter field")
        columns = self.model.__table__.c
        query = select(self.model)
        for name, value in filters.items():
            query = query.where(columns[name] == value)
        if q:
            pattern = contains_pattern(q)
            matches = [
                columns[name].ilike(pattern, escape="/")
                for name in self.search_fields
            ]
            query = query.where(or_(*matches))
        return query

    def get_all(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        sort: str = "id",
        direction: Direction = "desc",
        q: str | None = None,
        **filters: str | int | None,
    ) -> list[ModelT]:
        return self._page(
            self._query(q, filters),
            limit=limit,
            offset=offset,
            sort=sort,
            direction=direction,
        )

    def count(
        self, *, q: str | None = None, **filters: str | int | None
    ) -> int:
        return self._count(self._query(q, filters))

    def exists(self, entity_id: int) -> bool:
        key = self.model.__table__.c.id
        return self._exists(select(self.model).where(key == entity_id))

    def delete(self, entity: ModelT) -> None:
        self._check_persistent(entity)
        self.session.delete(entity)
        self.session.flush()


class ContactRepository(BaseRepository[ModelT]):
    """Shared sender and recipient queries on non-unique contact details."""

    sort_fields = ("id", "last_name")
    filter_fields = ("email", "phone")
    search_fields = ("first_name", "last_name", "email", "phone")
    writable_fields = frozenset((*search_fields, "address"))

    def get_by_email(
        self, email: str | None, **page: Unpack[PageOptions]
    ) -> list[ModelT]:
        return self.get_all(email=email, **page)

    def get_by_phone(
        self, phone: str, **page: Unpack[PageOptions]
    ) -> list[ModelT]:
        return self.get_all(phone=phone, **page)

    def search(
        self, q: str, **page: Unpack[PageOptions]
    ) -> list[ModelT]:
        return self.get_all(q=q, **page)
