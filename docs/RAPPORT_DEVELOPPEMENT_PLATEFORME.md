# Rapport de développement — Plateforme Teraka

Référence : TER-DEV-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Objet et périmètre de la réalisation

Teraka centralise les données spatiales et le suivi métier, prépare les
missions de collecte, permet l’examen des observations et publie les données
validées. Le présent rapport décrit les composants réalisés, les choix
techniques, les évolutions livrées et les résultats de vérification.

Il couvre les dépôts applicatifs `mrv_teraka` et `backend_django` : plugin QGIS,
portail Django, API, accès PostgREST, schéma PostgreSQL/PostGIS existant et
services Docker. Mergin Maps intervient comme service tiers de collecte et
de synchronisation. Les autres applications hébergées sur l’infrastructure
ne sont pas incluses dans ce périmètre.

Le [dossier de livraison client](DOSSIER_LIVRAISON_CLIENT_TERAKA.md) répertorie
les pièces remises. Le [DAT](DAT_PLATEFORME_TERAKA.md) constitue la référence
d’architecture, le [cahier de recette](CAHIER_RECETTE_TERAKA.md) la référence
des résultats et réserves, et le
[rapport du plugin](../../mrv_teraka/docs/RAPPORT_LIVRAISON_PLUGIN_MRV_TERAKA.md)
la référence détaillée des modules QGIS.

## 2. Architecture et responsabilités

```mermaid
flowchart LR
    W[Navigateur : profil et administration] --> N[Passerelle]
    N --> D[Django]
    Q[QGIS : MRV Teraka] -->|Connexion et API| D
    D -->|ORM et administration| B[(PostgreSQL / PostGIS)]
    D -->|Proxy de données| P[PostgREST]
    P -->|Rôle vérifié et privilèges SQL| B
    Q <-->|Projet de mission| M[Mergin Maps : bureau et mobile]
```

Les identités Teraka et Mergin Maps sont distinctes. Synchroniser le projet
Mergin ne publie pas automatiquement les observations dans la base centrale.
L’interface web couverte par ces sources repose sur les templates Django
et l’administration Jazzmin.

| Composant | Sources principales | Responsabilité |
|---|---|---|
| Plugin et panneau | `mrv_teraka.py`, `mrv_teraka_dockwidget.py`, `.ui` | Actions QGIS et orchestration du parcours |
| Client API | `postgrest_client.py`, `config_postgrest.py`, `connection_checker.py` | Connexion, lectures paginées et écritures par lots |
| Configuration | `plugin_config.py`, `config.ini`, mappings | Délais, tailles de lot et association des données |
| Analyse des couches | `project_analyzer.py`, `project_action_dialog.py`, `layer_mapping_dialog.py` | Correspondances couche/table, identifiants, champs et géométries |
| Validation | `validation_dialog.py`, `business_rules.py` | Comparaison, règles et décisions par table ou ligne |
| Missions | `mergin_workflow_manager.py`, `mergin_plugin_bridge.py`, `mergin_api_client.py` | Préparation, synchronisation et état des missions |
| Backend | `core/views.py`, `core/serializers.py`, `config/urls.py` | Authentification, proxy, statistiques et export limité |
| Administration | `core/admin.py`, `core/forms.py`, templates | Utilisateurs, habilitations, matrice RBAC et audit |
| Modèle et diagnostics | `core/models.py`, `core/models_rbac.py`, migrations et commandes | Compatibilité du schéma, intégrité, historique et droits |
| Services | Dockerfile, Compose, passerelle et sauvegarde | Exécution et exploitation du backend |

### 2.1 Versions et compatibilité

| Élément | Référence de livraison | Portée |
|---|---|---|
| Plugin | Version déclarée `0.1` | La version documentaire ne modifie pas la version du plugin |
| QGIS source | Minimum déclaré 3.36 | Runtime minimal à qualifier, réserve R03 |
| Copie QGIS4 | QGIS 4.0.0 / Qt 6.8.1 | 12 tests dédiés réussis ; qualification métier à compléter |
| Backend | Python 3.12, Django 6.1.4, Gunicorn 27.0.1 | Versions relevées sur l’image déployée |
| Bibliothèque spatiale | GDAL 3.10.3 sur Debian Trixie | Démarrage conforme ; avis de sécurité ouverts, réserve R02 |
| Base et outils de sauvegarde | PostgreSQL 18.6 | Archive réelle restaurée avec les outils compatibles |
| Dépendances et images | Inventaire joint | Certaines plages et images restent non figées ; voir R07/R08 |

L’identification définitive du ZIP d’installation et sa qualification sur les
postes clients font partie de R08. L’archive documentaire est distincte du
paquet applicatif. Les versions constatées et les références d’image sont
conservées dans le dossier de preuves de livraison.

## 3. Couverture fonctionnelle

### 3.1 Données prises en charge

| Domaine | Exemples |
|---|---|
| Territoires | Communes et filtres territoriaux |
| Groupements et membres | Groupements, membres, inscriptions et suivis |
| Bosquets et arbres | Localisations, données initiales, suivis et événements |
| Pièces et observations | Photos, documents, réponses et référentiels |
| Traçabilité | Audit, acteurs et historique géométrique |

La présence de tables de paiement ou de documents ne démontre pas un calcul
comptable automatique ou une sauvegarde des fichiers externes. Les tables
et territoires réellement ouverts dépendent du schéma et des habilitations.

### 3.2 Parcours bureau–terrain

Le panneau donne accès au choix du territoire, au chargement et à
l’actualisation des données, à l’assistant de projet et aux étapes de mission.
La préparation vérifie les correspondances et produit les fichiers de collecte.
La récupération précède l’examen des cinq onglets de validation.

Le validateur compare base et terrain, traite les erreurs, effectue les
corrections et retient les lignes à publier. Les valeurs zéro et faux sont
préservées. Une valeur terrain vide peut reprendre la valeur de la base selon
la règle applicable. Le bouton de publication commence les écritures sans
confirmation supplémentaire dans le parcours courant.

Les publications comprennent plusieurs requêtes et peuvent réussir
partiellement. Une interruption n’annule pas les lots déjà acceptés.
Les suppressions prévues par la fusion exigent un périmètre correct et une
vérification avant reprise. Les missions et leurs archives restent conservées
jusqu’à confirmation de réception complète.

### 3.3 Portail et API

| Ensemble | Fonction et protection |
|---|---|
| Connexion et profil | Identité personnelle, session web et protection CSRF |
| Administration et RBAC | Statut staff, permissions Django et privilèges SQL |
| Audit | Consultation habilitée, vérification des liens et hashes |
| `/api/login/` | Délivrance de JWT aux comptes actifs autorisés |
| `/api/data/…` | Lecture authentifiée ; Bearer JWT obligatoire pour les écritures |
| Statistiques et gestion | API réservées aux profils staff selon les vues |
| `/api/export/` | Échantillon JSON limité à 100 lignes par famille prise en charge |
| Diagnostics et déconnexion | Diagnostic staff, page de test masquée en production, logout par POST |

L’export actuel ne constitue ni un export CSV complet, ni une sauvegarde.
Les détails des parcours et règles de réception figurent dans le
[dossier fonctionnel](DOSSIER_FONCTIONNEL_TERAKA.md).

## 4. Données, migrations et intégrité

### 4.1 Schéma métier existant

La majorité des modèles métier, dont `users`, utilisent `managed=False`.
Une commande `migrate` sur une base vide ne crée pas une plateforme complète.
Les tables métier, extensions, propriétaires et droits doivent être présents
avant les migrations applicatives.

Toute évolution doit synchroniser le DDL versionné, les modèles, mappings,
règles, endpoints et projets terrain en cours. Le réglage
`BASELINE_UUID_SCHEMA=campaign` adapte les noms physiques d’UUID constatés sur
la cible sans renommer les colonnes ni modifier les identifiants métier.

### 4.2 Évolutions de base livrées

| Ensemble | Fonction |
|---|---|
| 0001 à 0014 | Modèle applicatif, rôles, mappings, audit et identité |
| 0015 à 0020 | Droits d’API, acteur des écritures et historique |
| 0021 | Réparation ciblée de l’historique géométrique des bosquets |
| 0022 | Sérialisation du chaînage d’audit par verrou transactionnel |
| 0023 | Unicité de l’affectation utilisateur-rôle, avec refus des doublons |
| 0024 | Protection des tables sensibles et vérification SQL d’identité |

Les migrations 0021 à 0024 ont été répétées sur copie puis appliquées à la
cible. Les garde-fous refusent les situations inconnues ou incohérentes ;
aucune suppression automatique d’affectation n’est prévue. La révocation des
droits sensibles de 0024 n’est pas annulée automatiquement en retour arrière.
La procédure détaillée relève du [guide des migrations](GUIDE_MIGRATIONS_BASE_DONNEES.md).

## 5. Identité, droits et sécurité

L’identité applicative est `core.Users`. Il faut distinguer les permissions
Django, l’affectation `UserRole`, le rôle signé du JWT et les privilèges SQL.
Les contrôles du plugin facilitent l’usage ; ils ne remplacent pas les refus
serveur.

Le proxy recharge le compte et compare son rôle courant au JWT. PostgREST
applique également `public.enforce_api_identity` avant la requête. Les nouvelles
requêtes d’un compte désactivé ou d’un rôle devenu obsolète sont refusées.
Les lectures par session portent le rôle courant. La lecture anonyme des
tables sensibles est révoquée.

L’import RBAC est transactionnel et vérifie les tables avant modification.
Une matrice partielle peut néanmoins retirer des accès ; elle doit être
révisée et éprouvée avant application. Les synchronisations des groupes Django
ne créent pas à elles seules les privilèges SQL.

En production, DEBUG et CORS global sont forcés à faux et un secret faible
bloque le démarrage. Le secret Django/PostgREST a été renouvelé ; les clients
doivent se reconnecter. Le stockage QSettings n’est pas un coffre chiffré.
Les mesures et réserves détaillées figurent dans le
[dossier sécurité](DOSSIER_SECURITE_TERAKA.md).

## 6. Déploiement et exploitation

Le backend livré fonctionne sous Gunicorn à quatre workers. Nginx assure la
passerelle HTTP ; PostgREST reste lié à loopback sur l’hôte. PostgreSQL est
un service externe à la composition applicative, sur le réseau prévu.

HTTPS est différé à la date de remise. Le fichier serveur
`PRODUCTION_SANS_HTTPS.md` consigne ce mode et les quatre avertissements Django
de transport restent visibles. Cette réserve est suivie sous R01.

L’image de sauvegarde séparée emploie les outils PostgreSQL 18. Le planificateur
vérifie les archives avant renommage et rétention. Une archive vide ou
illisible n’est pas publiée comme sauvegarde réussie. La sauvegarde réelle
a été restaurée et contrôlée. Les médias, missions, configurations, objets
globaux et copies externes demandent une politique complémentaire.

Le [manuel de déploiement](MANUEL_DEPLOIEMENT_TERAKA.md) et le
[manuel d’exploitation](MANUEL_EXPLOITATION_ADMINISTRATION_TERAKA.md) décrivent
les commandes, précautions, comptes, sauvegardes et incidents.

## 7. Vérifications et résultats

| Contrôle | Résultat de la campagne du 7 décembre 2026 |
|---|---|
| Tests plugin hors QGIS | 107 réussis |
| Tests dédiés QGIS4/Qt6 | 12 réussis |
| Interface documentée | 18 captures de démonstration |
| Tests backend avec PostgreSQL | 53 réussis |
| Contrôles API, sécurité et audit | 87 réussis |
| Migrations et modèle | Application réussie, aucune migration attendue manquante |
| Sauvegarde et restauration | Archive de 77 240 202 octets restaurée, puis tests backend/API réussis |
| Disponibilité et refus d’accès | Login et passerelle disponibles ; accès sensibles refusés selon critères |
| Contrôles historiques complémentaires | Six modules en échec conservés dans les réserves |

Les essais d’écriture utilisent une base de recette distincte. Les nombres
ne sont pas additionnés en pourcentage de couverture. La mission mobile
représentative, SMTP réel, charge et version minimale QGIS restent à qualifier.
Les preuves et critères détaillés sont dans le
[cahier de recette](CAHIER_RECETTE_TERAKA.md).

## 8. Conditions de réception et maintenance

Les réserves R01 à R08 sont présentées à la décision du client. Elles couvrent
HTTPS, les avis GDAL, les environnements et parcours non exécutés, les
habilitations, la reprise et le paquet du plugin. Le dossier ne prononce pas
leur acceptation et ne crée pas d’engagement de service non convenu.

Après chaque évolution, mettre à jour le dossier documentaire, identifier les
versions applicatives et rejouer les contrôles affectés. Les modifications de
schéma nécessitent une répétition de restauration et de migration ; celles
d’identité et de droits nécessitent les essais positifs et négatifs des profils.
Les publications partielles doivent être réconciliées avant reprise.

## 9. Pièces et références de maintenance

La remise associe les onze documents du bordereau, leurs sources éditables,
les illustrations et les preuves sélectionnées. Les secrets et sauvegardes
métier sont transmis ou conservés séparément selon la politique d’accès.
Les journaux préparatoires et essais intermédiaires restent dans le dossier
technique interne ; ils ne sont pas présentés comme résultats finaux au client.

Les principaux référentiels de maintenance sont le DAT pour l’architecture,
le dossier fonctionnel et le manuel pour les usages, les guides pour les
interventions, le dossier sécurité pour les mesures et le cahier de recette
pour les preuves et décisions. Le bordereau TER-LIV-01 et le procès-verbal
assurent le suivi de la remise et de la réception.
