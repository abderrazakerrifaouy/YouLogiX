from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class StatusHistory(Base):
    __tablename__ = "status_history"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    parcel_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("parcels.id", ondelete="RESTRICT")
    )
    old_status: Mapped[str | None] = mapped_column(sa.String(16))
    new_status: Mapped[str] = mapped_column(sa.String(16))
    changed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()")
    )
    driver_id: Mapped[int | None] = mapped_column(
        sa.BigInteger, sa.ForeignKey("drivers.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        sa.CheckConstraint(
            "(old_status IS NULL AND new_status = 'created' AND driver_id IS NULL) OR (old_status IS NOT NULL AND driver_id IS NOT NULL AND (old_status, new_status) IN (('created','collected'),('collected','in_stock'), ('in_stock','in_transit'),('in_transit','delivered')))",
            name="ck_status_history_step",
        ),
        sa.UniqueConstraint("parcel_id", "new_status"),
        sa.UniqueConstraint("id", "parcel_id"),
        sa.Index("history_order_idx", parcel_id, changed_at, id),
        sa.Index("history_driver_idx", driver_id),
    )
