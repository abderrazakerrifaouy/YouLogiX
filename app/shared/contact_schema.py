"""Champs communs aux expéditeurs et destinataires."""

from typing import Annotated

from email_validator import validate_email
from pydantic import EmailStr, Field, ValidatorFunctionWrapHandler, WrapValidator
from pydantic.json_schema import SkipJsonSchema

from app.shared.base_repository import PageOptions
from app.shared.schema import InputSchema, Name, PatchSchema, Phone

Address = Annotated[str, Field(min_length=1, max_length=250)]


def _contact_email(value: object, validate: ValidatorFunctionWrapHandler) -> str:
    """Les comptes de démo en .test doivent aussi être lisibles et recherchables."""
    if isinstance(value, str) and value.lower().endswith(".test"):
        return validate_email(
            value, check_deliverability=False, test_environment=True
        ).normalized
    return validate(value)


Email = Annotated[EmailStr, WrapValidator(_contact_email), Field(max_length=254)]


class ContactCreate(InputSchema):
    first_name: Name
    last_name: Name
    phone: Phone
    address: Address
    email: Email | None = None


class ContactPatch(PatchSchema):
    nullable = frozenset({"email"})
    first_name: Name | SkipJsonSchema[None] = None
    last_name: Name | SkipJsonSchema[None] = None
    phone: Phone | SkipJsonSchema[None] = None
    address: Address | SkipJsonSchema[None] = None
    email: Email | None = None


class ContactQuery(PageOptions, total=False):
    q: str
    phone: str
    email: str | None
