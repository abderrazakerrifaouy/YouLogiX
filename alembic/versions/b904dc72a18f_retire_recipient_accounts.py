"""Conserver les anciens comptes destinataires sans permettre leur utilisation."""

from alembic import op

revision = "b904dc72a18f"
down_revision = "75c841fbdb62"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """UPDATE users
           SET is_active = false, token_version = token_version + 1,
               updated_at = clock_timestamp()
           WHERE role = 'recipient'"""
    )
    op.create_check_constraint(
        "ck_users_recipient_inactive", "users", "role <> 'recipient' OR NOT is_active"
    )
    # Un CHECK seul ne distingue pas un ancien compte d'une nouvelle insertion.
    op.execute(
        """CREATE FUNCTION reject_new_recipient_account() RETURNS trigger
           LANGUAGE plpgsql AS $$
           BEGIN
             IF TG_OP = 'INSERT' OR OLD.role <> 'recipient' THEN
               RAISE EXCEPTION 'Retired account role' USING ERRCODE = '23514';
             END IF;
             RETURN NEW;
           END;
           $$"""
    )
    op.execute(
        """CREATE TRIGGER reject_new_recipient_account
           BEFORE INSERT OR UPDATE OF role ON users
           FOR EACH ROW WHEN (NEW.role = 'recipient')
           EXECUTE FUNCTION reject_new_recipient_account()"""
    )


def downgrade() -> None:
    # Ne jamais réactiver un compte ni restaurer un jeton révoqué.
    op.execute("DROP TRIGGER reject_new_recipient_account ON users")
    op.execute("DROP FUNCTION reject_new_recipient_account()")
    op.drop_constraint("ck_users_recipient_inactive", "users", type_="check")
