from sqlalchemy import exists, select

from app.core.models import Parcel, Recipient
from app.shared.base_repository import ContactRepository


class RecipientRepository(ContactRepository[Recipient]):
    model = Recipient

    def has_related_parcels(self, recipient_id: int) -> bool:
        query = select(exists().where(Parcel.recipient_id == recipient_id))
        return self.session.execute(query).scalar_one()
