# YouLogiX · Développement local

La cible Uvicorn est `app.main:app`. La route `GET /api/v1/health` assure le contrôle de santé.

## Premier démarrage sous Windows

Ouvrir Docker Desktop en mode conteneurs Linux et PowerShell à la racine du projet. [Préparer le fichier .env et la clé JWT](README.md#installation-sous-powershell) avant de lancer les services.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose ps
```

Si .env existe déjà, complète les variables manquantes depuis .env.example. Pour le mot de passe PostgreSQL intégré à l’URL, utilise uniquement des lettres et des chiffres. Ne publie jamais .env. Les identifiants des volumes persistants sont initialisés au premier lancement. Modifier .env ensuite ne modifie pas les mots de passe déjà enregistrés.

## Vérification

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

Le code de app/ est monté en lecture seule avec rechargement automatique. Le conteneur installe les dépendances avec uv. Ce socle ne crée aucune table métier. Les migrations Alembic viendront au ticket PostgreSQL.
