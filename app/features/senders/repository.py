from sqlalchemy import exists, select

from app.core.models import Parcel, Sender
from app.shared.base_repository import ContactRepository


class SenderRepository(ContactRepository[Sender]):
    model = Sender

    def has_related_parcels(self, sender_id: int) -> bool:
        query = select(exists().where(Parcel.sender_id == sender_id))
        return self.session.execute(query).scalar_one()
