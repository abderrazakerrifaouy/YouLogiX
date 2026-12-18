from unittest.mock import patch

import pytest
from sqlalchemy import Engine, func, insert, select

from app.core.errors import ConflictError
from app.core.identity import Role
from app.core.models import User, Zone
from app.core.security import hash_password
from app.seeds.seed import SeedSettings, seed


def test_seed_rollback_and_collision(engine: Engine, settings: SeedSettings) -> None:
    with engine.connect() as connection, connection.begin() as outer:
        try:
            connection.execute(insert(Zone).values(name="Safi", postal_code="46000"))
            with (
                patch("app.seeds.seed.get_sender_service", side_effect=RuntimeError),
                pytest.raises(RuntimeError),
            ):
                seed(connection, settings)
            assert connection.scalar(select(func.count()).select_from(Zone)) == 1
            password_hash = hash_password(
                settings.seed_manager_password.get_secret_value()
            )
            connection.execute(
                insert(User).values(
                    email="manager@youlogix.test",
                    role=Role.MANAGER,
                    password_hash=password_hash,
                )
            )
            with pytest.raises(ConflictError):
                seed(connection, settings)
            assert connection.scalar(select(User.password_hash)) == password_hash
        finally:
            outer.rollback()
