from app.features.auth.model import User
from app.features.drivers.model import Driver
from app.features.notifications.model import Notification
from app.features.parcels.model import Parcel
from app.features.recipients.model import Recipient
from app.features.senders.model import Sender
from app.features.tracking.model import StatusHistory
from app.features.zones.model import Zone

__all__ = [
    "Driver",
    "Notification",
    "Parcel",
    "Recipient",
    "Sender",
    "StatusHistory",
    "User",
    "Zone",
]
