from app.features.tracking.model import StatusHistory
from app.features.tracking.schema import (
    HistoryRead,
    PublicParcelStatus,
    TrackingRead,
    TrackingStep,
)


def to_public_status(event: StatusHistory, city: str) -> PublicParcelStatus:
    return PublicParcelStatus(
        status=event.new_status, last_updated_at=event.changed_at, destination_city=city
    )


def to_read(event: StatusHistory) -> HistoryRead:
    """Convertit un événement du journal détaillé."""
    return HistoryRead.model_validate(event, from_attributes=True)


def to_tracking(parcel_id: int, events: list[HistoryRead]) -> TrackingRead:
    """Déduit l'état de la dernière étape sans exposer les livreurs."""
    return TrackingRead(
        parcel_id=parcel_id,
        status=events[-1].new_status,
        steps=[
            TrackingStep(status=event.new_status, changed_at=event.changed_at)
            for event in events
        ],
    )
