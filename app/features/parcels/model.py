from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Parcel(Base):
    __tablename__ = "parcels"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    sender_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("senders.id", ondelete="RESTRICT")
    )
    recipient_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("recipients.id", ondelete="RESTRICT")
    )
    zone_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("zones.id", ondelete="RESTRICT")
    )
    driver_id: Mapped[int | None] = mapped_column(
        sa.BigInteger, sa.ForeignKey("drivers.id", ondelete="RESTRICT")
    )
    description: Mapped[str] = mapped_column(sa.String(500))
    weight_kg: Mapped[Decimal] = mapped_column(sa.Numeric(9, 3))
    destination_city: Mapped[str] = mapped_column(sa.String(100))
    priority: Mapped[str] = mapped_column(
        sa.String(8), server_default=sa.text("'normal'")
    )
    status: Mapped[str] = mapped_column(
        sa.String(16), server_default=sa.text("'created'")
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )
    archived_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    __table_args__ = (
        sa.CheckConstraint("btrim(description) <> ''", name="ck_parcels_description"),
        sa.CheckConstraint(
            "weight_kg > 0 AND weight_kg < 1000000", name="ck_parcels_weight_kg"
        ),
        sa.CheckConstraint(
            "btrim(destination_city) <> ''", name="ck_parcels_destination_city"
        ),
        sa.CheckConstraint(
            "priority IN ('low','normal','high')", name="ck_parcels_priority"
        ),
        sa.CheckConstraint(
            "status IN ('created','collected','in_stock','in_transit','delivered')",
            name="ck_parcels_status",
        ),
        sa.CheckConstraint(
            "status = 'created' OR driver_id IS NOT NULL", name="ck_parcels_driver"
        ),
        sa.CheckConstraint(
            "archived_at IS NULL OR (status = 'created' AND driver_id IS NULL)",
            name="ck_parcels_archive",
        ),
        sa.UniqueConstraint("id", "sender_id"),
        sa.Index("parcels_sender_idx", sender_id, id.desc()),
        sa.Index("parcels_recipient_idx", recipient_id, id.desc()),
        sa.Index("parcels_driver_idx", driver_id, id.desc()),
        sa.Index("parcels_zone_idx", zone_id, id.desc()),
        sa.Index(
            "parcels_active_status_idx",
            status,
            id.desc(),
            postgresql_where=sa.text("archived_at IS NULL"),
        ),
    )
