from typing import Annotated, Literal

from pydantic import Field
from pydantic.json_schema import SkipJsonSchema

from app.shared.pagination import Page, PageParams, Search
from app.shared.schema import Identifier, InputSchema, PatchSchema, ShortText

PostalCode = Annotated[str, Field(min_length=1, max_length=12)]


class ZoneCreate(InputSchema):
    name: ShortText
    postal_code: PostalCode


class ZonePatch(PatchSchema):
    name: ShortText | SkipJsonSchema[None] = None
    postal_code: PostalCode | SkipJsonSchema[None] = None


class ZoneRead(ZoneCreate):
    id: Identifier


class ZoneParams(PageParams):
    sort: Literal["id", "name"] = Field(
        default="id", description="Trier par identifiant ou nom."
    )
    q: Search | None = Field(
        default=None, description="Fragment du nom ou du code postal."
    )
    name: ShortText | None = Field(default=None, description="Nom exact de la zone.")
    postal_code: PostalCode | None = Field(
        default=None, description="Code postal exact, zéros inclus.", examples=["46000"]
    )


class ZonePage(Page[ZoneRead]):
    """Page de zones."""
