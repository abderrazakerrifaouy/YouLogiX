from typing import Annotated, Literal, Self

from email_validator import EmailNotValidError, validate_email
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    model_validator,
)

from app.core.identity import ActorContext, Role
from app.shared.schema import Identifier


def normalize_email(value: str) -> str:
    """Accepte les domaines de démonstration .test, sans requête DNS."""
    try:
        result = validate_email(
            value.strip(),
            check_deliverability=False,
            test_environment=True,
            allow_smtputf8=False,
        )
    except EmailNotValidError as exc:
        raise ValueError("Adresse e-mail invalide.") from exc
    if result.ascii_email is None:
        raise ValueError("Adresse e-mail invalide.")
    return result.ascii_email.lower()


def non_blank_password(value: SecretStr) -> SecretStr:
    if not value.get_secret_value().strip():
        raise ValueError("Mot de passe vide.")
    return value


Email = Annotated[
    str, AfterValidator(normalize_email), Field(json_schema_extra={"format": "email"})
]
Password = Annotated[SecretStr, Field(min_length=1, max_length=256)]
NewPassword = Annotated[
    SecretStr, Field(min_length=12, max_length=256), AfterValidator(non_blank_password)
]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: Email = Field(examples=["manager@youlogix.test"])
    password: Password


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    current_password: Password
    new_password: NewPassword


class UserCreate(BaseModel):
    """Entrée interne uniquement, sans route d'inscription."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: Email
    password: NewPassword
    role: Role
    profile_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_profile(self) -> Self:
        if (self.role == Role.MANAGER) != (self.profile_id is None):
            raise ValueError("Profil incompatible avec le rôle.")
        return self


class UserRead(ActorContext):
    id: Identifier
    email: str


class LoginResponse(BaseModel):
    access_token: str = Field(repr=False)
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead
