"""Transactions des services synchrones."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    AlreadyExistsError,
    AppError,
    BusinessValidationError,
    ResourceInUseError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


@contextmanager
def transaction(session: Session) -> Iterator[None]:
    """Termine l'opération, même si une lecture a déjà ouvert la transaction."""
    try:
        yield
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        logger.warning("Écriture refusée par une contrainte d'intégrité")
        # Une contrainte peut être violée après un contrôle concurrent réussi.
        match getattr(exc.orig, "sqlstate", None):
            case "23505":
                raise AlreadyExistsError() from exc
            case "23503":
                raise ResourceInUseError() from exc
            case "23502" | "23514":
                raise BusinessValidationError() from exc
            case _:
                raise
    except AppError:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Échec de la transaction (%s)", type(exc).__name__)
        raise


def shared_session(session: Session, *others: Session) -> Session:
    """Refuse une opération répartie sur plusieurs sessions."""
    if any(other is not session for other in others):
        raise ValueError("Une session commune est requise.")
    return session
