from app.core.errors import InvalidTokenError
from app.core.identity import Role
from app.features.auth.model import User
from app.features.auth.schema import DriverAccountRead, UserRead


def to_read(user: User) -> UserRead:
    profiles: dict[str, int | None] = {
        Role.MANAGER: user.id,
        Role.SENDER: user.sender_id,
        Role.DRIVER: user.driver_id,
    }
    profile_id = profiles.get(user.role)
    if profile_id is None:
        raise InvalidTokenError()
    return UserRead(
        id=user.id, email=user.email, role=Role(user.role), profile_id=profile_id
    )


def to_driver_account(user: User) -> DriverAccountRead:
    return DriverAccountRead(**to_read(user).model_dump(), is_active=user.is_active)
