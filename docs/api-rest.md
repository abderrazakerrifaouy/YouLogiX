# YouLogiX — Livraison de l’API REST

## API et authentification JWT

| Module | Endpoints prévus | Implémentés | Testés | Statut |
| --- | ---: | ---: | ---: | --- |
| Health | 1 | 1 | 1 | Public |
| Authentication | 3 | 3 | 3 | Connexion, profil, mot de passe |
| Zones | 5 | 5 | 5 | Validé |
| Senders | 5 | 5 | 5 | Validé |
| Recipients | 5 | 5 | 5 | Validé |
| Drivers | 5 | 5 | 5 | Validé |
| Parcels | 8 | 8 | 8 | Validé |
| Tracking | 2 | 2 | 2 | Validé |
| Notifications | 2 | 2 | 2 | Validé |
| Chatbot | 1 | 1 | 1 | Validé avec simulation et modèle local |
| **Total** | **37** | **37** | **37** | **21 chemins** |

Les 35 opérations protégées exigent un JWT. La base détermine le rôle et le profil courant. Voir le [guide de configuration](../README.md) pour les variables, les comptes de test et la matrice des droits.

## Démarrage dans PowerShell

Depuis la racine du projet avec Docker Desktop actif et le fichier `.env` configuré selon [DOCKER.md](../DOCKER.md), lancer les services.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Installer les migrations manquantes avec `docker compose exec api python -m alembic upgrade head`. La campagne de tests n’a appliqué cette migration qu’à des bases jetables.

- [Swagger](http://127.0.0.1:8000/docs)
- [ReDoc](http://127.0.0.1:8000/redoc)
- [OpenAPI généré](http://127.0.0.1:8000/openapi.json)

## Démonstration isolée

Le script de test a besoin de Docker et d’un environnement Python local. Pour préparer cet environnement si nécessaire, exécuter les commandes suivantes.

```powershell
if (!(Test-Path .venv)) { uv venv --python 3.12 }
uv pip install --python .venv -r requirements.txt "SQLAlchemy>=2.0,<2.1"
```

Choisir une commande selon le contrôle voulu.

| Commande PowerShell | Résultat |
| --- | --- |
| ` .\scripts\test-api.ps1` | Exécute la suite complète sur PostgreSQL 16. |
| ` .\scripts\test-api.ps1 -Demo` | Rejoue la livraison en HTTP avec les journaux et les assertions. |
| ` .\scripts\test-api.ps1 -Swagger` | Lance le [Swagger de test](http://127.0.0.1:8010/docs) sur la boucle locale. |

Chaque exécution crée une base provisoire sans volume du projet et lui applique les migrations. Le mode Swagger utilise le seed et la connexion réelle avec une clé JWT propre à la session. Configurer les quatre mots de passe de démonstration, `APP_ENV=test` et `ALLOW_DEMO_SEED=true`. Le terminal n’affiche aucun jeton. Arrêter avec Ctrl+C pour fermer la session et retirer le conteneur temporaire. Le chatbot interactif utilise le service local sur le port 8001.

### Parcours manuel

Suivre la [procédure Swagger](../README.md#connexion-swagger) en utilisant les comptes principaux. Pour vérifier le cloisonnement, relever un identifiant avec `sender@youlogix.test` puis se reconnecter avec `sender2@youlogix.test`. Le filtre `GET /parcels?parcel_id={id}` doit donner un total nul. La route `GET /parcels/{id}/tracking` doit renvoyer 404. La consultation du journal complet reste réservée au gestionnaire.

## Résultats de la livraison initiale avant JWT

Les mesures et fichiers ci-dessous concernent les 34 opérations initiales. Pour la suite actuelle, exécuter `.\scripts\test-api.ps1` depuis la racine du dépôt.

- La suite finale a exécuté **185 tests en 6,36 s**, tous réussis, dont 99 nouveaux tests HTTP. Les 33 opérations protégées ont chacune été testées sans identité, avec un jeton arbitraire et avec un rôle interdit. Les tests vérifient également les droits de deux profils du même rôle, les totaux filtrés et le retrait d’accès après réaffectation.
- Le script de démonstration automatique a réussi. Le serveur de test sur le port 8010 a été vérifié avec les quatre rôles et des requêtes sans jeton ou avec un jeton inconnu, puis arrêté.
- Ruff a validé `app` et `tests`. Les 40 fichiers Python ajoutés ou modifiés respectent le formatage. mypy avec `pydantic.mypy` et `explicit_package_bases = True` a validé 82 fichiers sous Python 3.12 et SQLAlchemy 2.0.
- Docker Compose a validé la configuration. Un conteneur API temporaire a confirmé la transmission de `LLM_BASE_URL=http://llm:8000`, `LLM_TIMEOUT=60` et `LLM_MODEL=e-commerce-support`. Avec un profil de test, POST /chatbot a répondu « Le colis est en cours de transport. » en 40,44 s. Ce délai concerne un seul essai. Les tests automatiques simulent le fournisseur, y compris les erreurs 502, 503 et 504.
- Le [contrat de référence](system_design/lld/openapi.json) et le document produit correspondent sur les méthodes, chemins avec préfixe, identifiants d’opération, codes HTTP, schémas référencés et champs de réponse. Aucun doublon. FastAPI génère OpenAPI 3.1.0 avec `/api/v1` dans les chemins. La référence 3.0.3 le place dans `servers`. Les types facultatifs et les énumérations sont représentés selon les conventions de FastAPI. Les tags sont regroupés par module.
- Les filtres supplémentaires demandés sont `q`, `name` et `postal_code` pour les zones, `q`, `email` et `phone` pour les contacts, `q`, `first_name`, `last_name`, `phone`, `vehicle` et `zone_id` pour les livreurs, ainsi que `sender_id`, `recipient_id` et `driver_id` pour les colis. Le journal détaillé reste limité à cinq événements, sans pagination conformément au contrat.
- Un expéditeur peut créer une fiche destinataire dans la transaction du colis ou réutiliser une fiche liée à ses envois non archivés. La correction générale d’un colis est limitée à l’état `created`. Les rôles interdits reçoivent 403 et les ressources hors périmètre 404. Les codes métier de l’enveloppe d’erreur restent ceux du dépôt.

## Inventaire des fichiers

**Créés**

- `app/core/api.py`, `app/core/identity.py`, `app/shared/pagination.py`
- `app/features/{zones,senders,recipients,drivers,parcels,tracking,notifications,chatbot}/router.py`
- `app/features/notifications/{mapper,schema,service}.py`
- `tests/conftest.py`, `tests/api/{test_contract,test_support}.py`
- `tests/integration/api/{conftest,test_delivery,test_http_references,test_visibility}.py`
- `tests/swagger_demo.py`, `scripts/test-api.ps1`, `docs/api-rest.md`

**Modifiés**

- `app/main.py`, `app/core/dependencies.py`, `app/shared/schema.py`, `app/shared/contact_schema.py`
- `app/features/{zones,senders,recipients,drivers,parcels,tracking}/{schema,service}.py`
- `app/features/parcels/repository.py`, `compose.yaml`
- `tests/integration/services/test_parcel_service.py`, `docs/services.md`

Aucune modification des migrations, des modèles de tables ou du contrat OpenAPI de référence.
