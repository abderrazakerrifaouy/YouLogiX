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
    first_name: Name | None = None
    last_name: Name | None = None
    phone: Phone | None = None
    vehicle: ShortText | None = None
    zone_id: Identifier | None = None


class DriverRead(DriverCreate):
    id: Identifier
