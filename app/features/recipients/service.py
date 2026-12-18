from typing import Unpack

from app.core.errors import RecipientNotFoundError, ResourceInUseError
from app.core.logging import get_logger
from app.features.recipients.mapper import to_read
from app.features.recipients.model import Recipient
from app.features.recipients.repository import RecipientRepository
from app.features.recipients.schema import (
    RecipientCreate,
    RecipientPage,
    RecipientPatch,
    RecipientRead,
)
from app.shared.base_repository import PageOptions
from app.shared.contact_schema import ContactQuery
from app.shared.pagination import ContactParams
from app.shared.transaction import transaction

logger = get_logger(__name__)


class RecipientService:
    def __init__(self, recipients: RecipientRepository) -> None:
        self.recipients = recipients

    def _require(self, recipient_id: int) -> Recipient:
        recipient = self.recipients.get_by_id(recipient_id)
        if recipient is None:
            raise RecipientNotFoundError()
        return recipient

    def create(self, data: RecipientCreate) -> RecipientRead:
        """Crée une fiche, même si ses coordonnées sont partagées."""
        with transaction(self.recipients.session):
            result = to_read(self.recipients.create(Recipient(**data.model_dump())))
        logger.info("Destinataire créé")
        return result

    def get_by_id(self, recipient_id: int) -> RecipientRead:
        """Retourne la fiche demandée."""
        return to_read(self._require(recipient_id))

    def get_all(self, **options: Unpack[ContactQuery]) -> list[RecipientRead]:
        """Recherche les destinataires par texte ou coordonnées."""
        return [to_read(row) for row in self.recipients.get_all(**options)]

    def get_page(self, params: ContactParams) -> RecipientPage:
        """Applique les mêmes filtres aux résultats et au total."""
        filters = params.filters()
        items = self.get_all(**filters, **params.options())
        return RecipientPage.build(
            params, items, lambda: self.recipients.count(**filters)
        )

    def get_by_phone(
        self, phone: str, **page: Unpack[PageOptions]
    ) -> list[RecipientRead]:
        """Liste les fiches correspondant à ce numéro de téléphone."""
        rows = self.recipients.get_by_phone(phone, **page)
        return [to_read(row) for row in rows]

    def update(self, recipient_id: int, data: RecipientPatch) -> RecipientRead:
        """Modifie les champs fournis, y compris un e-mail effacé."""
        with transaction(self.recipients.session):
            recipient = self._require(recipient_id)
            changes = data.model_dump(exclude_unset=True)
            result = to_read(self.recipients.update(recipient, changes))
        logger.info("Destinataire modifié")
        return result

    def delete(self, recipient_id: int) -> None:
        """Protège les fiches liées à des colis, même archivés."""
        with transaction(self.recipients.session):
            recipient = self._require(recipient_id)
            if self.recipients.has_related_parcels(recipient_id):
                raise ResourceInUseError()
            self.recipients.delete(recipient)
        logger.info("Destinataire supprimé")
