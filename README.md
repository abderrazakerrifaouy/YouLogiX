# YouLogiX

L’API logistique utilise le préfixe `/api/v1`. Cinq opérations sont publiques. Toutes les autres exigent un JWT. Consulter le [contrat REST](docs/system_design/lld/api_design.md) et le [contrat OpenAPI versionné](docs/system_design/lld/openapi.json).

| Accès sans compte | Résultat |
|---|---|
| `GET /health` | État du processus API |
| `POST /auth/register` | Nouvelle fiche et compte expéditeur, puis connexion séparée |
| `POST /auth/login` | Un seul jeton d’accès à durée limitée |
| `GET /public/colis/{id}/statut` | Uniquement `status`, `last_updated_at` et `destination_city` |
| `POST /chatbot` | Aide générale pour les visiteurs et tous les rôles |

## Installation sous PowerShell

Utiliser Docker Desktop en mode conteneurs Linux. Python 3.12 et uv permettent aussi d’exécuter les tests depuis l’hôte. Se placer à la racine du dépôt.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
if (!(Test-Path .venv)) { uv venv --python 3.12 }
uv pip install --python .venv -r requirements.txt
```

Conserver les identifiants des volumes existants. Pour une première installation, renseigner dans `.env` des mots de passe aléatoires distincts pour PostgreSQL et pgAdmin. Le mot de passe PostgreSQL est intégré à une URL, utiliser des lettres et chiffres. Générer la clé JWT sur un terminal privé puis copier le résultat dans `JWT_SECRET_KEY`.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

| Variable | Configuration |
|---|---|
| `POSTGRES_PASSWORD`, `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD` | Identifiants locaux de PostgreSQL et pgAdmin |
| `JWT_SECRET_KEY` | Clé aléatoire distincte des mots de passe, au moins 32 octets. La commande ci-dessus produit 64 caractères hexadécimaux. |
| `JWT_ALGORITHM` | `HS256` uniquement |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` par défaut |
| `APP_ENV` | `development` ou `test` pour une démonstration. Compose utilise `production` si la variable manque. |
| `ALLOW_DEMO_SEED` | `false` par défaut. Autoriser explicitement chaque environnement de démonstration. |
| `SEED_MANAGER_PASSWORD`, `SEED_DRIVER_PASSWORD`, `SEED_SENDER_PASSWORD` | Trois mots de passe de démonstration distincts, de 12 à 256 caractères. |
| `DATABASE_URL` | Fournie par Compose. Hors Docker, utiliser une URL `postgresql+psycopg://...` vers une base accessible. |

Garder `.env` hors de Git et des images Docker. Utiliser HTTPS pour tout accès distant. Une clé manquante ou trop courte empêche le démarrage de l’API. Changer la clé invalide tous les JWT après redémarrage.

### Docker et migrations

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api alembic current
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

La révision `75c841fbdb62` ajoute `users` à la suite de `2ff933faab48`. La révision suivante, `b904dc72a18f`, désactive les anciens comptes destinataires et révoque leurs jetons. Elle conserve leur rôle historique, leurs fiches et les liens vers les colis. Elle interdit leur réactivation et toute nouvelle création sous ce rôle. Un retour à la révision précédente ne réactive aucun compte. Le contrôle de santé vérifie le processus HTTP indépendamment de la base. Voir [DOCKER.md](DOCKER.md) pour pgAdmin et les services locaux.

## Démonstration

Sur une base de développement ou de test réservée à cet usage, configurer les trois mots de passe, `APP_ENV=development` ou `test`, puis `ALLOW_DEMO_SEED=true`. Recréer le service API pour prendre en compte les modifications du fichier `.env`.

```powershell
docker compose up -d --no-deps api
docker compose exec api python -m app.seeds.seed
```

Hors Docker, après configuration de `DATABASE_URL`, utiliser le même environnement Python pour les migrations et le seed.

```powershell
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m app.seeds.seed
```

Le seed refuse la production. Il s’exécute uniquement sur demande et dans une seule transaction. Il réutilise les zones dont le nom et le code postal coïncident. Les profils sont créés spécialement pour la démo. Un second lancement reconnaît les six adresses réservées et les 100 colis marqués `[YLX-DEMO-…]`. Il conserve les modifications et les mots de passe existants. En cas de collision ou de jeu partiel, il s’arrête sans réécrire les données.

Sur une base vide, le jeu comprend 10 zones marocaines, 20 expéditeurs, 30 destinataires, 10 livreurs, 6 comptes et 100 colis. Chaque statut compte 20 colis. Dix colis créés restent disponibles pour une affectation. Les transitions produisent 300 événements et 200 notifications dont 100 lues.

| Profil | Compte principal | Autre compte | Mot de passe initial des deux comptes |
|---|---|---|---|
| Gestionnaire | `manager@youlogix.test` | `manager2@youlogix.test` | `SEED_MANAGER_PASSWORD` |
| Livreur | `driver@youlogix.test` | `driver2@youlogix.test` | `SEED_DRIVER_PASSWORD` |
| Expéditeur | `sender@youlogix.test` | `sender2@youlogix.test` | `SEED_SENDER_PASSWORD` |

Après chargement, remettre `ALLOW_DEMO_SEED=false`, retirer les mots de passe de seed de l’environnement du service et relancer `docker compose up -d --no-deps api`. Les comptes en base restent actifs. Ne pas déployer une base de démonstration en production.

## Connexion Swagger

1. Ouvrir [Swagger UI](http://127.0.0.1:8000/docs) et développer **Authentication**.
2. Dans `POST /api/v1/auth/login`, cliquer sur **Try it out**, fournir `email` et `password` puis exécuter.
3. Copier la valeur de `access_token`. Dans **Authorize**, coller le jeton seul, sans guillemets ni préfixe `Bearer`.
4. Exécuter `GET /api/v1/auth/me` puis `GET /api/v1/parcels`. Pour changer de compte, utiliser **Logout** et recommencer.
5. Avec `sender@youlogix.test`, choisir un envoi `created` à Safi et relever son identifiant. Avec `sender2@youlogix.test`, le détail et le suivi privé de ce colis renvoient `404`. La liste filtrée par cet identifiant donne un total de zéro.
6. Avec `manager@youlogix.test`, vérifier l’affectation et le premier événement dans `GET /parcels/{id}/history`. Avec `driver@youlogix.test`, envoyer successivement `collected`, `in_stock`, `in_transit` puis `delivered` dans `{"status":"collected"}` via `PATCH /parcels/{id}/status`. L’expéditeur initial reçoit quatre notifications. Le gestionnaire retrouve cinq événements.
7. Après **Logout**, le destinataire consulte `GET /public/colis/{id}/statut` et peut utiliser `POST /chatbot` avec `{"question":"Où est mon colis ?"}`. Le suivi privé demande toujours un jeton.

Pour essayer l’inscription sans seed, appeler `POST /auth/register` avec `first_name`, `last_name`, `phone`, `address`, `email` et `password` (12 à 256 caractères). Les six champs sont obligatoires et les autres sont refusés. Une nouvelle fiche est créée même si une fiche sans compte porte le même e-mail. Un e-mail de compte déjà pris donne `409` sans fiche supplémentaire. Continuer par `/auth/login` puis `/auth/me`.

Le gestionnaire crée une fiche avec `POST /drivers`, puis son compte avec `POST /drivers/{id}/account` en fournissant uniquement `email` et `password`. Sur le même chemin, `PATCH` avec `{"is_active":false}` révoque les JWT du livreur. Avec `true`, la connexion redevient possible et les anciens JWT restent invalides.

`PATCH /api/v1/auth/password` attend `current_password` et `new_password` (12 à 256 caractères), renvoie `204` et révoque tous les anciens JWT du compte. Une nouvelle connexion est nécessaire. Les gestionnaires sont créés uniquement en interne.

Les mots de passe sont hachés avec [Argon2id via pwdlib](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/). La vérification [PyJWT](https://pyjwt.readthedocs.io/en/stable/api.html) autorise uniquement [HS256](https://www.rfc-editor.org/rfc/rfc7518#section-3.2). L’API vérifie la signature, les dates UTC et les champs `sub`, `role`, `iat`, `exp`, `jti` et `ver`. Chaque requête protégée recharge le compte actif dans PostgreSQL. La version signée `ver` doit correspondre à `users.token_version`. Le rôle et le profil utilisés pour les droits proviennent de la base.

## Permissions

Les constantes `MANAGER`, `DRIVER` et `SENDER` correspondent à GESTIONNAIRE, LIVREUR et CLIENT_EXPEDITEUR. Les valeurs JSON sont `manager`, `driver` et `sender`. Un destinataire reste une fiche métier et suit son colis sans compte.

| Opération privée | Gestionnaire | Expéditeur | Livreur |
|---|---|---|---|
| Gérer les zones, les contacts, les livreurs et leurs comptes | Oui | — | — |
| Liste, recherche et détail des colis | Tous les colis non archivés | Ses envois | Ses affectations |
| Créer un colis | Oui | Pour lui-même | — |
| Corriger, archiver, affecter | Oui | — | — |
| Avancer le statut | — | — | Colis affecté uniquement |
| Suivi privé | Oui | Ses envois | — |
| Journal détaillé, archives comprises | Oui | — | — |
| Consulter et marquer les notifications | — | Les siennes | — |
| Profil et mot de passe | Oui | Oui | Oui |

Les filtres, la pagination et le total respectent le profil. Un filtre incompatible renvoie une liste vide. L’API retourne `401` avec `WWW-Authenticate: Bearer` pour une authentification invalide, `403` pour une opération interdite au rôle, `404` pour une ressource absente ou hors périmètre, `409` pour un conflit et `422` pour une entrée invalide.

## Tests isolés

```powershell
.\scripts\test-api.ps1
.\scripts\test-api.ps1 -Demo
.\scripts\test-api.ps1 -Swagger
```

La première commande applique les migrations puis lance pytest sur PostgreSQL 16 temporaire en mémoire. Elle mesure la couverture globale des `app/**/service.py` avec pytest-cov, y compris les fichiers jamais importés. Les lignes manquantes apparaissent dans le terminal et dans [htmlcov/index.html](htmlcov/index.html). En dessous de 80 %, la commande échoue. La deuxième rejoue une livraison. La troisième démarre [Swagger de test](http://127.0.0.1:8010/docs) sur une base jetable avec une clé JWT aléatoire propre au processus. Elle exige la configuration explicite du seed. Arrêter avec Ctrl+C. Aucun volume de développement n’est monté.

Pour une base de test personnelle, configurer `TEST_DATABASE_URL` vers une base PostgreSQL dédiée, vide et migrée, dont le nom se termine par `_test`, puis lancer la commande suivante. Sans cette variable, pytest ignore les tests PostgreSQL et le résultat reste partiel. Pour tester aussi les conteneurs, voir [la vérification isolée de Compose](DOCKER.md#vérification-isolée).

```powershell
uv run python -m pytest -q -ra --cov --cov-config=.coveragerc --cov-report=term-missing --cov-report=html --cov-fail-under=80
```
