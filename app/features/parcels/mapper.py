from app.features.parcels.model import Parcel
from app.features.parcels.schema import ParcelRead


def to_read(parcel: Parcel) -> ParcelRead:
    """Retourne le colis sans ses relations ni leurs coordonnées."""
    return ParcelRead.model_validate(parcel, from_attributes=True)
