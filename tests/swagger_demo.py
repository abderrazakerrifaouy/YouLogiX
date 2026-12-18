"""Serveur de test local lancé uniquement par scripts/test-api.ps1 -Swagger."""

import os
import secrets
from typing import Annotated

import uvicorn
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.engine import make_url

from app.core.dependencies import bearer, get_current_actor
from app.core.errors import UnauthorizedError
from app.core.identity import ActorContext, Role
from app.main import app


def build_demo_identities() -> dict[str, ActorContext]:
    """Associe quatre jetons temporaires aux premières fiches de la base vierge."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url or url != os.environ.get("DATABASE_URL"):
        raise RuntimeError("La démonstration exige sa propre base de test.")
    target = make_url(url)
    if (
        target.get_backend_name() != "postgresql"
        or target.host != "127.0.0.1"
        or target.database != "youlogix_api_test"
        or target.query
    ):
        raise RuntimeError("Base de démonstration locale non reconnue.")
    return {
        secrets.token_urlsafe(24): ActorContext(role=role, profile_id=1)
        for role in Role
    }


def main() -> None:
    """Ouvre Swagger sur la boucle locale pendant la durée du test."""
    identities = build_demo_identities()

    def demo_actor(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> ActorContext:
        if credentials is None or credentials.credentials not in identities:
            raise UnauthorizedError()
        return identities[credentials.credentials]

    app.dependency_overrides[get_current_actor] = demo_actor
    app.description = (
        "**Démonstration locale sur base jetable.** Utiliser Authorize avec un "
        "jeton du terminal. Créer les premières fiches avec le rôle manager. "
        "Les trois autres profils correspondent chacun à la fiche numéro 1."
    )
    print("Swagger de test — http://127.0.0.1:8010/docs", flush=True)
    for token, actor in identities.items():
        print(f"{actor.role.value:<10} {token}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8010, access_log=False)


if __name__ == "__main__":
    main()
