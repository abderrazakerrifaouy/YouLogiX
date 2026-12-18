from app.features.drivers.model import Driver
from app.features.drivers.schema import DriverRead


def to_read(driver: Driver) -> DriverRead:
    """Convertit la fiche du livreur en réponse."""
    return DriverRead.model_validate(driver, from_attributes=True)
