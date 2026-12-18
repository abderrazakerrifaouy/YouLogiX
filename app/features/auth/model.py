from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.identity import Role


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.Identity(always=True), primary_key=True
    )
    email: Mapped[str] = mapped_column(sa.String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(sa.String(255))
    role: Mapped[Role] = mapped_column(
        sa.Enum(
            Role,
            native_enum=False,
            values_callable=lambda roles: [r.value for r in roles],
            validate_strings=True,
        )
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default=sa.true())
    token_version: Mapped[int] = mapped_column(default=0, server_default=sa.text("0"))
    sender_id: Mapped[int | None] = mapped_column(
        sa.BigInteger, sa.ForeignKey("senders.id", ondelete="RESTRICT"), unique=True
    )
    recipient_id: Mapped[int | None] = mapped_column(
        sa.BigInteger, sa.ForeignKey("recipients.id", ondelete="RESTRICT"), unique=True
    )
    driver_id: Mapped[int | None] = mapped_column(
        sa.BigInteger, sa.ForeignKey("drivers.id", ondelete="RESTRICT"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        onupdate=sa.func.clock_timestamp(),
    )
    __table_args__ = (
        sa.CheckConstraint(
            "email <> '' AND email = lower(btrim(email))", name="ck_users_email"
        ),
        sa.CheckConstraint("token_version >= 0", name="ck_users_token_version"),
        sa.CheckConstraint(
            "(role = 'manager' AND sender_id IS NULL AND recipient_id IS NULL AND driver_id IS NULL) OR "
            "(role = 'sender' AND sender_id IS NOT NULL AND recipient_id IS NULL AND driver_id IS NULL) OR "
            "(role = 'recipient' AND sender_id IS NULL AND recipient_id IS NOT NULL AND driver_id IS NULL) OR "
            "(role = 'driver' AND sender_id IS NULL AND recipient_id IS NULL AND driver_id IS NOT NULL)",
            name="ck_users_role_profile",
        ),
    )
