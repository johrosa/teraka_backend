# Teraka Backend

This repository contains the backend services for the Teraka platform, including the Django web application, PostgreSQL/PostGIS database support, and PostgREST API exposure.

## Purpose

The backend provides:
- Django-based REST and admin services
- PostgREST API access to database tables and views
- PostGIS-enabled spatial data storage
- Authentication and authorization for the Teraka frontend and plugin clients

## Architecture

The production-like stack includes:
- External PostgreSQL/PostGIS service for spatial data storage (not created by this Compose stack)
- `postgrest` for automatically exposing database tables as REST endpoints
- `backend` running Django via Gunicorn in production; the Windows launcher is a local development tool
- `adminer` for optional database web administration

## Key files

- `Dockerfile` — builds the backend image with Python, GDAL, and project dependencies
- `docker-compose.prod.yml` — production-like Docker Compose configuration
- `docker/nginx.conf` — proxy HTTP et distribution des fichiers statiques
- `run_servers.py` — unified launcher for Django and PostgREST in local / development mode
- `requirements.txt` — Python dependencies

## Documentation

Documentation transversale de la plateforme (édition du 7 décembre 2026) :

- [Livraison client Word/PDF et bordereau de réception](../mrv_teraka/docs/livraison/client/README.md)
- [Dossier de livraison client](docs/DOSSIER_LIVRAISON_CLIENT_TERAKA.md)
- [Cahier de recette et registre des réserves](docs/CAHIER_RECETTE_TERAKA.md)
- [Rapport de développement](docs/RAPPORT_DEVELOPPEMENT_PLATEFORME.md)
- [Manuel utilisateur — QGIS, Mergin Maps et interface web](../mrv_teraka/docs/MANUEL_UTILISATEUR_PLATEFORME.md)
- [Guide des migrations, sauvegardes et changements de base](docs/GUIDE_MIGRATIONS_BASE_DONNEES.md)
- [Index documentaire](docs/README.md)

Références historiques (certains fichiers peuvent ne pas être présents dans cette copie) :

- [Environment variables](ENVIRONMENT_VARIABLES.md) — configuration values for Django, PostgreSQL, PostgREST, CORS, and local tooling.
- [RBAC guide](RBAC_GUIDE.md) — current admin workflow for role-based access control.
- [Groups/Roles deployment](DEPLOYMENT_GROUPS_ROLES_SYNC.md) — sync Django Groups with PostgreSQL Roles on deployment.
- [Management API reference](API_MANAGEMENT_VIEWS.md) — backend monitoring, validation, statistics, and export endpoints.
- [Troubleshooting](TROUBLESHOOTING.md) — common startup and runtime issues.

## Deployment

### Docker Compose

Depuis la racine du projet, copier `.env.example` vers `.env` (`copy .env.example .env` sous Windows, `cp .env.example .env` sous Linux).
Adapter `DB_PASSWORD` et `DJANGO_SECRET_KEY` (au moins 32 caractères), puis :

```bash
docker compose config --quiet
docker compose up -d --build
```

Accès par défaut :
- Application et fichiers statiques : http://localhost:8081/admin/
- Django direct : http://localhost:8050/ (sans les fichiers statiques Nginx)
- PostgREST : http://localhost:3050/
- PostgreSQL : conteneur externe `postgresql`, port interne 5432

Les ports hôte sont configurables avec `HTTP_PORT`, `DJANGO_PORT`, `POSTGREST_PORT` et `POSTGRES_PORT`. Les ports internes restent fixes.
PostgREST est configuré par les variables Compose, sans charger `api/postgrest.conf`.
Sa clé JWT est identique à celle de Django.

### Réutiliser le conteneur `postgresql`

Compose utilise maintenant le conteneur existant `postgresql` et ne crée plus de serveur PostgreSQL ni de volume pour la base.
Renseigner dans `.env` les identifiants de la base existante : `DB_HOST=postgresql`, `DB_PORT=5432` (port interne), `DB_NAME`, `DB_USER`, `DB_PASSWORD`.

Créer une fois le réseau partagé et y connecter le conteneur existant :

```bash
docker network create teraka_network
docker network connect teraka_network postgresql
```

Si le réseau existe déjà ou si le conteneur y est déjà connecté, ignorer uniquement l'erreur correspondante. On peut aussi réutiliser un réseau Docker personnalisé existant en définissant `DOCKER_NETWORK` dans `.env`.

Vérifier PostGIS dans la base choisie (adapter utilisateur et base) :

```bash
docker exec postgresql psql -U postgres -d teraka -c "SELECT extversion FROM pg_extension WHERE extname = 'postgis';"
```

PostGIS doit être installé sur le serveur et activé dans cette base. Les tables métier (`users`, etc.) doivent déjà exister : les modèles `managed=False` ne sont pas créés par Django. Si elles sont absentes, restaurer un dump de la base métier avant les migrations.

```bash
docker compose run --rm backend python manage.py migrate
docker compose run --rm backend python manage.py sync_groups_roles --create
docker compose run --rm backend python manage.py sync_rbac_permissions --create
docker compose up -d --build
```

Le rôle PostgREST `web_anon` doit aussi exister dans la base. Les services ne gèrent plus le démarrage ni la disponibilité de PostgreSQL : démarrer `postgresql` avant cette stack.

Les exemples supposent `DB_USER=postgres` et `DB_NAME=teraka`.
Les migrations sont explicites pour permettre la restauration préalable du schéma métier.
Les fichiers media et statiques utilisent des volumes persistants. La base reste gérée par le conteneur externe. Le code est intégré à l'image ; reconstruire après modification.

```bash
docker compose logs -f backend postgrest
docker compose --profile tools up -d adminer
docker compose down
```

Adminer est facultatif, accessible sur http://localhost:8080/ (serveur : `postgres`). `down` conserve les volumes ; `down -v` supprime les volumes media et statiques de cette stack.

Pour utiliser le fichier de production et activer le service de sauvegarde existant :

```bash
docker compose -f docker-compose.prod.yml --profile backups up -d --build
```

Configurer les paramètres SMTP et de sauvegarde de `.env.example` dans ce cas. Les dumps sont écrits dans `./backups`. Pour une exposition publique, configurer HTTPS sur le proxy frontal.

### Running locally without Docker

The local QGIS plugin connects to `http://127.0.0.1:8051` in **Django** mode.
Port `8050` can remain assigned to the remote server forwarded by VS Code.
PostgREST runs on `3050`, and Django forwards `/api/data/` to
`http://127.0.0.1:3050`. Use an account from the local database; tokens issued
by the remote server cannot authenticate against the local stack.
Run `python manage.py migrate` before the first launch so the application
`ADMIN` role has the schema and table permissions required by PostgREST.

On Windows, run `run_servers.bat`. It preserves the active Python/Conda
environment and rejects ports already in use. It does not require a Conda
environment named `teraka`.

Custom ports must be passed to the launcher so the child processes and the
proxy use the same configuration:

```bash
python run_servers.py --django-port 8051 --postgrest-port 3050
```

On Windows, use the launcher script and the local Python environment:

```bash
python run_servers.py --env production
```

Note: on Windows, `run_servers.py` falls back to Django `runserver` for production mode because Gunicorn depends on `fcntl`.

### Database Migrations

After pulling new code or setting up the environment, always run migrations to apply schema changes:

```bash
python manage.py migrate
```

This applies all pending migrations from the core app (and other Django apps) in sequence:
- `0001_initial` — initial schema
- `0002_role_model` — UserRole and Role models
- `0003_fieldmapping` — FieldMapping model for QGIS integration
- `0004_add_users_role_enum_rbac_roles` — PostgreSQL role enum and RBAC configuration
- `0005_audit_log` — tamper-evident audit log table, pgcrypto function, and triggers
- `0006_alter_userrole_options` — UserRole metadata updates
- `0007_audit_view` — readable audit view joining with user emails
- `0008-0014_*` — User auth fields, UUID defaults, FK conversions

**Important for Docker environments:**
If running Docker Compose, execute migrations within the container:

```bash
docker compose -f docker-compose.prod.yml exec backend python manage.py migrate
```

### Bosquet history: PostgreSQL error 42703 on `operateur_id`

If an update to `bosquet_gps` fails because `bosquet_geom_historique.operateur_id`
does not exist, inspect the database used by the failing API (local and remote
deployments may have different trigger definitions):

```bash
python manage.py diagnose_bosquet_history
python manage.py migrate core 0021
python manage.py diagnose_bosquet_history
```

The diagnostic only reads column and trigger definitions. Migration `0021`
restores the managed history function to write `uuid_operateur`, as required by
the history table. It preserves the previous geometry, operator, verifier and
area when the geometry changes. Audit triggers are retained. If a different
active legacy trigger still inserts `operateur_id`, the migration stops and names
it; review its definition from the diagnostic before changing that custom function.
The migration does not add a duplicate operator column or republish bosquet data.
Deploy the updated code and run these commands in the backend environment of
the failing API. With production Compose, prefix each command with
`docker compose -f docker-compose.prod.yml exec backend`.

### Django Groups ↔ PostgreSQL Roles Sync

After deployment, synchronize Django Groups with PostgreSQL Roles and RBAC permissions:

```bash
# Sync roles/groups
python manage.py sync_groups_roles --create
# Preview permission sync
python manage.py sync_rbac_permissions --dry-run
# Apply permission sync
python manage.py sync_rbac_permissions --create
```

This ensures:
- All PostgreSQL roles have corresponding Django Groups
- All Django Groups have corresponding Roles
- Signals keep them in sync automatically going forward

**For deployment checklist, see:** [DEPLOYMENT_GROUPS_ROLES_SYNC.md](DEPLOYMENT_GROUPS_ROLES_SYNC.md)

## Inspect the database schema

Export the generated model definitions to a new file, then review and merge
the relevant changes into `core/models.py`.

```bash
python manage.py export_db_models --output /tmp/teraka_db_models.py
```

The command refuses to overwrite existing files. Keep the custom `Users`
model and its admin forms in source control. Shell redirection with `>`
can truncate its destination before Django starts.

## Access URLs

- Django admin: `http://localhost:8081/admin/`
- Login API: `http://localhost:8081/api/login/`
- PostgREST API: `http://localhost:3050`
- Adminer: `http://localhost:8080`
