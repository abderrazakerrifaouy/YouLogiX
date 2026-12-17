import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Zone(Base):
    __tablename__ = "zones"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    name: Mapped[str] = mapped_column(sa.String(100))
    postal_code: Mapped[str] = mapped_column(sa.String(12))
    __table_args__ = (
        sa.CheckConstraint("btrim(name) <> ''", name="ck_zones_name"),
        sa.CheckConstraint("btrim(postal_code) <> ''", name="ck_zones_postal_code"),
        sa.UniqueConstraint("name", "postal_code"),
    )
