from app.features.recipients.model import Recipient
from app.features.recipients.schema import RecipientRead


def to_read(recipient: Recipient) -> RecipientRead:
    """Retourne uniquement les coordonnées et l'identifiant."""
    return RecipientRead.model_validate(recipient, from_attributes=True)
