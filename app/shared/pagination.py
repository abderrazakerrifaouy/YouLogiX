"""Adaptation des paramètres REST aux PageOptions des repositories."""

from collections.abc import Callable
from typing import Annotated, Any, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.shared.base_repository import Direction, PageOptions
from app.shared.contact_schema import Email
from app.shared.schema import InputSchema, Phone

T = TypeVar("T")
QueryId = Annotated[int, Field(ge=1, le=2**63 - 1)]
Search = Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]


class PageParams(InputSchema):
    """Valide une page numérotée à partir de un."""

    page: QueryId = Field(default=1, description="Numéro de page à partir de 1.")
    size: int = Field(default=20, ge=1, le=100, description="Résultats par page.")
    sort: str = Field(default="id", description="Colonne de tri.")
    direction: Direction = Field(
        default="desc", description="Ordre croissant ou décroissant."
    )

    @model_validator(mode="after")
    def check_offset(self) -> Self:
        """Respecte la limite des entiers signés de PostgreSQL."""
        if (self.page - 1) * self.size > 2**63 - 1:
            raise ValueError("Décalage trop élevé.")
        return self

    def options(self) -> PageOptions:
        """Convertit la page en limite et décalage."""
        return PageOptions(
            limit=self.size,
            offset=(self.page - 1) * self.size,
            sort=self.sort,
            direction=self.direction,
        )

    def filters(self) -> dict[str, Any]:
        """Isole les critères communs à la liste et à son décompte."""
        return self.model_dump(exclude=set(PageParams.model_fields), exclude_none=True)


class PersonParams(PageParams):
    sort: Literal["id", "last_name"] = Field(
        default="id", description="Trier par identifiant ou nom."
    )
    q: Search | None = Field(
        default=None, description="Recherche partielle sur la fiche."
    )
    phone: Phone | None = Field(default=None, description="Téléphone exact.")


class ContactParams(PersonParams):
    email: Email | None = Field(
        default=None, description="Adresse électronique exacte."
    )


class Page(BaseModel, Generic[T]):
    """Résultats visibles et total avant pagination."""

    model_config = ConfigDict(extra="forbid")
    items: list[T]
    page: int = Field(ge=1)
    size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)

    @classmethod
    def build(
        cls, params: PageParams, items: list[T], count: Callable[[], int]
    ) -> Self:
        """Évite le décompte si la dernière page suffit à déduire le total."""
        offset = (params.page - 1) * params.size
        if len(items) < params.size and (items or offset == 0):
            total = offset + len(items)
        else:
            total = count()
        return cls(items=items, page=params.page, size=params.size, total=total)
