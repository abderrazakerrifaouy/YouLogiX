"""Run with python -m app.core.check_db. No data is written."""

from sqlalchemy import inspect, text

from app.core import models  # noqa: F401
from app.core.database import Base, get_engine


def main() -> None:
    with get_engine().connect() as connection:
        tables = set(inspect(connection).get_table_names())
        missing = set(Base.metadata.tables).union({"alembic_version"}) - tables
        if missing:
            raise SystemExit(f"Missing tables: {sorted(missing)}")
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        print("PostgreSQL OK | Alembic", revision)
        print("Tables:", ", ".join(sorted(Base.metadata.tables)))


if __name__ == "__main__":
    main()
