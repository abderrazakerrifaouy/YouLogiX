from app.features.zones.model import Zone
from app.features.zones.schema import ZoneRead


def to_read(zone: Zone) -> ZoneRead:
    """Convertit la zone en réponse indépendante de la session."""
    return ZoneRead.model_validate(zone, from_attributes=True)
