from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, PlainSerializer, WithJsonSchema, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.features.parcels.policy import ParcelStatus, Priority
from app.features.recipients.schema import RecipientCreate
from app.shared.pagination import Page, PageParams, QueryId, Search
from app.shared.schema import Identifier, InputSchema, PatchSchema, ShortText

Description = Annotated[str, Field(min_length=1, max_length=500)]
Weight = Annotated[
    Decimal,
    Field(gt=0, lt=1_000_000, max_digits=9, decimal_places=3),
    PlainSerializer(float, return_type=float, when_used="json"),
    WithJsonSchema(
        {"type": "number", "minimum": 0.001, "maximum": 999999.999, "multipleOf": 0.001}
    ),
]


class ParcelFields(InputSchema):
    zone_id: Identifier
    description: Description
    weight_kg: Weight
    destination_city: ShortText


class ParcelCreate(ParcelFields):
    """Un seul destinataire, identifié ou décrit pour cet envoi."""

    model_config = ConfigDict(
        json_schema_extra={
            "oneOf": [{"required": ["recipient_id"]}, {"required": ["recipient"]}]
        }
    )
    sender_id: Identifier | SkipJsonSchema[None] = Field(
        default=None,
        description="Obligatoire pour le gestionnaire, interdit pour l'expéditeur.",
    )
    recipient_id: Identifier | SkipJsonSchema[None] = Field(
        default=None, description="Identifiant d'une fiche déjà accessible."
    )
    recipient: RecipientCreate | SkipJsonSchema[None] = Field(
        default=None, description="Coordonnées du nouveau destinataire."
    )
    priority: Priority = Field(
        default=Priority.NORMAL, description="Choix réservé au gestionnaire."
    )

    @model_validator(mode="after")
    def check_recipient(self) -> Self:
        """Exige une seule source de coordonnées et rejette les nuls explicites."""
        if (self.recipient_id is None) == (self.recipient is None):
            raise ValueError("Fournir soit recipient, soit recipient_id.")
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Omettre les champs non renseignés.")
        return self


class ParcelPatch(PatchSchema):
    description: Description | SkipJsonSchema[None] = None
    weight_kg: Weight | SkipJsonSchema[None] = None
    zone_id: Identifier | SkipJsonSchema[None] = None
    destination_city: ShortText | SkipJsonSchema[None] = None
    priority: Priority | SkipJsonSchema[None] = None


class ParcelSummary(ParcelFields):
    id: Identifier
    priority: Priority
    status: ParcelStatus
    created_at: datetime


class SenderParcelRead(ParcelSummary):
    sender_id: Identifier
    recipient_id: Identifier


class DriverParcelRead(ParcelSummary):
    driver_id: Identifier


class ParcelRead(SenderParcelRead):
    driver_id: Identifier | None
    archived_at: datetime | None = Field(exclude=True)


VisibleParcel = ParcelRead | SenderParcelRead | DriverParcelRead


class Assignment(InputSchema):
    driver_id: Identifier = Field(
        description="Livreur de la zone du colis.", examples=[7]
    )


class StatusChange(InputSchema):
    status: ParcelStatus = Field(
        description="Étape demandée par le livreur affecté.", examples=["collected"]
    )


class ParcelParams(PageParams):
    sort: Literal["id", "created_at", "weight_kg"] = Field(
        default="id", description="Trier par identifiant, date ou poids."
    )
    parcel_id: QueryId | None = Field(
        default=None, description="Identifiant exact du colis."
    )
    q: Search | None = Field(
        default=None,
        description="Fragment de la description, sans distinction de casse.",
    )
    status: ParcelStatus | None = Field(default=None, description="Statut courant.")
    zone_id: QueryId | None = Field(default=None, description="Zone de livraison.")
    destination_city: ShortText | None = Field(
        default=None, description="Ville de destination exacte.", examples=["Safi"]
    )
    priority: Priority | None = Field(default=None, description="Priorité de l'envoi.")
    sender_id: QueryId | None = Field(default=None, description="Expéditeur du colis.")
    recipient_id: QueryId | None = Field(
        default=None, description="Destinataire du colis."
    )
    driver_id: QueryId | None = Field(
        default=None, description="Livreur actuellement affecté."
    )


class ParcelPage(Page[VisibleParcel]):
    """Colis et total dans le périmètre autorisé."""
