from typing import Annotated

from pydantic import Field

from app.shared.schema import Identifier, InputSchema, PatchSchema, ShortText

PostalCode = Annotated[str, Field(min_length=1, max_length=12)]


class ZoneCreate(InputSchema):
    name: ShortText
    postal_code: PostalCode


class ZonePatch(PatchSchema):
    name: ShortText | None = None
    postal_code: PostalCode | None = None


class ZoneRead(ZoneCreate):
    id: Identifier
