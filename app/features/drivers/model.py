import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Driver(Base):
    __tablename__ = "drivers"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    last_name: Mapped[str] = mapped_column(sa.String(80))
    first_name: Mapped[str] = mapped_column(sa.String(80))
    phone: Mapped[str] = mapped_column(sa.String(24))
    vehicle: Mapped[str] = mapped_column(sa.String(100))
    zone_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("zones.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        sa.CheckConstraint("btrim(last_name) <> ''", name="ck_drivers_last_name"),
        sa.CheckConstraint("btrim(first_name) <> ''", name="ck_drivers_first_name"),
        sa.CheckConstraint("btrim(phone) <> ''", name="ck_drivers_phone"),
        sa.CheckConstraint("btrim(vehicle) <> ''", name="ck_drivers_vehicle"),
        sa.Index("drivers_zone_idx", zone_id),
    )
