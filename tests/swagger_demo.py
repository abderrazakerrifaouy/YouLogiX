"""Serveur de test local lancé uniquement par scripts/test-api.ps1 -Swagger."""

import os
from secrets import token_hex

import uvicorn
from sqlalchemy.engine import make_url

from app.core.config import get_jwt_settings
from app.seeds.seed import main as seed_demo


def main() -> None:
    """Charge le seed sur la base jetable et expose l'API avec son authentification JWT."""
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
    # Un jeton de la base jetable ne doit jamais donner accès à l'API de développement.
    os.environ["JWT_SECRET_KEY"] = token_hex(32)
    get_jwt_settings.cache_clear()
    get_jwt_settings()
    seed_demo()
    print("Swagger de test — http://127.0.0.1:8010/docs", flush=True)
    # Charger la journalisation HTTP après le lot de démonstration.
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010, access_log=False)


if __name__ == "__main__":
    main()
