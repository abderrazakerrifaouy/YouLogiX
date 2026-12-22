from sqlalchemy import select

from app.core.models import User
from app.features.auth.schema import normalize_email
from app.shared.base_repository import EditableRepository


class UserRepository(EditableRepository[User]):
    model = User
    writable_fields = frozenset({"password_hash", "token_version", "is_active"})

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(
            select(User).where(User.email == normalize_email(email))
        )

    def exists_by_email(self, email: str) -> bool:
        return self._exists(select(User).where(User.email == normalize_email(email)))

    def lock_by_id(self, user_id: int) -> User | None:
        return self._lock(select(User).where(User.id == user_id))

    def lock_by_driver_id(self, driver_id: int) -> User | None:
        return self._lock(select(User).where(User.driver_id == driver_id))
