from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_database_settings


class Base(DeclarativeBase):

    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        }
    )


@lru_cache
def get_engine() -> Engine:

    url = get_database_settings().database_url.get_secret_value()

    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True
    )


def get_db() -> Iterator[Session]:

    with Session(get_engine(), expire_on_commit=False) as session:
        yield session