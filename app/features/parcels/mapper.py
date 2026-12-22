from app.core.identity import ActorContext, Role
from app.features.parcels.model import Parcel
from app.features.parcels.schema import (
    DriverParcelRead,
    ParcelRead,
    SenderParcelRead,
    VisibleParcel,
)


def to_read(parcel: Parcel) -> ParcelRead:
    """Retourne le colis sans ses relations ni leurs coordonnées."""
    return ParcelRead.model_validate(parcel, from_attributes=True)


def to_visible(parcel: Parcel, actor: ActorContext | None) -> VisibleParcel:
    """Ne sérialise que les identifiants utiles au profil qui consulte le colis."""
    if actor and actor.role == Role.DRIVER:
        return DriverParcelRead.model_validate(parcel, from_attributes=True)
    if actor and actor.role == Role.SENDER:
        return SenderParcelRead.model_validate(parcel, from_attributes=True)
    return to_read(parcel)
