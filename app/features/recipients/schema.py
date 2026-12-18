from app.shared.contact_schema import ContactCreate, ContactPatch
from app.shared.schema import Identifier


class RecipientCreate(ContactCreate):
    """Coordonnées du nouveau destinataire."""


class RecipientPatch(ContactPatch):
    """Champs modifiables du destinataire."""


class RecipientRead(RecipientCreate):
    id: Identifier
