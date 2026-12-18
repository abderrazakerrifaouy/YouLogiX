from app.shared.contact_schema import ContactCreate, ContactPatch, Email
from app.shared.pagination import Page
from app.shared.schema import Identifier


class RecipientCreate(ContactCreate):
    """Coordonnées du nouveau destinataire."""


class RecipientPatch(ContactPatch):
    """Champs modifiables du destinataire."""


class RecipientRead(RecipientCreate):
    id: Identifier
    email: Email | None


class RecipientPage(Page[RecipientRead]):
    """Page de destinataires."""
