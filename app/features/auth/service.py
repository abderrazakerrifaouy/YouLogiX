from app.core.config import get_jwt_settings
from app.core.errors import (
    AlreadyExistsError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidPasswordError,
    InvalidTokenError,
    UserAlreadyExistsError,
)
from app.core.identity import Role
from app.core.security import (
    AccessClaims,
    create_access_token,
    hash_password,
    verify_password,
)
from app.features.auth.mapper import to_read
from app.features.auth.model import User
from app.features.auth.repository import UserRepository
from app.features.auth.schema import (
    LoginRequest,
    LoginResponse,
    PasswordChange,
    UserCreate,
    UserRead,
)
from app.shared.transaction import transaction


class AuthService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def authenticate(self, data: LoginRequest) -> User:
        user = self.users.get_by_email(data.email)
        valid = verify_password(
            data.password.get_secret_value(), user.password_hash if user else None
        )
        if not valid or user is None or not user.is_active:
            raise InvalidCredentialsError()
        return user

    def login(self, data: LoginRequest) -> LoginResponse:
        user = self.authenticate(data)
        return LoginResponse(
            access_token=create_access_token(user.id, user.role, user.token_version),
            expires_in=get_jwt_settings().access_token_expire_minutes * 60,
            user=to_read(user),
        )

    def _require_user(self, claims: AccessClaims, *, lock: bool = False) -> User:
        lookup = self.users.lock_by_id if lock else self.users.get_by_id
        user = lookup(int(claims.sub))
        if user is None or user.token_version != claims.ver:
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

    def create_user(self, data: UserCreate) -> UserRead:
        """Crée un compte depuis une source interne autorisée. Les FK valident le profil."""
        try:
            with transaction(self.users.session):
                if self.users.exists_by_email(data.email):
                    raise AlreadyExistsError()
                user = self.users.create(
                    User(
                        email=data.email,
                        password_hash=hash_password(data.password.get_secret_value()),
                        role=data.role,
                        sender_id=data.profile_id if data.role == Role.SENDER else None,
                        recipient_id=data.profile_id
                        if data.role == Role.RECIPIENT
                        else None,
                        driver_id=data.profile_id if data.role == Role.DRIVER else None,
                    )
                )
                return to_read(user)
        except AlreadyExistsError as exc:
            raise UserAlreadyExistsError() from exc
