# YouLogiX · Développement local

Décompresse le ZIP dans un dossier temporaire. Copie son contenu à la racine de YouLogiX, à côté de app/. Garde ton requirements.txt s’il est identique. Fusionne les fichiers qui existent déjà, notamment .gitignore et app/main.py. La cible Uvicorn est app.main:app. Garde la route GET /api/v1/health pour le contrôle de santé.

## Premier démarrage sous Windows

Ouvre Docker Desktop en mode conteneurs Linux et PowerShell à la racine du projet. Ces commandes créent le fichier .env avec deux mots de passe locaux différents si le fichier est absent.

```powershell
if (!(Test-Path .env)) {
  (Get-Content .env.example) -replace '^POSTGRES_PASSWORD=$', ('POSTGRES_PASSWORD=' + [guid]::NewGuid().ToString('N')) -replace '^PGADMIN_DEFAULT_PASSWORD=$', ('PGADMIN_DEFAULT_PASSWORD=' + [guid]::NewGuid().ToString('N')) | Set-Content .env -Encoding ascii
}
docker compose config --quiet
docker compose up -d --build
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
