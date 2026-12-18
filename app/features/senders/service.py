from typing import Unpack

from app.core.errors import ResourceInUseError, SenderNotFoundError
from app.core.logging import get_logger
from app.features.senders.mapper import to_read
from app.features.senders.model import Sender
from app.features.senders.repository import SenderRepository
from app.features.senders.schema import (
    SenderCreate,
    SenderPage,
    SenderPatch,
    SenderRead,
)
from app.shared.base_repository import PageOptions
from app.shared.contact_schema import ContactQuery
from app.shared.pagination import ContactParams
from app.shared.transaction import transaction

logger = get_logger(__name__)


class SenderService:
    def __init__(self, senders: SenderRepository) -> None:
        self.senders = senders

    def _require(self, sender_id: int) -> Sender:
        sender = self.senders.get_by_id(sender_id)
        if sender is None:
            raise SenderNotFoundError()
        return sender

    def create(self, data: SenderCreate) -> SenderRead:
        """Crée une fiche, même si ses coordonnées sont partagées."""
        with transaction(self.senders.session):
            result = to_read(self.senders.create(Sender(**data.model_dump())))
        logger.info("Expéditeur créé")
        return result

    def get_by_id(self, sender_id: int) -> SenderRead:
        """Retourne la fiche demandée."""
        return to_read(self._require(sender_id))

    def get_all(self, **options: Unpack[ContactQuery]) -> list[SenderRead]:
        """Recherche les expéditeurs par texte ou coordonnées."""
        return [to_read(row) for row in self.senders.get_all(**options)]

    def get_page(self, params: ContactParams) -> SenderPage:
        """Applique les mêmes filtres aux résultats et au total."""
        filters = params.filters()
        items = self.get_all(**filters, **params.options())
        return SenderPage.build(params, items, lambda: self.senders.count(**filters))

    def get_by_email(
        self, email: str | None, **page: Unpack[PageOptions]
    ) -> list[SenderRead]:
        """Liste les fiches correspondant à cette adresse e-mail."""
        rows = self.senders.get_by_email(email, **page)
        return [to_read(row) for row in rows]

    def update(self, sender_id: int, data: SenderPatch) -> SenderRead:
        """Modifie les champs fournis, y compris un e-mail effacé."""
        with transaction(self.senders.session):
            sender = self._require(sender_id)
            changes = data.model_dump(exclude_unset=True)
            result = to_read(self.senders.update(sender, changes))
        logger.info("Expéditeur modifié")
        return result

    def delete(self, sender_id: int) -> None:
        """Protège les fiches liées à des colis, même archivés."""
        with transaction(self.senders.session):
            sender = self._require(sender_id)
            if self.senders.has_related_parcels(sender_id):
                raise ResourceInUseError()
            self.senders.delete(sender)
        logger.info("Expéditeur supprimé")
