from collections.abc import Iterator
from contextlib import contextmanager

from app.core.config import get_jwt_settings
from app.core.errors import (
    AlreadyExistsError,
    DriverNotFoundError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidPasswordError,
    InvalidTokenError,
    NotFoundError,
    UserAlreadyExistsError,
)
from app.core.identity import Role
from app.core.security import (
    AccessClaims,
    create_access_token,
    hash_password,
    verify_password,
)
from app.features.auth.mapper import to_driver_account, to_read
from app.features.auth.model import User
from app.features.auth.repository import UserRepository
from app.features.auth.schema import (
    AccountCreate,
    DriverAccountRead,
    LoginRequest,
    LoginResponse,
    PasswordChange,
    RegisterRequest,
    UserCreate,
    UserRead,
)
from app.features.drivers.repository import DriverRepository
from app.features.senders.model import Sender
from app.features.senders.repository import SenderRepository
from app.shared.transaction import shared_session, transaction


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        senders: SenderRepository,
        drivers: DriverRepository,
    ) -> None:
        self.session = shared_session(users.session, senders.session, drivers.session)
        self.users = users
        self.senders = senders
        self.drivers = drivers

    def authenticate(self, data: LoginRequest) -> User:
        user = self.users.get_by_email(data.email)
        valid = verify_password(
            data.password.get_secret_value(), user.password_hash if user else None
        )
        if not valid or user is None or not user.is_active or user.role not in Role:
            raise InvalidCredentialsError()
        return user

    def login(self, data: LoginRequest) -> LoginResponse:
        user = self.authenticate(data)
        profile = to_read(user)
        return LoginResponse(
            access_token=create_access_token(user.id, profile.role, user.token_version),
            expires_in=get_jwt_settings().access_token_expire_minutes * 60,
            user=profile,
        )

    def _require_user(self, claims: AccessClaims, *, lock: bool = False) -> User:
        lookup = self.users.lock_by_id if lock else self.users.get_by_id
        user = lookup(int(claims.sub))
        if user is None or user.role not in Role or user.token_version != claims.ver:
            raise InvalidTokenError()
        if not user.is_active:
            raise InactiveUserError()
        # Le rôle et le profil proviennent exclusivement de la ligne courante.
        return user

    def get_current_user(self, claims: AccessClaims) -> UserRead:
        return to_read(self._require_user(claims))

    def change_password(self, claims: AccessClaims, data: PasswordChange) -> None:
        with transaction(self.users.session):
            user = self._require_user(claims, lock=True)
            if not verify_password(
                data.current_password.get_secret_value(), user.password_hash
            ):
                raise InvalidPasswordError()
            self.users.update(
                user,
                {
                    "password_hash": hash_password(
                        data.new_password.get_secret_value()
                    ),
                    "token_version": user.token_version + 1,
                },
            )

    @contextmanager
    def _creation(self, email: str) -> Iterator[None]:
        """Intercepte aussi les violations d'unicité concurrentes au flush ou au commit."""
        try:
            with transaction(self.session):
                if self.users.exists_by_email(email):
                    raise AlreadyExistsError()
                yield
        except AlreadyExistsError as exc:
            raise UserAlreadyExistsError() from exc

    def _insert_user(self, data: UserCreate) -> User:
        return self.users.create(
            User(
                email=data.email,
                password_hash=hash_password(data.password.get_secret_value()),
                role=data.role,
                sender_id=data.profile_id if data.role == Role.SENDER else None,
                driver_id=data.profile_id if data.role == Role.DRIVER else None,
            )
        )

    def create_user(self, data: UserCreate) -> UserRead:
        """Création interne, notamment pour le seed."""
        with self._creation(data.email):
            return to_read(self._insert_user(data))

    def register(self, data: RegisterRequest) -> UserRead:
        with self._creation(data.email):
            sender = self.senders.create(
                Sender(**data.model_dump(exclude={"password"}))
            )
            account = UserCreate(
                email=data.email,
                password=data.password,
                role=Role.SENDER,
                profile_id=sender.id,
            )
            return to_read(self._insert_user(account))

    def create_driver_account(
        self, driver_id: int, data: AccountCreate
    ) -> DriverAccountRead:
        with self._creation(data.email):
            if self.drivers.lock_by_id(driver_id) is None:
                raise DriverNotFoundError()
            account = UserCreate(
                **data.model_dump(), role=Role.DRIVER, profile_id=driver_id
            )
            return to_driver_account(self._insert_user(account))

    def set_driver_active(self, driver_id: int, is_active: bool) -> DriverAccountRead:
        with transaction(self.session):
            user = self.users.lock_by_driver_id(driver_id)
            if user is None:
                raise NotFoundError()
            if user.is_active != is_active:
                changes: dict[str, object] = {"is_active": is_active}
                if not is_active:
                    changes["token_version"] = user.token_version + 1
                self.users.update(user, changes)
            return to_driver_account(user)
