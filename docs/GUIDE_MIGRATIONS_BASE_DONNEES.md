# Guide d'exploitation — Migrations et changements de base Teraka


Référence : TER-MIG-01 · Version 1.1 · 7 décembre 2026 · Édition client.

Public : équipe de maintenance, administrateurs PostgreSQL et responsables
de déploiement. Ce guide accompagne le
[rapport de développement](RAPPORT_DEVELOPPEMENT_PLATEFORME.md) et le
[manuel utilisateur](../../mrv_teraka/docs/MANUEL_UTILISATEUR_PLATEFORME.md).

Les commandes ci-dessous sont des procédures à adapter puis exécuter dans
l’environnement concerné. Les résultats effectivement constatés sur la cible
sont présentés dans le [cahier de recette](CAHIER_RECETTE_TERAKA.md).
Les exemples principaux utilisent PowerShell, PostgreSQL accessible sur le poste
et les deux dépôts voisins. Les variantes Docker sont indiquées séparément.

## 1. Identifier l'opération

| Opération | Outil | Effet | Sauvegarde nécessaire avant écriture |
|---|---|---|---|
| Déployer des migrations versionnées | `manage.py migrate` | Modifie le schéma ou les données selon les migrations | Dump complet, rôles et fichiers associés |
| Modifier une table métier non gérée | Migration SQL relue / script DDL versionné | Modifie une table externe à la gestion automatique Django | Même sauvegarde, avec essai sur clone |
| Importer des couches QGIS | Assistant Projet / API | Insère ou met à jour les données | Base et couches source |
| Publier une mission | Validation puis publication du plugin | Ajouts, mises à jour et suppressions possibles | Base et dossier complet de mission |
| Changer de serveur ou de base | Dump, restauration et reconfiguration | Déplace le stockage central | Base, rôles, extensions, fichiers et configuration |
| Changer de version PostgreSQL/PostGIS | Procédure de montée de version dédiée | Change le moteur et les extensions | Sauvegarde restaurée en essai ; procédure DBA validée |

**Règle du projet :** de nombreuses tables, y compris `users`, sont déclarées
`managed=False`. `migrate` ne reconstitue pas le schéma métier dans une base vide.
Restaurer un schéma ou un dump métier compatible avant de migrer l'application.

## 2. Préparer l'intervention

1. Désigner le responsable, la fenêtre d'intervention et les critères de retour arrière.
2. Relever les commits backend et plugin, les versions PostgreSQL, PostGIS,
   PostgREST, Python, Django et QGIS réellement utilisées.
3. Identifier sans ambiguïté la base : hôte, port, nom, utilisateur et environnement.
4. Examiner les migrations en attente et les modifications de schéma métier.
5. Recenser les missions hors ligne qui utilisent encore l'ancien schéma.
6. Vérifier l'espace libre, les accès DBA, la sauvegarde et son emplacement hors serveur.
7. Répéter l'opération et la restauration sur une base isolée avec des données représentatives.
8. Pour l'intervention réelle, bloquer les écritures de tous les producteurs :
   plugin, accès PostgREST direct, web, imports et autres outils connectés.

Arrêter seulement Django ne suffit pas si PostgREST ou des clients SQL restent
accessibles. Une sauvegarde destinée au retour arrière doit être prise après le
gel final des écritures. Informer l'équipe des missions qui devront attendre la
réouverture.

### 2.1 Répertoire et erreurs de commandes

Exécuter les commandes Django depuis `backend_django`, avec son environnement
Python activé. Exemple de répertoire à adapter à l’installation :

```powershell
Set-Location 'C:\Teraka\backend_django'
python --version
python -m django --version
pg_dump --version
psql --version
```

Sous PowerShell, un programme natif peut échouer sans arrêter le bloc suivant.
Après chaque commande critique, contrôler `$LASTEXITCODE` ; ne pas poursuivre en
cas de code non nul. Les exemples de sauvegarde et restauration incluent ce
contrôle explicitement. Les paramètres de connexion affichés ne doivent contenir
aucun mot de passe ni clé JWT.

### 2.2 Configuration locale et Docker

`config/settings.py` lit les variables d'environnement. Il ne charge pas
automatiquement `.env`. Compose utilise `.env` pour ses substitutions ; ce
comportement ne s'applique pas automatiquement à `python manage.py` en local.
Ne pas exécuter un fichier `.env` comme un script PowerShell.

Configurer dans la session locale, avec les vraies valeurs du déploiement :

```powershell
$env:DB_ENGINE = 'django.contrib.gis.db.backends.postgis'
$env:DB_HOST = '127.0.0.1'
$env:DB_PORT = '5432'
$env:DB_NAME = 'teraka'
$env:DB_USER = 'postgres'
$dbCredential = Get-Credential -UserName $env:DB_USER -Message 'Identifiants de la base cible'
$env:DB_PASSWORD = $dbCredential.GetNetworkCredential().Password
```

`DATABASE_URL`, si présente, remplace les paramètres de connexion individuels
dans Django. Vérifier sa présence sans l'afficher :

```powershell
Test-Path Env:DATABASE_URL
```

Choisir un mode de configuration unique. Pour utiliser exclusivement les
variables `DB_*` dans cette session, retirer la variable concurrente :

```powershell
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
```

La clé `DJANGO_SECRET_KEY` doit venir du gestionnaire de secrets de l'environnement.
Utiliser la même clé pour Django et PostgREST. Ne pas recopier les secrets de
développement des sources dans une installation publique. Éviter de changer la
clé pendant une migration de données ; une rotation doit aussi prévoir la
reconnexion des utilisateurs et la coordination des services.

## 3. Faire l'état des lieux sans écriture

```powershell
python manage.py check
python manage.py showmigrations
python manage.py migrate --plan
python manage.py diagnose_write_safety
python manage.py diagnose_bosquet_history
```

Ces commandes examinent la configuration, l'historique, les contraintes,
séquences, transactions et triggers. `diagnose_write_safety` utilise une
transaction en lecture seule et ne consomme pas de valeur de séquence. Lire les
anomalies rapportées : un code de sortie sans erreur ne signifie pas que le
rapport ne contient aucun point à traiter. `check` ne prouve pas à lui seul que
toutes les tables métier existent.

Pour vérifier l'identité de connexion et les objets de base :

```powershell
python manage.py dbshell
```

Puis, dans `psql` :

```sql
SELECT current_database(), current_user, inet_server_addr(), inet_server_port();
SELECT version();
SELECT extname, extversion FROM pg_extension
WHERE extname IN ('postgis', 'pgcrypto');
SELECT to_regclass('public.users'), to_regclass('public.communes'),
       to_regclass('public.bosquet_gps');
SELECT rolname, rolcanlogin, rolsuper FROM pg_roles
WHERE rolname IN ('web_anon', 'authenticator', 'ADMIN');
SELECT app, name, applied FROM django_migrations
WHERE app = 'core' ORDER BY name;
\q
```

L'absence de `django_migrations` est possible avant le premier déploiement. Une
table métier absente impose une restauration ou l'application du schéma métier
validé. L'extension PostGIS doit être disponible sur le serveur, puis activée dans
la base ; une extension manquante ne se résout pas par un changement de modèle.
Le rôle SQL `web_anon` doit exister avant la migration `0015`, qui lui attribue
des droits. Le restaurer ou le provisionner selon le script de rôles validé
avant le premier `migrate`. Avec un compte de connexion PostgREST distinct,
vérifier aussi ses appartenances aux rôles qu'il devra assumer.

Pour une migration particulière, afficher son SQL avant exécution :

```powershell
python manage.py sqlmigrate core 0024
```

Le SQL affiché ne remplace pas la lecture du fichier : les migrations Python et
les conditions SQL peuvent dépendre des données et des fonctions présentes.

## 4. Sauvegarder avant intervention

Un dump de base ne contient pas les rôles globaux PostgreSQL. Préserver aussi les
rôles, les appartenances, les propriétaires, les configurations de service et les
fichiers métier hors base. Le dump au format personnalisé et les objets globaux
répondent à des besoins distincts selon les documentations
[pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) et
[pg_dumpall](https://www.postgresql.org/docs/current/app-pg-dumpall.html).

### 4.1 Sauvegarde depuis le poste avec les outils PostgreSQL

Utiliser une version de `pg_dump` compatible avec le serveur ; ne pas employer un
client plus ancien que le serveur à exporter. Pour un transfert vers un autre
moteur majeur, valider aussi la compatibilité de restauration. Les exemples
supposent que l'état des lieux a confirmé que `DB_*` cible la bonne base.

```powershell
$env:PGHOST = $env:DB_HOST
$env:PGPORT = $env:DB_PORT
$env:PGUSER = $env:DB_USER
$env:PGDATABASE = $env:DB_NAME
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupDir = Join-Path $PWD "backups\avant_migration_$stamp"
New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
$dumpFile = Join-Path $backupDir 'teraka.dump'
$globalsFile = Join-Path $backupDir 'globals.sql'

pg_dump -W --format=custom --file "$dumpFile"
if ($LASTEXITCODE -ne 0) { throw 'Échec du dump : intervention à arrêter.' }

pg_dumpall -W --globals-only --no-role-passwords --file "$globalsFile"
if ($LASTEXITCODE -ne 0) { throw 'Échec de la sauvegarde des objets globaux.' }

pg_restore --list "$dumpFile"
if ($LASTEXITCODE -ne 0) { throw 'Archive illisible : ne pas migrer.' }
Get-FileHash -Algorithm SHA256 -LiteralPath $dumpFile
Get-FileHash -Algorithm SHA256 -LiteralPath $globalsFile
Get-Item -LiteralPath $dumpFile,$globalsFile | Select-Object Name,Length,LastWriteTime
```

`-W` demande le mot de passe sans le mettre dans la commande. Si le compte
applicatif ne peut pas exporter tous les objets globaux, réaliser cette étape
avec un compte DBA autorisé. Ne pas considérer un dump incomplet comme suffisant.

Utiliser `--file` pour l'archive binaire ; éviter un pipeline ou une redirection
texte PowerShell. La liste et l'empreinte vérifient l'archive et son transfert,
mais seule une restauration suivie de contrôles prouve son utilité opérationnelle.

L’option `--no-role-passwords` écarte les empreintes de mots de passe SQL ;
les secrets devront être réattribués par le canal protégé lors de la reprise.
L’export peut contenir des rôles d’autres applications du cluster : protéger
son accès et faire examiner sa restauration par le DBA.

### 4.2 Sauvegarde avec le conteneur PostgreSQL existant

Variante quand les outils PostgreSQL ne sont pas installés sur le poste.
Sur la cible de référence, le conteneur PostgreSQL fournit les outils 18.6. Adapter
`postgresql`, le compte et la base à l'état des lieux. Le serveur doit rester
disponible pendant le dump. Le compte ci-dessous est à confirmer dans la fiche
d’environnement ; son secret est fourni par le mécanisme d’accès protégé.

```powershell
$terakaPgUser = 'admin'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupDir = Join-Path $PWD "backups\avant_migration_$stamp"
New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
$dumpFile = Join-Path $backupDir 'teraka.dump'
$globalsFile = Join-Path $backupDir 'globals.sql'
docker exec postgresql pg_dump -U $terakaPgUser -d teraka -Fc -f "/tmp/teraka_$stamp.dump"
if ($LASTEXITCODE -ne 0) { throw 'Échec du dump dans le conteneur.' }
docker cp "postgresql:/tmp/teraka_$stamp.dump" (Join-Path $backupDir 'teraka.dump')
if ($LASTEXITCODE -ne 0) { throw 'Échec de copie du dump vers le poste.' }
docker exec postgresql pg_dumpall -U $terakaPgUser --globals-only --no-role-passwords -f "/tmp/globals_$stamp.sql"
if ($LASTEXITCODE -ne 0) { throw 'Échec de sauvegarde des rôles.' }
docker cp "postgresql:/tmp/globals_$stamp.sql" (Join-Path $backupDir 'globals.sql')
if ($LASTEXITCODE -ne 0) { throw 'Échec de copie des rôles.' }
docker exec postgresql pg_restore --list "/tmp/teraka_$stamp.dump"
if ($LASTEXITCODE -ne 0) { throw 'Archive illisible.' }
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $backupDir 'teraka.dump')
```

L'authentification interne au conteneur doit être configurée. En cas de refus,
utiliser le mécanisme de secrets prévu par l'exploitation plutôt que d'inclure
le mot de passe dans la ligne de commande. Copier ensuite la sauvegarde sur un
stockage distinct du serveur, vérifier l'empreinte après copie et nettoyer les
copies temporaires selon la politique de conservation.

### 4.3 Ce qui doit être sauvegardé en complément

- Les médias, documents et photos réellement utilisés, y compris leurs chemins.
- Les volumes Docker media si utilisés ; relever leurs noms avec `docker volume ls`.
- Les projets QGIS, GeoPackages, pièces jointes et dossiers Mergin actifs.
- Les dossiers `mergin_workflows/projects` et `mergin_workflows/backups`.
- Les mappings, règles métier, matrice RBAC et scripts SQL validés.
- Les configurations `.env`, proxy et services, dans un stockage sécurisé distinct.
- Les commits et versions permettant de reconstruire l'ancienne livraison.

Ne pas utiliser `/api/export/`, `dumpdata` seul ou les JSON de mission comme
sauvegarde complète du schéma PostGIS, des triggers, permissions et données.

## 5. Restaurer sur une base isolée et faire une répétition

### 5.1 Préparer les rôles et le moteur

Choisir un serveur de test ou un cluster jetable, avec les extensions PostGIS et
pgcrypto installables et une version compatible. Aucun client de production ne
doit pouvoir écrire dans cette base.

Faire relire `globals.sql` : les rôles sont globaux au cluster. Préparer un script
`globals_cible_revu.sql` adapté à la cible : conserver les appartenances requises,
éviter la création de rôles déjà présents (notamment `postgres`) et exclure les
objets d'autres applications. Le fichier original reste la sauvegarde de référence.
Après cette revue, exécuter le script adapté :

```powershell
$reviewedGlobalsFile = Join-Path $backupDir 'globals_cible_revu.sql'
if (-not (Test-Path -LiteralPath $reviewedGlobalsFile)) { throw 'Préparer le script des rôles pour la cible avant de continuer.' }
psql -X -W -h 'HOTE_TEST' -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -f "$reviewedGlobalsFile"
if ($LASTEXITCODE -ne 0) { throw 'Restauration des objets globaux interrompue.' }
```

Remplacer `HOTE_TEST` par le vrai nom. Sur un cluster partagé, provisionner
uniquement les rôles et appartenances nécessaires à partir d'un script relu ;
ne pas rejouer aveuglément l'ensemble du cluster source. Un rôle déjà existant
peut faire échouer le script : analyser cette différence plutôt que continuer
avec les erreurs ignorées.

### 5.2 Restaurer le dump

Exemple d'une nouvelle base locale de répétition. Le nom est volontairement
distinct de `teraka`. Les rôles propriétaires et bénéficiaires des permissions
du dump doivent exister au préalable.

```powershell
createdb -W -h 127.0.0.1 -p 5432 -U postgres -T template0 teraka_repetition
if ($LASTEXITCODE -ne 0) { throw 'Création impossible ; vérifier que la base cible est neuve.' }
pg_restore -W -h 127.0.0.1 -p 5432 -U postgres -d teraka_repetition --exit-on-error --single-transaction "$dumpFile"
if ($LASTEXITCODE -ne 0) { throw 'Restauration en échec ; ne pas basculer.' }
```

Cette procédure restaure le schéma et les données dans une base vide. Elle ne
supprime pas une base existante et ne mélange pas des migrations neuves à un
schéma précréé. Les extensions doivent être disponibles sur la cible ; adapter
la procédure avec le DBA si le fournisseur les préinstalle.

Ne pas ajouter systématiquement `--no-owner` ou `--no-acl` : ces options changent
les propriétaires ou omettent les permissions dont dépend PostgREST. Si elles
sont nécessaires sur un hébergeur, prévoir explicitement la reconstitution des
droits et une recette complète des rôles.

### 5.3 Répéter l'évolution sur la copie

Dans un terminal réservé au test, pointer `DB_NAME` sur `teraka_repetition`,
vérifier `DATABASE_URL` et l'identité effective, puis appliquer les étapes des
sections 6 à 9. Ne pas lancer les services locaux habituels si leurs ports ou
leur configuration les feraient utiliser la production.

Contrôler les effectifs des tables critiques avant et après, les UUID, les
relations, les SRID, les géométries, les séquences et les droits. Comparer aussi
des fiches et pièces jointes représentatives. Mesurer la durée et les blocages.
Une restauration réussie sans ces contrôles n'est pas une recette fonctionnelle.

## 6. Développer une nouvelle migration

Cette étape concerne le développement. En production, déployer les migrations
déjà créées et relues ; ne pas les régénérer à chaque serveur.

### 6.1 Modèle géré par Django

```powershell
python manage.py makemigrations core --name description_du_changement
python manage.py migrate --plan
```

Remplacer `description_du_changement` par un nom explicite, relire le fichier
créé, afficher son SQL avec `sqlmigrate`, tester sur une restauration et conserver
modèles et migration dans le même commit. Pour repérer une modification de modèle
sans migration :

```powershell
python manage.py makemigrations --check --dry-run
```

Cette vérification compare l'état des modèles aux fichiers de migration ; elle
ne compare pas exhaustivement le schéma SQL réel aux modèles.

### 6.2 Table métier `managed=False`

Modifier seulement `core/models.py` ne suffit pas. Préparer du DDL versionné,
par exemple dans une migration explicite :

```powershell
python manage.py makemigrations core --empty --name evolution_schema_metier
```

Compléter le fichier avec des opérations `RunSQL` et un retour arrière réalisable,
ou documenter clairement son caractère irréversible. Si nécessaire, séparer
l'état Django et les opérations SQL avec `SeparateDatabaseAndState`. Vérifier
les dépendances, les propriétaires des objets et les droits requis.

Pour renommer ou retirer une colonne, préférer une évolution par étapes : ajouter
la nouvelle structure compatible, transférer et vérifier les données, adapter
backend et plugin, terminer les missions anciennes, puis retirer l'ancienne
structure dans une livraison ultérieure. Avant `NOT NULL`, unicité ou clé
étrangère, rechercher et corriger explicitement les violations.

### 6.3 Conserver le modèle utilisateur personnalisé

Pour observer le schéma sans écraser le code applicatif :

```powershell
$schemaSnapshot = Join-Path $env:TEMP ('teraka_schema_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.py')
python manage.py export_db_models --output "$schemaSnapshot"
if ($LASTEXITCODE -ne 0) { throw 'Export de schéma en échec.' }
```

La commande refuse un fichier déjà existant. Comparer ensuite les modèles et
reporter seulement les changements utiles. Préserver `Users`, son manager, les
formulaires et méthodes d'authentification. Éviter `inspectdb > core/models.py` :
la redirection peut tronquer ce fichier avant même le démarrage de Django.

### 6.4 Contrat à mettre à jour ensemble

| Changement SQL | Éléments à réexaminer |
|---|---|
| Nouvelle colonne / nouveau type | Modèle Django, admin, mapping de champs et conversion du client |
| Nouvelle clé / unicité | `pk_field`, `conflict_field`, UUID et contraintes d'upsert |
| Nouvelle relation | Ordre d'import des parents, références de validation, formulaires QGIS |
| Géométrie / SRID | Modèle GIS, mapping géométrique, GeoPackages et projets mobiles |
| Statut / enum | Valeurs autorisées, règles métier, formulaires et clients anciens |
| Nouvelle table | Schéma exposé PostgREST, privilèges SQL, matrice RBAC et listes du plugin |
| Trigger / fonction | Audit, historique bosquet, permissions et diagnostics |

## 7. Appliquer les migrations

### 7.1 En local ou sur un serveur sans Compose

Après sauvegarde vérifiée, gel des écritures et répétition réussie :

```powershell
python manage.py showmigrations core
python manage.py migrate --plan
python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Migration échouée : garder les écritures bloquées.' }
python manage.py showmigrations core
python manage.py migrate --check
python manage.py check
python manage.py diagnose_write_safety
python manage.py diagnose_bosquet_history
```

Examiner chaque résultat avant le suivant. Ne pas exécuter deux processus de
migration en parallèle. Garder le journal de sortie avec l'identifiant de
livraison, sans secrets. Les migrations PostgreSQL sont généralement
transactionnelles, mais vérifier les opérations et le paramètre `atomic` de
chaque migration ; ne pas supposer que toute intervention est annulable.

### 7.2 Avec Docker Compose

Les exemples suivants utilisent uniquement `docker-compose.prod.yml`. Pour une
installation reposant sur `docker-compose.yml`, retirer `-f docker-compose.prod.yml`
de **toutes** les commandes de la procédure. Conserver le même répertoire,
fichier `.env`, nom de projet et éventuel paramètre `-p` que l'installation
existante, afin de viser les bons conteneurs et volumes.

Au premier déploiement seulement, si nécessaire :

```powershell
docker network create teraka_network
docker network connect teraka_network postgresql
```

Ne pas ignorer une erreur autre que « réseau déjà existant » ou « conteneur déjà
connecté ». Avec `DOCKER_NETWORK` personnalisé, utiliser ce nom partout.

Dans `.env`, vérifier `DB_HOST=postgresql`, le port interne `DB_PORT=5432`, le nom
de base, les identifiants et la clé Django. Le port publié sur l'hôte, par exemple
5433, ne remplace pas le port interne entre conteneurs. La base métier doit déjà
avoir été restaurée. En production, définir `ENV=production`, `DEBUG=False`,
le secret robuste et `BASELINE_UUID_SCHEMA` selon les colonnes inspectées
(`campaign` sur la cible de référence). Le backend refuse un secret faible.
HTTPS reste différé sous R01 ; conserver l’indication serveur et les paramètres
de transport correspondants jusqu’à la qualification TLS.

```powershell
docker compose -f docker-compose.prod.yml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuration Compose invalide.' }
docker compose -f docker-compose.prod.yml build backend
if ($LASTEXITCODE -ne 0) { throw 'Construction de la nouvelle image en échec.' }
```

Garder l'image précédente ou son identifiant pour le retour arrière. Après le
gel de tous les producteurs et la sauvegarde finale, arrêter les points d'entrée
de cette stack :

```powershell
docker compose -f docker-compose.prod.yml stop gateway backend postgrest
if ($LASTEXITCODE -ne 0) { throw 'Arrêt incomplet : vérifier les producteurs.' }
docker compose -f docker-compose.prod.yml run --rm --no-deps backend python manage.py migrate --plan
if ($LASTEXITCODE -ne 0) { throw 'Plan de migration indisponible.' }
docker compose -f docker-compose.prod.yml run --rm --no-deps backend python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Migration en échec : ne pas rouvrir les services.' }
docker compose -f docker-compose.prod.yml run --rm --no-deps backend python manage.py migrate --check
if ($LASTEXITCODE -ne 0) { throw 'Des migrations restent en attente.' }
docker compose -f docker-compose.prod.yml run --rm --no-deps backend python manage.py diagnose_write_safety
docker compose -f docker-compose.prod.yml run --rm --no-deps backend python manage.py diagnose_bosquet_history
```

`--no-deps` permet la commande ponctuelle sans relancer PostgREST pendant le gel.
Le PostgreSQL externe doit rester disponible. La migration 0024 doit précéder
le démarrage du nouveau PostgREST qui appelle sa fonction de prérequête. Si un backend est déjà démarré et
contient exactement la bonne livraison, `exec backend python manage.py …` est
possible ; un conteneur ancien peut contenir des migrations obsolètes puisque
le code est intégré à l'image.

## 8. Contrôler les migrations sensibles présentes

La livraison comprend `0025_protect_api_identity_and_sensitive_tables.py`, après
`0024_add_voucher_roles.py` (rôles Voucher).
Les migrations 0021 à 0024 ont été appliquées sur la cible de référence.
Pour toute autre cible, vérifier explicitement leur état avant intervention.

| Migration / sujet | Contrôle requis | En cas d'arrêt |
|---|---|---|
| `0011–0014`, UUID | Valeurs par défaut, correspondance des anciennes clés et relations | Examiner les clés et le SQL ; ne pas régénérer tous les UUID |
| `0015–0017`, accès API | Rôle `web_anon` et refus des écritures anonymes | Contrôler les privilèges, ne pas ouvrir les écritures pour contourner un échec |
| `0018`, historique | Tables et triggers géométriques présents | Exécuter le diagnostic bosquet |
| `0020`, ADMIN | Rôle applicatif ADMIN distinct du compte propriétaire | Contrôler les accès effectifs après migration |
| `0021`, colonne opérateur | Historique utilisant `uuid_operateur` | Examiner tout trigger hérité signalé par le diagnostic |
| `0022`, hash audit | Fonction compatible avec le mécanisme de verrouillage | Faire relire la fonction personnalisée ; conserver l'audit |
| `0023`, rôle par utilisateur | Absence de doublon sur `core_userrole.user_id` | Décider de la bonne association métier ; aucune suppression automatique |
| `0024`, identité API et tables sensibles | Fonction `public.enforce_api_identity`, prérequête PostgREST et refus des lectures non autorisées | Examiner droits et configuration ; ne pas réaccorder les lectures sensibles pour contourner un refus |

Recherche des doublons avant `0023`, à exécuter dans `psql` sur la base confirmée :

```sql
SELECT user_id, count(*)
FROM public.core_userrole
GROUP BY user_id
HAVING count(*) > 1;
```

Si une erreur `42703` cite `bosquet_geom_historique.operateur_id`, utiliser :

```powershell
python manage.py diagnose_bosquet_history
python manage.py showmigrations core
python manage.py migrate --plan
```

Déployer la livraison correcte et appliquer les migrations en attente après
examen. Éviter de cibler une migration ancienne à l'aveugle : `migrate core 0021`
peut désappliquer `0022`, `0023` et `0024` si elles sont déjà appliquées. Ne pas ajouter
une colonne opérateur en double pour masquer un trigger incorrect.

Appliquer 0024 avant de démarrer le PostgREST configuré avec
`PGRST_DB_PRE_REQUEST=public.enforce_api_identity`. Cette migration retire
les lectures sensibles et ne les réaccorde pas automatiquement lors d’une
annulation. Examiner tout plan de retour arrière avec le responsable de base.

### 8.1 Séquences et identifiants après import

Un chargement d'IDs explicites peut laisser une séquence derrière les données.
Utiliser `diagnose_write_safety` et examiner les collisions possibles avant les
nouvelles insertions. Une correction de séquence doit identifier la vraie
séquence via `pg_get_serial_sequence`, sa valeur et le maximum de la colonne,
puis être exécutée par le DBA pendant le gel des écritures.

Ne pas rejouer un `setval(max(id))` générique sur toutes les tables : certaines
clés sont des UUID, certaines séquences sont partagées ou utilisent un cache,
et une remise à zéro incorrecte crée des collisions. Les modifications de
séquence ne suivent pas toutes les garanties de retour arrière des données
transactionnelles ordinaires.

## 9. Réconcilier les droits et le cache API

### 9.1 Ordre des opérations RBAC

1. Vérifier les rôles PostgreSQL présents, leurs appartenances, propriétaires et privilèges.
2. Si nécessaire, restaurer les rôles et droits validés ou importer la matrice complète via le hub RBAC.
3. Synchroniser le catalogue et les groupes Django.
4. Prévisualiser puis appliquer le reflet des privilèges SQL dans Django.
5. Reconnecter les utilisateurs et tester leurs accès réels.

```powershell
python manage.py sync_groups_roles --create --dry-run
python manage.py sync_groups_roles --create
python manage.py sync_rbac_permissions --dry-run
python manage.py sync_rbac_permissions --create
```

Contrôler le code de sortie et le résultat après chaque commande. La première
commande de synchronisation ne crée **aucun rôle PostgreSQL** et ne donne aucun
privilège SQL. La seconde famille lit les privilèges SQL et modifie les
permissions Django ; elle ne corrige pas des `GRANT` manquants dans PostgreSQL.

L'import web `/admin/rbac/import/` peut créer des rôles et réappliquer les droits,
mais révoque d'abord les privilèges des rôles concernés sur les tables et
séquences du schéma public. Une matrice partielle peut donc retirer des droits
sur des tables qui n'y figurent pas. Faire ce travail en fenêtre de maintenance
avec une matrice relue, puis vérifier l'état dans `/admin/rbac/status/`.

En Docker, préfixer les commandes ci-dessus par
`docker compose -f docker-compose.prod.yml run --rm --no-deps backend` pendant
le gel. En cas d'échec indiquant des rôles SQL absents, corriger le provisionnement
avant de continuer ; ne pas confondre catalogue applicatif et rôles du moteur.

### 9.2 Recharger PostgREST

Après modification de tables, colonnes, contraintes ou relations, recharger son
cache. Dans `psql` connecté à la base utilisée par PostgREST :

```sql
NOTIFY pgrst, 'reload schema';
```

Le mécanisme est décrit dans la
[documentation officielle du cache PostgREST](https://docs.postgrest.org/en/stable/references/schema_cache.html).
La notification doit être validée par la transaction et le canal de notification
doit être actif. Si nécessaire, redémarrer le service au moment de la remise en
service. Après un changement d'adresse, d'identifiants ou de clé, recréer le
service avec sa nouvelle configuration ; une simple notification ne change pas
ses variables d'environnement.

Redémarrer QGIS si `config.ini` a changé, puis **Réglages → Synchroniser les
Listes** et revoir les mappings. Adapter les projets mobiles avant de nouvelles
missions si le schéma n'est plus compatible.

## 10. Changer de serveur ou de nom de base

### 10.1 Avant la bascule

1. Provisionner la cible, ses extensions et les rôles nécessaires.
2. Restaurer et tester une première copie hors production.
3. Comparer effectifs, UUID, relations, géométries, historique et audit.
4. Vérifier les privilèges des rôles du JWT et le rôle anonyme sans écriture.
5. Déterminer la stratégie des médias, projets Mergin et connexions QGIS directes.
6. Arrêter les écritures sur la source et faire la sauvegarde finale.
7. Restaurer cette sauvegarde finale sur une cible neuve et contrôlée.

La première copie de test peut être périmée au moment de la bascule. Ne pas la
considérer comme finale si des utilisateurs ont continué à écrire sur la source.
Un changement de serveur n'est pas une instruction de mise à niveau automatique
de PostgreSQL ou PostGIS.

### 10.2 Paramètres à modifier ensemble

| Composant | Paramètre / action |
|---|---|
| Django local | `DATABASE_URL` ou `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` |
| PostgREST local | Régénérer sa configuration via le lanceur ; vérifier son URI cible |
| Compose | `.env` : `DB_*`, éventuellement `DOCKER_NETWORK` et paramètres de sauvegarde |
| Proxy Django | `POSTGREST_UPSTREAM`, ou URL du service Compose `http://postgrest:3000` |
| Jetons | Garder la cohérence de `DJANGO_SECRET_KEY` et de `PGRST_JWT_SECRET` |
| Sauvegarde planifiée | Vérifier la nouvelle cible, rétention, chemin et alertes |
| QGIS | URL Teraka si elle change ; connexions PostgreSQL directes éventuelles |
| Mobiles et missions | Compatibilité du projet, pièces et références ; réattribution si nécessaire |

Les ports hôte et conteneur sont différents. Le service PostgREST de Compose
écoute sur `3000` en interne ; son port hôte usuel est `3050`. Django y accède
par le nom de service, pas par le `localhost` du conteneur Django.

Après modification de `.env`, `docker compose restart` conserve les anciennes
variables. Recréer les services avec `up -d --force-recreate` après la réussite
des migrations et diagnostics.

Ne pas laisser source et cible ouvertes simultanément en écriture. Conserver la
source intacte et inaccessible aux producteurs jusqu'à validation de la bascule.
Les JWT valides peuvent encore viser l'ancienne URL : contrôler le routage et
les accès de chaque client.

## 11. Remettre en service et faire la recette

Pour Docker, après validation du schéma et des droits :

```powershell
docker compose -f docker-compose.prod.yml up -d --force-recreate postgrest backend gateway
if ($LASTEXITCODE -ne 0) { throw 'Remise en service incomplète.' }
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail 100 backend postgrest gateway
```

Si le profil de sauvegarde était actif ou si sa cible a changé, le recréer aussi
après contrôle de sa configuration :

```powershell
docker compose -f docker-compose.prod.yml --profile backups up -d --force-recreate postgres_backup
```

Vérifier le nom du service dans le fichier de la livraison avant exécution. Pour
le lancement local :

```powershell
python run_servers.py --django-port 8051 --postgrest-port 3050
```

Le lanceur conserve l'environnement Python actif. Sous Windows, même en mode
production il utilise `runserver` ; retenir une infrastructure de production
adaptée pour une exposition publique. Les ports doivent être libres.

### 11.1 Lecture API de contrôle, sans écriture

Exemple PowerShell avec un compte de recette autorisé, après remise en service :

```powershell
$baseUrl = 'http://127.0.0.1:8051'
$apiCredential = Get-Credential -Message 'Compte Teraka de recette'
$loginBody = @{
    email = $apiCredential.UserName
    password = $apiCredential.GetNetworkCredential().Password
} | ConvertTo-Json
$tokenResponse = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/login/" -ContentType 'application/json' -Body $loginBody
$headers = @{ Authorization = 'Bearer ' + $tokenResponse.access }
Invoke-RestMethod -Method Get -Uri "$baseUrl/api/data/communes?select=c_com&limit=1" -Headers $headers
```

Adapter l'URL à `http://localhost:8081` pour le proxy Docker ou à l'URL HTTPS
d'équipe. Ne pas afficher `$tokenResponse`, `$headers` ou `$loginBody` dans un
rapport. Retirer les variables sensibles en fin de vérification :

```powershell
Remove-Variable loginBody,tokenResponse,headers,apiCredential -ErrorAction SilentlyContinue
```

### 11.2 Critères de réouverture

- [ ] Base et version de code cibles confirmées ; aucune migration attendue en attente.
- [ ] Tables, contraintes, séquences et relations contrôlées.
- [ ] Connexion web, admin et JWT opérationnelle avec les profils prévus.
- [ ] Lecture API et chargement QGIS sur la nouvelle cible réussis.
- [ ] Écriture de recette validée sur un périmètre prévu ; refus d'un profil non autorisé vérifié.
- [ ] Audit et historique bosquet contrôlés, y compris la vérification des hash si applicable.
- [ ] Projets terrain, photos et documents accessibles.
- [ ] Nouvelle sauvegarde et surveillance en place.
- [ ] Absence d'écriture concurrente sur l'ancienne base confirmée.

Une réponse HTTP 200 sur la page d'accueil ne valide pas tout le parcours. La
recette d'écriture doit utiliser des données et une procédure prévues à cet
effet, de préférence en préproduction ; ne pas tester des suppressions au hasard.

## 12. En cas d'échec et retour arrière

### 12.1 Échec avant réouverture

Garder les producteurs bloqués. Conserver le message complet, le plan de migration,
la migration fautive, le diagnostic et la définition des triggers concernés.
Identifier ce qui a été validé en base avant une nouvelle tentative. Les erreurs
de droits, de données et de fonctions personnalisées demandent des corrections
différentes ; ne pas répéter la commande sans analyse.

Pour étudier un retour de migrations, utiliser d'abord un plan. Exemple pour
revenir de `0023` à `0022` seulement :

```powershell
python manage.py migrate core 0022 --plan
```

Cette commande affiche un plan. L'exécution sans `--plan` modifie réellement le
schéma et peut retirer une protection d'unicité. Ne l'utiliser qu'après revue de
la réversibilité, des dépendances et de la compatibilité de l'ancien code. Une
migration inverse ne récupère pas automatiquement des données supprimées.

### 12.2 Restauration comme solution de repli

1. Garder les écritures arrêtées sur tous les points d'entrée.
2. Préserver la base en échec pour analyse et réconciliation.
3. Restaurer la dernière sauvegarde validée dans une nouvelle base de repli.
4. Restaurer les fichiers et droits nécessaires, puis vérifier les données.
5. Redéployer le code et la configuration compatibles avec ce schéma restauré.
6. Basculer tous les producteurs vers cette base unique et refaire la recette.

Un retour au code précédent seul ne restaure pas la base. Après réouverture aux
utilisateurs, restaurer un ancien dump peut perdre les écritures effectuées
depuis sa prise ; sauvegarder l'état courant et organiser leur réconciliation
avant de décider la restauration.

Ne pas employer comme réparation courante : `--fake`, `--fake-initial`, suppression
de `django_migrations`, retrait de contraintes, désactivation des triggers ou
suppression des migrations historiques. `--fake` marque un état sans exécuter
le SQL ; son usage exige une preuve de correspondance du schéma réel.

Éviter `docker compose down -v` pendant ces interventions : les volumes media et
statiques de cette stack peuvent être supprimés. Le PostgreSQL externe a son
propre cycle de vie ; ne jamais supprimer son volume pour résoudre une migration.

## 13. Migration de couches QGIS et publication terrain

Une migration de couches est un import de données, distinct de `manage.py migrate`.

1. Sauvegarder base et couches ; répéter l'import sur une copie.
2. Confirmer le serveur, le rôle, les tables et le périmètre géographique.
3. Vérifier les mappings, types, champs obligatoires et géométries.
4. Contrôler les clés uniques et les UUID ; importer les parents avant leurs enfants.
5. Tester un petit lot représentatif, relire son résultat en base, puis élargir.
6. Traiter les erreurs SQL de données ; arrêter si le schéma ou les droits sont incorrects.
7. Réconcilier les publications partielles et les écritures sans réponse certaine.

`config.ini` contient actuellement `batch_size=500`, `page_size=500`,
`reference_page_size=100` et `request_timeout=300`. Ces valeurs peuvent changer ;
le code possède aussi des valeurs de repli lorsque la configuration est absente.
Réduire la taille des lots peut faciliter le diagnostic mais ne corrige pas une
contrainte erronée. Redémarrer QGIS après modification.

Le proxy Django observé utilise un timeout amont de 30 secondes. Augmenter le
timeout du plugin n'allonge donc pas automatiquement celui du proxy, de Nginx
ou de PostgreSQL. Contrôler chaque couche avant de modifier ces paramètres.

Les erreurs `23505` (unicité), `23503` (clé étrangère), `23502` (valeur obligatoire)
et les formats invalides demandent une correction de données ou de mapping.
Un conflit `communes` se traite avec `c_com`, sans réattribuer les UUID existants.
Un upsert nécessite une contrainte unique correspondant à sa cible de conflit.

Pendant la publication d'une mission, relire les suppressions détectées. La
stratégie `merge` peut exécuter des `DELETE` et la stratégie `replace` peut
supprimer le périmètre d'origine avant réinsertion. Aucune de ces opérations
n'est équivalente à un archivage garanti. Les lots précédemment réussis restent
écrits en cas d'échec d'un lot ultérieur.

## 14. Fiche de traçabilité d'intervention

À copier dans le compte rendu, sans mots de passe ni jetons :

| Champ | Valeur à renseigner |
|---|---|
| Date, heure, fuseau et responsable | |
| Motif et périmètre | |
| Commit backend / plugin et versions services | |
| Source : hôte, port, base | |
| Cible : hôte, port, base | |
| Migrations appliquées avant / après | |
| Sauvegarde : chemin sécurisé et empreinte | |
| Restauration de répétition : date et résultat | |
| Début / fin du gel des écritures | |
| Effectifs et contrôles spatiaux comparés | |
| Droits et parcours utilisateur vérifiés | |
| Anomalies, décisions et reprise éventuelle | |
| Autorisation de réouverture et personne responsable | |

Les résultats de la campagne de référence, la restauration réelle et les
réserves R01 à R08 sont réunis dans le [cahier de recette](CAHIER_RECETTE_TERAKA.md).
Le [dossier de livraison](DOSSIER_LIVRAISON_CLIENT_TERAKA.md) porte la décision
de remise et le procès-verbal à compléter.

## 15. Références

- [Migrations Django 6.0](https://docs.djangoproject.com/en/6.0/topics/migrations/) : création, application et historique des migrations.
- [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) : archive de la base et compatibilité des versions.
- [pg_dumpall](https://www.postgresql.org/docs/current/app-pg-dumpall.html) : rôles et autres objets globaux.
- [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html) : restauration d'une archive et options transactionnelles.
- [Cache de schéma PostgREST](https://docs.postgrest.org/en/stable/references/schema_cache.html) : rechargement après modification du schéma.

Utiliser la documentation correspondant à la version réellement déployée ; les
pages PostgreSQL et PostgREST « current / stable » peuvent évoluer.
