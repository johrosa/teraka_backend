# Dossier d’architecture technique — Plateforme Teraka

Référence : TER-DAT-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Objet et périmètre

Ce DAT décrit l’architecture des composants couverts par la livraison Teraka : plugin
QGIS, missions Mergin Maps, portail Django, proxy, PostgREST, PostgreSQL/PostGIS
et services de déploiement. Le serveur Docker a été contrôlé et mis en production
le 7 décembre 2026 ; HTTPS est différé sur décision du propriétaire. Un fichier
présent ne prouve pas à lui seul son activation. Le périmètre de remise figure dans le [bordereau](DOSSIER_LIVRAISON_CLIENT_TERAKA.md).
Les résultats de référence et réserves sont dans le
[cahier de recette](CAHIER_RECETTE_TERAKA.md) et ses preuves.

Le propriétaire de la plateforme doit fixer le volume de référence, la
disponibilité attendue, les objectifs de reprise, les responsables de service
et les durées de conservation. Ces engagements ne sont pas définis par le code.

## 2. Vue d’ensemble

| Composant | Responsabilité | Échanges |
|---|---|---|
| QGIS et plugin MRV Teraka | Charger, préparer, comparer, valider et publier | API Django, fichiers locaux et plugin Mergin |
| Application mobile Mergin Maps | Collecter les observations terrain | Synchronisation vers le service Mergin configuré |
| Service Mergin | Distribuer et synchroniser les projets | Plugin officiel, passerelle et repli HTTP Teraka |
| Passerelle web | Terminer HTTPS et transmettre les requêtes | Caddy en HTTPS ; Nginx dans la variante HTTP |
| Django | Comptes, sessions web, JWT, administration et proxy | ORM/SQL vers PostgreSQL ; HTTP vers PostgREST |
| PostgREST | Exécuter les requêtes REST sous le rôle SQL autorisé | Schéma exposé et JWT signé |
| PostgreSQL/PostGIS | Données, géométries, contraintes, rôles et audit | Connexions des services et de l’administration |

La publication suit QGIS → Django `/api/data/…` → PostgREST → PostgreSQL.
L’administration web utilise aussi directement l’ORM et SQL. Le terrain passe
par Mergin et des GeoPackage avant publication centrale. Aucune transaction
unique ne couvre ces systèmes et les fichiers des postes.

## 3. Architecture du plugin

`__init__.py` fournit `classFactory` et `mrv_teraka.py` coordonne les actions.
L’inventaire des classes, signaux, modules et empreintes figure dans le
[rapport de livraison du plugin](../../mrv_teraka/docs/RAPPORT_LIVRAISON_PLUGIN_MRV_TERAKA.md)
et dans `preuves/structure_plugin.json`.

| Groupe | Modules principaux | Fonction |
|---|---|---|
| Interface | `mrv_teraka_dockwidget`, `project_action_dialog`, `refresh_layers_dialog` | Panneau Missions/Réglages, assistant, sélection et correspondances |
| Identité | `auth_manager`, `token_manager`, `connection_checker` | Connexion, jetons et état de connexion |
| Accès aux données | `postgrest_client`, `config_postgrest`, `plugin_config` | Lectures paginées, lots, erreurs et paramètres |
| Correspondances | `project_analyzer`, `layer_mapping_dialog`, `table_selection_dialog` | Identification des couches et des champs |
| Géomatique | `layer_factory`, `layer_utils`, `utils`, `business_rules` | Types, couches, géométries et règles de préparation |
| Missions | `mergin_bridge`, `mergin_api_client`, `mergin_workflow_manager` | Fichiers, synchronisation et fusion |
| Validation et tâches | `validation_dialog`, `worker_thread` | Arbitrage, publication et travail en arrière-plan |
| Ressources | `resources.py`, fichiers `.ui`, icônes | Formulaires et ressources Qt |

Le constructeur QGIS 4 produit une copie compatible Qt 6 depuis une liste
explicite de modules. Le plugin source annonce QGIS 3.36 au minimum. Le runtime
de recette exécuté est QGIS 4 ; la version minimale reste à qualifier sous R03.
Comparer le conditionnement historique `pb_tool.cfg`/`Makefile` à la liste des
modules avant diffusion : leurs listes de fichiers sont incomplètes.

## 4. Architecture du backend

`config/settings.py` porte les paramètres communs ; `https_settings.py` ajoute
ceux du déploiement Caddy. `config/urls.py` déclare les routes. `core/models.py`
décrit principalement un schéma existant avec `managed=False`.
`core/models_rbac.py` porte les rôles, affectations et correspondances administrés
par Django. `core/admin.py` configure les formulaires et l’import de matrice.
`core/views.py` porte les vues web, le login, le proxy et les API de gestion.
Les commandes de `core/management/commands` servent aux diagnostics et aux
synchronisations.

| Routes | Usage | Protection du code |
|---|---|---|
| `/accounts/login/`, `/`, `/accounts/profile/` | Connexion et profil | Session Django pour le profil |
| `/admin/`, `/admin/rbac/…`, `/admin/audit/` | Administration | Session, statut staff et permissions selon la vue |
| `/api/login/` | Délivrance des JWT | Identifiants du compte et normalisation du champ de login |
| `/api/data/<chemin>` | Proxy PostgREST | Session ou JWT pour lire ; Bearer JWT obligatoire pour écrire |
| `/api/statistics/` et API de gestion | Tableaux de bord | `IsAdminUser` et authentification JWT |
| `/api/audit/verify/` | Vérification des chaînes | Session et statut staff |
| `/api/postgrest-info/`, `/test/` | Diagnostic et page de test | Diagnostic réservé au staff ; page de test masquée en production |
| `/logout/` | Déconnexion web | POST et protection CSRF |

Le login normal utilise `PostgrestTokenSerializer`. Un chemin de compatibilité
traite certaines anciennes tables importées. Aucune route standard de
rafraîchissement de jeton n’est déclarée dans les URL examinées.

## 5. Données et cohérence

Le schéma comporte les référentiels territoriaux, utilisateurs, membres,
bosquets, arbres, observations, relations et historiques. Des UUID, des clés
techniques et des codes métier coexistent. La clé d’une couche locale n’est
pas nécessairement la clé SQL : respecter la correspondance par table.

Contrôler sur la base cible les SRID, types et dimensions géométriques,
contraintes, clés et relations. Le modèle introspecté n’est pas une preuve
complète des contraintes réellement installées. `BASELINE_UUID_SCHEMA=legacy`
utilise les colonnes `uuid_bosquet_baseline` et `uuid_arbre_baseline` ;
`campaign` utilise `uuid_bosquet` et `uuid_arbre`. Le serveur contrôlé emploie
`campaign`. Ce réglage adapte le modèle sans renommer les données métier.

Un `migrate` sur une base vide ne recrée pas les tables métier non gérées.
Restaurer d’abord le schéma compatible, les extensions, rôles et objets SQL.
Le [guide des migrations](GUIDE_MIGRATIONS_BASE_DONNEES.md) décrit cette procédure.

## 6. Cycle des données et transactions

1. Sélection du territoire et des tables ; lecture par pages.
2. Construction des couches et vérification des correspondances.
3. Préparation de mission, GeoPackage, archives et manifeste locaux.
4. Synchronisation Mergin, collecte mobile, puis renvoi des observations.
5. Récupération et arbitrage dans les cinq onglets de validation.
6. Publication des modifications autorisées dans la base centrale.

Le bouton de publication du parcours actif déclenche les écritures sans
confirmation supplémentaire. Selon le mode, la fusion peut supprimer des
identifiants disparus du jeu d’origine ou remplacer un ensemble. La portée des
filtres et des suppressions doit être qualifiée sur une mission représentative.

Des lots peuvent réussir partiellement. Annuler une tâche ne garantit pas
l’annulation des opérations déjà validées par le serveur. Une réponse réseau
incertaine ne justifie pas une répétition aveugle de l’écriture.

## 7. Identité et audit

Distinguer le rôle métier `users.role`, l’affectation `UserRole.role.code`, les
permissions et le statut staff Django, et le rôle de connexion PostgreSQL.
Le JWT porte notamment le rôle SQL, le rôle métier, l’UUID et l’indicateur de
validation. Le serveur reste l’autorité ; masquer un bouton QGIS ne suffit pas.

Les paramètres communs utilisent HS256, un accès d’une journée et un refresh
de sept jours. Django et PostgREST partagent le secret configuré. Le proxy
recharge désormais le compte et compare le rôle du JWT à l’affectation actuelle.
La fonction SQL `public.enforce_api_identity`, appelée par le paramètre
`PGRST_DB_PRE_REQUEST`, contrôle aussi les accès directs PostgREST. Les anciens
JWT sont refusés après désactivation ou changement de rôle ; se reconnecter
après une modification d’habilitation. Les lectures par session transmettent
un JWT signé avec le rôle courant, sans repli sur le rôle anonyme.

La migration 0024 retire les lectures anonymes des tables d’identité,
d’authentification, de session et d’audit, ainsi que les privilèges de lecture
anonyme par défaut pour les futures tables. Elle ne restaure pas ces droits
à son annulation : tout retour arrière exige une revue explicite des privilèges.

Les triggers journalisent les opérations et l’acteur. Les migrations récentes
stabilisent le hash, sérialisent la chaîne par table et réparent l’historique
géométrique. Un administrateur SQL privilégié peut modifier la base : prévoir
un archivage indépendant des preuves.

## 8. Déploiement et stockage

| Élément | Valeur par défaut | Précaution |
|---|---|---|
| Backend Docker | Interne 8050 | Le lanceur local utilise 8051 |
| PostgREST | Interne 3000 ; hôte loopback 3050 | Éviter une exposition directe |
| PostgreSQL | Serveur externe ; interne 5432 | Non créé par le Compose fourni |
| HTTP | Hôte 8081 → conteneur 80 | Variante Nginx sans terminaison TLS |
| HTTPS | Caddy, 80/443 | Domaine, DNS et certificat nécessaires |
| Adminer | Profil `tools`, loopback 8080 | Facultatif, accès restreint |
| Statique | Volume `static_data` | Alimenté par `collectstatic` |
| Médias | Volume `media_data` | Desserte HTTP à configurer et tester |
| Sauvegardes | Répertoire hôte `backups` | Profil `backups` ; copie externe séparée |

L’image backend utilise Python 3.12 sur Debian Trixie ; les versions constatées
sont Django 6.1.4, Gunicorn 27.0.1 et GDAL 3.10.3. Une image séparée
`Dockerfile.backup`, fondée sur PostgreSQL 18, fournit un client `pg_dump`
compatible avec le serveur 18.6. Le dump est validé avant publication atomique.

Le réseau `teraka_network` est externe. La surcharge HTTPS remplace les ports
et lie le backend à loopback. Le healthcheck Docker vérifie un port TCP ; il
ne certifie ni le login, ni la base, ni les données de PostgREST.

En production, `DEBUG` et CORS global sont forcés à faux ; un secret faible
empêche le démarrage. L’installation observée conserve Nginx HTTP sur 8081 et
un backend sur 8050. Les indicateurs TLS restent désactivés et HSTS vaut zéro
selon la décision consignée dans `PRODUCTION_SANS_HTTPS.md`. Les quatre
avertissements de transport de `check --deploy` sont conservés dans la recette.

## 9. Capacité et disponibilité

Le Compose prévoit quatre workers Gunicorn et un délai de 120 secondes ; le
proxy utilise un délai HTTP de 30 secondes. Les tailles de pages, lots et
reprises sont configurées côté plugin. Relever les valeurs effectives avant
une campagne de charge.

Les fichiers décrivent une instance de chaque service. Ils n’établissent ni
haute disponibilité, ni réplication PostgreSQL, ni bascule Mergin. Mesurer avec
les volumes et la concurrence réels avant de contractualiser des performances.

## 10. Décisions et maintenance

| Sujet | Conséquence |
|---|---|
| Schéma historique conservé | Versionner explicitement les évolutions SQL des tables non gérées |
| Autorisations PostgREST | Contrôler les privilèges SQL et le rôle actif après chaque évolution |
| Travail déconnecté | Conserver missions, correspondances et archives jusqu’à réception complète |
| Secret partagé | Coordonner rotation Django/PostgREST et réauthentification des clients |
| Versions non figées | Épingler paquets et images avant qualification de production |
| Recette | Traiter les réserves et vérifier la cible déployée avant ouverture |

Les réserves R01 à R08 sont suivies dans le cahier de recette ; la réception
client est formalisée dans le dossier de livraison.

Réviser ce DAT, les manuels et la recette après changement de schéma, de rôle,
de route, de format de mission, de runtime QGIS ou de déploiement.
