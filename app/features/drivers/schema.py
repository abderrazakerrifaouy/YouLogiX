from pydantic import Field
from pydantic.json_schema import SkipJsonSchema

from app.shared.pagination import Page, PersonParams, QueryId
from app.shared.schema import (
    Identifier,
    InputSchema,
    Name,
    PatchSchema,
    Phone,
    ShortText,
)


class DriverCreate(InputSchema):
    first_name: Name
    last_name: Name
    phone: Phone
    vehicle: ShortText
    zone_id: Identifier


class DriverPatch(PatchSchema):
    first_name: Name | SkipJsonSchema[None] = None
    last_name: Name | SkipJsonSchema[None] = None
    phone: Phone | SkipJsonSchema[None] = None
    vehicle: ShortText | SkipJsonSchema[None] = None
    zone_id: Identifier | SkipJsonSchema[None] = None


class DriverRead(DriverCreate):
    id: Identifier


class DriverParams(PersonParams):
    zone_id: QueryId | None = Field(
        default=None, description="Identifiant de la zone affectée."
    )
    vehicle: ShortText | None = Field(default=None, description="Véhicule exact.")
    first_name: Name | None = Field(default=None, description="Prénom exact.")
    last_name: Name | None = Field(default=None, description="Nom exact.")


class DriverPage(Page[DriverRead]):
    """Page de livreurs."""
