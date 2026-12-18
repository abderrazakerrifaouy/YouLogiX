"""Comptes et profils logistiques.

Revision ID: 75c841fbdb62
Revises: 2ff933faab48
"""

import sqlalchemy as sa

from alembic import op

revision = "75c841fbdb62"
down_revision = "2ff933faab48"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(9), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "token_version", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "sender_id",
            sa.BigInteger(),
            sa.ForeignKey("senders.id", ondelete="RESTRICT"),
            unique=True,
        ),
        sa.Column(
            "recipient_id",
            sa.BigInteger(),
            sa.ForeignKey("recipients.id", ondelete="RESTRICT"),
            unique=True,
        ),
        sa.Column(
            "driver_id",
            sa.BigInteger(),
            sa.ForeignKey("drivers.id", ondelete="RESTRICT"),
            unique=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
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


def downgrade() -> None:
    op.drop_table("users")
