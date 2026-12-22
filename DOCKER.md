# YouLogiX · Développement local

La cible Uvicorn est `app.main:app`. La route `GET /api/v1/health` assure le contrôle de santé.

## Premier démarrage sous Windows

Ouvrir Docker Desktop en mode conteneurs Linux et PowerShell à la racine du projet. [Préparer le fichier .env et la clé JWT](README.md#installation-sous-powershell) avant de lancer les services.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api alembic current
docker compose ps
```

Si .env existe déjà, complète les variables manquantes depuis .env.example. Pour le mot de passe PostgreSQL intégré à l’URL, utilise uniquement des lettres et des chiffres. Ne publie jamais .env. Les identifiants des volumes persistants sont initialisés au premier lancement. Modifier .env ensuite ne modifie pas les mots de passe déjà enregistrés.

## Vérification isolée

Les commandes suivantes utilisent des projets temporaires. Elles ne chargent aucune donnée dans la base de développement. Utiliser une version de Compose qui accepte `!override` et `!reset`.

```powershell
docker compose config --quiet
.\scripts\test-compose.ps1
.\scripts\test-compose.ps1 -WithLLM
.\scripts\test-api.ps1
```

`test-compose.ps1` combine `compose.yaml` et `compose.test.yaml` sous un nom de projet aléatoire. Le script utilise `.env.example` et génère des secrets temporaires. Les données de PostgreSQL et de pgAdmin restent en mémoire, les ports sont attribués sur la boucle locale et le code vient de l’image construite. Le script attend les sondes, applique les migrations, exécute `alembic check`, vérifie la santé HTTP et lance le seed. Il recrée le conteneur API puis relance le seed pour retrouver les données existantes. À la fin, le script arrête le projet temporaire sans supprimer de volume.

L’option `-WithLLM` ajoute le modèle local, attend sa sonde et soumet une question générale au chatbot public. L’image du modèle est volumineuse. Les tests de `test-api.ps1` utilisent `httpx.MockTransport` et fonctionnent sans cette image. Ils lancent PostgreSQL 16 sur un autre port temporaire, appliquent Alembic et vérifient le seuil global de couverture de 80 %.

## Services et persistance

Les quatre services partagent le réseau privé `youlogix-network`. Les ports publiés sont liés à `127.0.0.1`. La base reste interne au réseau. L’API et pgAdmin attendent que PostgreSQL soit prêt. Une panne du modèle ne bloque pas les fonctions logistiques.

| Service | Sonde | Données et accès |
|---|---|---|
| `api` | `GET /api/v1/health` | Port 8000. La sonde vérifie le processus HTTP. |
| `db` | `pg_isready` | `postgres_data` monté dans `/var/lib/postgresql/data` |
| `pgadmin` | `GET /misc/ping` | Port 5050. `pgadmin_data` monté dans `/var/lib/pgadmin` |
| `llm` | `GET /health` | `LLM_BASE_URL=http://llm:8000` depuis l’API et port 8001 sur l’hôte |

En développement, les deux volumes nommés sont réutilisés au redémarrage du même projet. Le fichier de test remplace ces montages par des systèmes de fichiers temporaires.

## Vérification locale

- Swagger sur http://localhost:8000/docs
- Santé du processus sur http://localhost:8000/api/v1/health
- pgAdmin sur http://localhost:5050 avec PGADMIN_DEFAULT_EMAIL et PGADMIN_DEFAULT_PASSWORD du fichier .env. Dans Register > Server, choisis YouLogiX comme nom, puis dans Connection indique db comme hôte, 5432 comme port, youlogix comme base et utilisateur, puis POSTGRES_PASSWORD comme mot de passe. PostgreSQL reste sur le réseau Docker.

Pour tester la connexion réelle depuis le conteneur API, lance la commande suivante. Le résultat attendu est 1.

```powershell
docker compose exec api python -c "import os, sqlalchemy as sa; engine=sa.create_engine(os.environ['DATABASE_URL']); print(engine.connect().scalar(sa.text('SELECT 1')))"
```

## Commandes utiles

- Journaux de démarrage — `docker compose logs --tail 80 api db pgadmin`
- Arrêt avec conservation des volumes — `docker compose down`
- Redémarrage — `docker compose up -d`
- Après modification de requirements.txt — `docker compose up -d --build api`

En développement, `app/` est monté en lecture seule avec rechargement automatique. Le Dockerfile installe les dépendances avec uv et inclut le code, `alembic.ini` et les migrations. Appliquer explicitement `alembic upgrade head` avant le premier accès métier. La révision `b904dc72a18f` conserve les comptes destinataires historiques en les désactivant. Le [seed](README.md#démonstration) reste facultatif et réservé aux environnements de test ou de développement.
