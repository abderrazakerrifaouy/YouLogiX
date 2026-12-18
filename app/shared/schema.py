"""Validation commune des entrées et des modifications partielles."""

from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Name = Annotated[str, Field(min_length=1, max_length=80)]
Phone = Annotated[str, Field(min_length=1, max_length=24)]
ShortText = Annotated[str, Field(min_length=1, max_length=100)]


class InputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PatchSchema(InputSchema):
    """Distingue un champ omis d'une valeur nulle explicite."""

    model_config = ConfigDict(json_schema_extra={"minProperties": 1})
    nullable: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        """Exige un champ et respecte la nullabilité des colonnes."""
        if not self.model_fields_set:
            raise ValueError("Au moins un champ est requis.")
        for name in self.model_fields_set - self.nullable:
            if getattr(self, name) is None:
                raise ValueError(f"Le champ {name} ne peut pas être nul.")
        return self
