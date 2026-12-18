from app.features.senders.model import Sender
from app.features.senders.schema import SenderRead


def to_read(sender: Sender) -> SenderRead:
    """Retourne uniquement les coordonnées et l'identifiant."""
    return SenderRead.model_validate(sender, from_attributes=True)
