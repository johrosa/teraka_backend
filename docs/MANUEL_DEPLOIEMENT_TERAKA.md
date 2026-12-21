# Manuel de déploiement — Plateforme Teraka

Référence : TER-DEP-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Périmètre

Ce document s’adresse à l’équipe technique. L’installation des postes et le
parcours métier sont dans le [manuel utilisateur](../../mrv_teraka/docs/MANUEL_UTILISATEUR_PLATEFORME.md).
Les commandes ci-dessous sont les procédures réutilisables de déploiement.
La configuration livrée, les versions et les résultats de la campagne
du 7 décembre 2026 sont identifiés dans le dossier de réception. Consulter le
[cahier de recette](CAHIER_RECETTE_TERAKA.md) pour les résultats effectivement obtenus.

Préparer la fiche d’environnement : hôte, domaine, révision, responsable,
base/port cibles, compte SQL, réseau, stockage, Mergin, créneau de maintenance
et responsable du retour arrière.

## 2. Prérequis

Prévoir Docker Engine, Docker Compose, PostgreSQL/PostGIS déjà opérationnel,
un schéma métier compatible, les rôles SQL et du stockage persistant. La
surcharge HTTPS utilise `!override` et exige Compose 2.24.4 ou plus récent.
Le Dockerfile backend emploie Python 3.12 sur Debian Trixie et GDAL ;
`Dockerfile.backup` emploie PostgreSQL 18 et Python pour la notification.
Le client de sauvegarde doit être de la même version majeure que le serveur
ou d’une version compatible plus récente ; un client 15 ne sauvegarde pas
un serveur 18. Les tests locaux ne remplacent pas la construction des images.

```powershell
docker version
docker compose version
psql --version
pg_dump --version
```

Pour Caddy, préparer le DNS et les ports 80/443. Les postes doivent joindre
l’application et Mergin. Éviter la publication directe de la base et de PostgREST.

## 3. Configuration et secrets

Depuis le dépôt backend, identifier le paquet. Copier le modèle d’environnement
uniquement pour une première installation, sans écraser un fichier existant.

```powershell
git rev-parse HEAD
git status --short
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Éditer `.env` localement, restreindre ses droits et le transmettre séparément
des documents. Les valeurs de démonstration ne conviennent pas à la production.

| Variable | Configuration attendue |
|---|---|
| `ENV` | `production` pour utiliser Gunicorn dans le Compose |
| `DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Secret aléatoire, au moins 50 caractères, partagé avec PostgREST ; ne jamais réutiliser une valeur de démonstration |
| `BASELINE_UUID_SCHEMA` | `legacy` ou `campaign`, selon les colonnes physiques inspectées |
| `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | `False` tant que TLS est différé ; `True` après validation HTTPS |
| `SECURE_HSTS_SECONDS` | `0` avant qualification TLS ; politique à fixer ensuite |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | Cible PostgreSQL précise ; distinguer ports internes et publiés |
| `DB_USER`, `DB_PASSWORD` | Compte SQL et secret ; limiter ses privilèges à ses fonctions |
| `DOCKER_NETWORK` | Réseau externe de l’application et de la base |
| `HTTPS_DOMAIN` | Nom DNS seul, sans `https://`, chemin ou port |
| `CORS_ALLOWED_ORIGINS` | Origines web autorisées ; vide si aucun client transversal |
| `DJANGO_PORT`, `POSTGREST_PORT` | Ports hôte disponibles |

Avec `ENV=production`, le backend force `DEBUG=False` et
`CORS_ALLOW_ALL_ORIGINS=False` ; la liste d’origines autorisées s’applique.
Un secret faible ou un choix de schéma UUID invalide bloque le démarrage.
Sur le serveur livré, HTTPS est explicitement différé : conserver le fichier
`PRODUCTION_SANS_HTTPS.md` à la racine du backend et les accès sur le réseau
autorisé. Ne pas activer redirection, cookies sécurisés ou HSTS avant TLS.

Les URI SQL sont composées à partir des variables. Valider les connexions si
les secrets comportent des caractères réservés tels que `@`, `:` ou `/` ; ne
pas supposer leur interprétation correcte sans encodage compatible.

## 4. Réseau et schéma métier

```powershell
docker network inspect teraka_network
```

Créer le réseau seulement s’il est absent et si ce nom correspond à la fiche.
Adapter la commande à `DOCKER_NETWORK` lorsqu’il diffère.

```powershell
docker network create teraka_network
```

Raccorder le serveur PostgreSQL prévu. Le Compose ne crée ni le serveur ni son
volume. Pour une base hors Docker, valider la résolution depuis les conteneurs,
le pare-feu et `pg_hba.conf`.

Restaurer les objets globaux et le schéma compatible avant les migrations.
`managed=False` empêche Django de créer les tables métier. Le
[guide des migrations](GUIDE_MIGRATIONS_BASE_DONNEES.md) détaille les extensions,
propriétaires, ACL et essais de restauration.

## 5. Validation et construction

Les exemples suivants utilisent PowerShell depuis le dépôt backend, avec un
contexte Docker d’administration pointant sur l’hôte concerné. Définir
une seule fois le tableau des options, puis conserver le même choix pendant
l’intervention. La cible actuelle utilise HTTP :

```powershell
$terakaCompose = @(
    '--env-file', '.env',
    '-f', 'docker-compose.prod.yml'
)
```

Pour une installation HTTPS déjà qualifiée, ajouter la surcharge avant les
autres commandes ; ne pas le faire sur la cible actuelle :

```powershell
$terakaCompose += @(
    '-f', 'docker-compose.https.yml'
)
```

Pour une intervention SSH sur le serveur Linux, utiliser la fonction suivante
dans la même session ; elle sélectionne la composition HTTP de référence :

```bash
cd /home/teraka/mrv_backend/teraka_backend
dc() { docker compose --env-file .env -f docker-compose.prod.yml "$@"; }
dc config --quiet
```

La validation silencieuse évite d’imprimer des secrets interpolés.

```powershell
docker compose @terakaCompose config --quiet
docker compose @terakaCompose --profile backups build backend postgres_backup
```

Consigner les versions et les identifiants d’images. La construction lance
`collectstatic`, sans appliquer de migration métier. Les images `latest` et
les plages de versions des paquets doivent être figées pour la qualification.

Définir également les arguments des commandes de gestion ponctuelles :

```powershell
$terakaManage = @(
    'run', '--rm', '--no-deps',
    'backend', 'python', 'manage.py'
)
```

## 6. Migration contrôlée

Suspendre les écritures de tous les clients. Sauvegarder base, objets globaux,
médias, paramètres et missions. Répéter la restauration sur une cible isolée.

```powershell
docker compose @terakaCompose @terakaManage check
docker compose @terakaCompose @terakaManage migrate --plan
docker compose @terakaCompose @terakaManage migrate --noinput
docker compose @terakaCompose @terakaManage migrate --check
```

0021 répare l’historique de géométrie ; 0022 sérialise les chaînes d’audit ;
0023 restaure l’unicité utilisateur-rôle ; 0024 protège les tables sensibles
et ajoute le contrôle SQL d’identité. Appliquer les migrations avant de démarrer
le nouveau PostgREST qui exige `public.enforce_api_identity`. La révocation
des droits de 0024 n’est pas annulée automatiquement. Ces migrations peuvent refuser une
fonction personnalisée ou des doublons. Examiner l’erreur : ne pas contourner
le contrôle par `--fake` ou par une suppression arbitraire d’affectations.

Variante équivalente dans la session Linux où `dc` a été définie :

```bash
dc run --rm --no-deps backend python manage.py check
dc run --rm --no-deps backend python manage.py migrate --plan
# Après examen du plan et sauvegarde restaurable :
dc run --rm --no-deps backend python manage.py migrate --noinput
dc run --rm --no-deps backend python manage.py migrate --check
```

## 7. Droits et administration

```powershell
docker compose @terakaCompose @terakaManage sync_rbac_permissions --dry-run
docker compose @terakaCompose @terakaManage diagnose_write_safety --json
docker compose @terakaCompose @terakaManage diagnose_bosquet_history --json
```

`sync_groups_roles` synchronise groupes et catalogue Django, sans créer les
rôles SQL. `sync_rbac_permissions` traduit les privilèges SQL en permissions
Django, sans remplacer les `GRANT`. Examiner le résultat attendu avant toute
synchronisation d’écriture.

Créer le premier superutilisateur interactivement si aucun compte approprié
n’a été restauré :

```powershell
docker compose @terakaCompose @terakaManage createsuperuser
```

L’import RBAC révoque les privilèges de toutes les tables/séquences concernées
avant de réappliquer la matrice. Une matrice partielle peut retirer des droits
ailleurs. Conserver une matrice complète, approuvée et restaurable.

## 8. Démarrage et vérification

```powershell
docker compose @terakaCompose up -d
docker compose @terakaCompose ps
docker compose @terakaCompose exec backend python manage.py check --deploy
docker compose @terakaCompose logs --tail 100 backend gateway postgrest
```

Depuis un poste client, vérifier login, et certificat/redirection si TLS est actif,
statique, profil, autorisations, lecture QGIS puis mission dédiée. Vérifier
les écritures et leur audit. Le statut « healthy » ne suffit pas.

Les erreurs SQL peuvent contenir des valeurs de données : expurger les
journaux avant transmission au support. Tester la desserte des médias, qui
n’est pas couverte par la seule présence du volume `media_data`.

## 9. Sauvegardes

```powershell
docker compose @terakaCompose --profile backups up -d postgres_backup
docker compose @terakaCompose logs --tail 100 postgres_backup
# Une exécution ponctuelle, sans notification :
$terakaBackup = @('run', '--rm', '--no-deps', 'postgres_backup')
docker compose @terakaCompose @terakaBackup sh scripts/backup_scheduler.sh --once
```

Le planificateur produit un dump hebdomadaire et un rappel mensuel facultatif.
Il écrit d’abord un fichier `.partial`, refuse les archives vides/illisibles,
puis renomme le dump et applique la rétention. Un échec ne crée pas de marqueur
de réussite. Vérifier taille, `pg_restore --list`, SHA-256 et restauration réelle
sur une autre base ; une simple présence de fichier ne suffit pas.
Le rappel ne copie pas les fichiers hors serveur. Le profil ne sauvegarde pas
les objets globaux, médias ou missions. Fixer le fuseau horaire du conteneur,
tester calendrier et SMTP, puis organiser les copies complémentaires.

## 10. Mise à jour et retour arrière

Sauvegarder, construire et contrôler les migrations pour chaque nouvelle version.
Une modification d’environnement demande une recréation des conteneurs :

```powershell
docker compose @terakaCompose up -d --build --force-recreate
```

En cas d’échec, suspendre les écritures, préserver les preuves, identifier les
opérations déjà validées puis restaurer un ensemble code/base compatible.
Une ancienne image ne restaure pas les données. Certaines migrations ne
permettent pas un retour arrière complet des privilèges.

Ne pas utiliser `docker compose down -v` pour une mise à jour : cette commande
supprime les volumes applicatifs. Conserver aussi les volumes des certificats.

## 11. Remise et références

Le transfert au client comprend la fiche d’environnement sans secrets, les
références des images, la preuve de
restauration, les résultats et réserves, les coordonnées de support convenues
et la procédure de reprise. Les secrets suivent un canal distinct.

La [documentation de déploiement Django](https://docs.djangoproject.com/en/6.0/howto/deployment/)
et la [fusion des fichiers Compose](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
complètent ces procédures propres au dépôt.
