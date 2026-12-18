from app.shared.contact_schema import ContactCreate, ContactPatch, Email
from app.shared.pagination import Page
from app.shared.schema import Identifier


class SenderCreate(ContactCreate):
    """Coordonnées du nouvel expéditeur."""


class SenderPatch(ContactPatch):
    """Champs modifiables de l'expéditeur."""


class SenderRead(SenderCreate):
    id: Identifier
    email: Email | None


class SenderPage(Page[SenderRead]):
    """Page d'expéditeurs."""
