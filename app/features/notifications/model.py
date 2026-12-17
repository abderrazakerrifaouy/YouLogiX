from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    history_id: Mapped[int] = mapped_column(sa.BigInteger, unique=True)
    parcel_id: Mapped[int] = mapped_column(sa.BigInteger)
    sender_id: Mapped[int] = mapped_column(sa.BigInteger)
    message: Mapped[str] = mapped_column(sa.String(250))
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()")
    )
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    __table_args__ = (
        sa.CheckConstraint("btrim(message) <> ''", name="ck_notifications_message"),
        sa.ForeignKeyConstraint(
            ["history_id", "parcel_id"],
            ["status_history.id", "status_history.parcel_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parcel_id", "sender_id"],
            ["parcels.id", "parcels.sender_id"],
            ondelete="RESTRICT",
        ),
        sa.Index("notifications_sender_idx", sender_id, id.desc()),
        sa.Index(
            "notifications_unread_idx",
            sender_id,
            id.desc(),
            postgresql_where=sa.text("read_at IS NULL"),
        ),
        sa.Index("notifications_parcel_idx", parcel_id),
    )
