from app.core.errors import InvalidTokenError
from app.core.identity import Role
from app.features.auth.model import User
from app.features.auth.schema import UserRead


def to_read(user: User) -> UserRead:
    profile_id = {
        Role.MANAGER: user.id,
        Role.SENDER: user.sender_id,
        Role.RECIPIENT: user.recipient_id,
        Role.DRIVER: user.driver_id,
    }[user.role]
    if profile_id is None:
        raise InvalidTokenError()
    return UserRead(id=user.id, email=user.email, role=user.role, profile_id=profile_id)
