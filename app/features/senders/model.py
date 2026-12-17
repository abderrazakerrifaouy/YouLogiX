import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Sender(Base):
    __tablename__ = "senders"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    last_name: Mapped[str] = mapped_column(sa.String(80))
    first_name: Mapped[str] = mapped_column(sa.String(80))
    email: Mapped[str | None] = mapped_column(sa.String(254))
    phone: Mapped[str] = mapped_column(sa.String(24))
    address: Mapped[str] = mapped_column(sa.String(250))
    __table_args__ = (
        sa.CheckConstraint("btrim(last_name) <> ''", name="ck_senders_last_name"),
        sa.CheckConstraint("btrim(first_name) <> ''", name="ck_senders_first_name"),
        sa.CheckConstraint("btrim(phone) <> ''", name="ck_senders_phone"),
        sa.CheckConstraint("btrim(address) <> ''", name="ck_senders_address"),
    )
