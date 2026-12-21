# Cahier de recette et résultats — Plateforme Teraka

Référence : TER-REC-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Objet et statut de réception

Ce cahier présente les critères, environnements et résultats de la campagne
de référence du 7 décembre 2026. Il accompagne les documents du bordereau
[TER-LIV-01](DOSSIER_LIVRAISON_CLIENT_TERAKA.md) et fournit les éléments
nécessaires à la décision de réception du client.

Le backend fonctionne en mode production et les migrations 0021 à 0024 sont
appliquées. La recette de l’image déployée réussit : 53 tests backend et
87 contrôles API. La sauvegarde du service corrigé a été restaurée avant
réexécution de ces contrôles. Les essais du plugin comprennent 107 tests
hors QGIS et 12 tests dédiés QGIS4/Qt6 réussis.

**Statut : présenté à la réception, avec réserves ouvertes R01 à R08.**
La décision de réception et les responsables des actions restent à formaliser
par les parties. La révision documentaire ne constitue pas une nouvelle
campagne applicative et ne clôt pas les contrôles non exécutés.

## 2. Environnements de recette et de livraison

| Environnement | Usage | Référence constatée |
|---|---|---|
| Contrôles plugin hors QGIS | Logique, réseau simulé et règles | Python 3.13.2 sur Windows |
| QGIS4/Qt6 | Copie de compatibilité générée, widgets réels et données de démonstration | QGIS 4.0.0, Qt 6.8.1 |
| Services conteneurisés | Construction, migration, sauvegarde et disponibilité | Docker 29.9.3, Compose 5.7.0 |
| Image backend déployée | Même image pour le service et la recette finale | Python 3.12, Django 6.1.4, Gunicorn 27.0.1, GDAL 3.10.3 |
| PostgreSQL de référence | Source sauvegardée et base de recette distincte | PostgreSQL 18.6, outils de sauvegarde 18.6 |

La recette finale écrit uniquement dans une base isolée issue de restauration,
avec un PostgREST d’essai sans port hôte publié. Les autres applications de
l’infrastructure ne font pas partie de ce périmètre. L’accès applicatif livré
reste HTTP dans le réseau autorisé, HTTPS étant différé sous R01.

L’inventaire expurgé `preuves/ETAT_ENVIRONNEMENT_LIVRE.json` conserve les
constats runtime, services, migrations, disponibilité et sauvegarde. Les
versions des paquets sont jointes séparément. L’identification du ZIP plugin
et sa qualification sur poste client restent suivies sous R08.

## 3. Méthode de recette et lecture des résultats

Les écritures de test emploient des comptes fictifs et une table dédiée dans
une copie restaurée. Le script serveur impose un nom de base préfixé
`_teraka_recette_`, distinct de la source. Le conteneur PostgREST d’essai n’a
pas de port hôte publié. À la fin, seuls cette base et ce conteneur temporaires
sont supprimés, et le fichier privé d’environnement de test est retiré.

La production reçoit les migrations et les correctifs autorisés, pas les
opérations CRUD fictives. Aucun e-mail de recette n’est envoyé. Les anciens
dumps invalides sont identifiés plutôt que présentés comme restaurables.

| Statut | Signification |
|---|---|
| PASS | Critère défini vérifié dans l’environnement nommé |
| FAIL | Critère non atteint ; consulter le résultat détaillé |
| RÉSERVE | Contrôle réalisé avec limite ou avis restant à qualifier |
| NON EXÉCUTÉ | Prérequis réel absent ; ne compte pas comme réussite |
| DIFFÉRÉ | Action reportée par décision explicite du propriétaire |

Un code de commande zéro ne transforme pas des avertissements ou des
compteurs d’anomalie en succès sans réserve. La sélection de preuves jointe correspond aux résultats de référence.
Les essais préparatoires et journaux intermédiaires sont archivés dans le
dossier technique interne et ne doivent pas être confondus avec cette synthèse.

## 4. Synthèse des résultats finaux

| Référence | Contrôle | Résultat final | Pièce justificative dans `preuves/` |
|---|---|---|---|
| PLG01 | Tests de logique plugin hors QGIS | 107 tests, PASS | `tests_hors_qgis.txt` |
| PLG02 | Copie QGIS4/Qt6 et widgets réels | 12 tests, PASS | `tests_qgis4.txt` |
| PLG03 | Captures de l’interface actuelle | 18 captures réelles avec données de démonstration | `captures.json` |
| BCK01 | Tests backend, SQL réel compris | 53 tests, PASS, sans saut SQL | `FINAL_SERVEUR_UNIT-POSTGRES-COPY.txt` |
| API01 | Authentification, autorisations et opérations d’essai | 87 contrôles, tous PASS | `FINAL_SERVEUR_API-SECURITY.json` |
| MIG01 | Répétition sur copie avant déploiement | 0021 à 0024 appliquées, PASS | `SERVEUR_MIGRATIONS-COPY.txt` |
| MIG02 | État final des modèles/migrations | Aucune modification de migration détectée, PASS | `FINAL_SERVEUR_MIGRATION-DRIFT-COPY.txt` |
| MIG03 | Migrations sur la vraie cible | 0021 à 0024 appliquées, puis `migrate --check` réussi | `ETAT_ENVIRONNEMENT_LIVRE.json` |
| DEP01 | Construction et configuration | Images backend/sauvegarde construites, configuration Compose et Gunicorn valides | `ETAT_ENVIRONNEMENT_LIVRE.json` |
| DEP02 | Django et dépendances installées | `check` sans problème ; `pip check` réussi | `ETAT_ENVIRONNEMENT_LIVRE.json` |
| DEP03 | Django déploiement | 4 avertissements TLS conservés, DIFFÉRÉ | `ETAT_ENVIRONNEMENT_LIVRE.json`, contrôles de déploiement |
| SAV01 | Dump réel par le nouveau service | Archive valide, 77 240 202 octets, PASS | `ETAT_ENVIRONNEMENT_LIVRE.json`, sauvegarde |
| SAV02 | Restauration de ce dump et recette | Restauration, 53 tests et 87 contrôles réussis, nettoyage PASS | `FINAL_SERVEUR_results.json` |
| SAV03 | Calendrier et erreurs du planificateur | Jours 1/01 et refus des archives défectueuses vérifiés | `planificateur_sauvegarde.json` |
| SEC01 | Audit PyPI de l’image déployée | RÉSERVE : avis GDAL ; autres paquets sans avis renvoyé dans ce périmètre | `dependances_image_production_osv.json` |
| CMP01 | Contrôles complémentaires du plugin | 6 modules en échec, réserve R08 | `controles_complementaires.json`, `EXTRA-*.txt` |

Les nombres de tests unitaires et de contrôles API sont des catégories
séparées ; ils ne sont pas additionnés en un taux global de couverture.
Les captures démontrent des écrans, pas une mission mobile de bout en bout.

## 5. Matrice des contrôles API et sécurité

Les 87 lignes du fichier JSON donnent l’identifiant, le statut et le détail
observé/attendu. Le journal texte associé est `FINAL_SERVEUR_API-COPY.txt`.

| Famille | Cas vérifiés | Résultat attendu et obtenu |
|---|---|---|
| Anonyme | Profil, administration, audit, proxy et API staff | Redirection vers login ou refus selon la route |
| Login | Compte actif, mauvais accès, CSRF web et compte désactivé | Délivrance autorisée seulement dans les cas valides |
| JWT | Jeton absent, malformé, altéré et expiré | Refus |
| Retrait de droits | Ancien JWT après désactivation ou changement de rôle | Refus par Django et PostgREST |
| Session | Lecture avec rôle courant ; tentative d’écriture sans Bearer | Lecture selon droits ; écriture refusée |
| Colonnes sensibles | Sélection de zéro ligne, anonyme et chemins authentifiés ciblés | Accès non autorisés refusés, sans extraction de hash |
| CRUD | Création, lecture, modification, suppression dans une table d’essai | Succès pour le rôle habilité, refus du rôle lecture |
| Staff | Gestion, statistiques, export | Accès habilité accepté et accès hors profil refusé |
| Audit | Acteur, trois opérations, chaîne et altération volontaire d’essai | Attribution et détection de l’anomalie vérifiées |
| Configuration | Production, CORS, routes de diagnostic et logout | Refus des origines inconnues ; diagnostic protégé ; GET logout refusé |

Les statistiques et l’export ont été vérifiés après adaptation des noms
physiques d’UUID du schéma serveur. L’export actuel est un échantillon JSON
limité à 100 lignes par famille ; ne pas le présenter comme un export complet
CSV ou comme une sauvegarde.

## 6. Intégrité et migrations de base

Les 53 tests backend comprennent neuf essais SQL réels portant sur réparation
d’historique, refus d’une fonction inconnue, concurrence, commit/rollback,
atomicité des imports, inspection des séquences sans consommation,
unicité des affectations et refus des doublons existants, ainsi que le
chaînage d’audit concurrent. Les autres tests couvrent notamment les paramètres,
le lancement serveur, le proxy, les rôles et les mots de passe d’administration.

La répétition avant bascule a restauré une sauvegarde antérieure puis appliqué
0021 à 0024. La répétition finale a restauré le nouveau dump déjà à jour :
elle vérifie la restauration et la cohérence, pas une seconde application
fictive de migrations déjà enregistrées.

Les migrations suivantes ont été appliquées sur la cible de production :

1. 0021 : réparation ciblée de l’opérateur de géométrie de l’historique bosquet.
2. 0022 : sérialisation du chaînage d’audit.
3. 0023 : unicité utilisateur-rôle, avec refus des doublons avant contrainte.
4. 0024 : révocation des lectures sensibles et vérification SQL d’identité.

Les garde-fous des migrations ont été conservés. Le réglage `BASELINE_UUID_SCHEMA=campaign`
correspond aux colonnes présentes sur la cible. La migration 0024 ne réaccorde
pas automatiquement les anciens privilèges en retour arrière.

## 7. Sauvegarde et essai de restauration

Une sauvegarde complète préalable à l’intervention a été vérifiée. Le service
de sauvegarde corrigé a ensuite produit l’archive de référence
`teraka_2026-12-07_12-54-23.dump`, d’une taille de 77 240 202 octets.
Son empreinte SHA-256 est :

```text
3c390a1e82d61cca1c2f486b1c7cbbe1614813e5a7984f435d59ae3703da6746
```

Son catalogue a été vérifié avec `pg_restore` 18, puis le contenu a été
réellement restauré dans une nouvelle base. Les 53 tests backend et 87 contrôles
API y passent. Le nettoyage de la base de recette est confirmé dans les résultats joints.
L’archive invalide identifiée pendant la préparation est écartée du jeu
de sauvegardes restaurables.
Les sauvegardes réelles restent privées sur le serveur ; elles ne sont pas
jointes à la livraison documentaire.

Les essais de planificateur utilisent le vrai script avec horloge, dump et
SMTP simulés. Ils éprouvent les jours `1` et `01`, puis les erreurs de dump,
archive vide et archive illisible. Ils ne valident pas la livraison d’un mail.
L’exercice ne prouve pas encore une reprise complète des médias, certificats,
missions et postes, ni l’existence d’une copie hors serveur.

## 8. Vérification de l’environnement livré

Le contrôle runtime constate `ENV=production`, `DEBUG=False`, CORS global faux,
secret robuste, schéma UUID `campaign` et processus Gunicorn à quatre workers.
Les services backend, PostgREST, sauvegarde et passerelle sont démarrés ;
le backend est déclaré sain. Les contrôles HTTP reçoivent :

| Requête | Réponse |
|---|---|
| Login backend et login par la passerelle | 200 |
| Lecture métier anonyme | 401 |
| Diagnostic interne anonyme | 403 |
| Page de test de production | 404 |
| GET déconnexion | 405 |
| Tables sensibles sans authentification | Refus 401 |
| Origine CORS non approuvée | Aucun en-tête d’autorisation |

`check` ne signale aucune anomalie de configuration. La commande
`check --deploy` conserve exactement W004, W008, W012 et W016, liés à HTTPS
reporté. Le fichier `PRODUCTION_SANS_HTTPS.md` est présent sur le serveur.
La rotation du secret impose une reconnexion des utilisateurs.

## 9. Corrections incluses dans la livraison

| Point de contrôle | État livré et vérification |
|---|---|
| Lecture anonyme de tables sensibles | Migration 0024, chemins session corrigés ; contrôles finaux réussis |
| JWT encore accepté après retrait du rôle/activité | Relecture Django et prérequête SQL ; refus finaux réussis |
| Diagnostics publics, logout GET | Restrictions staff/production et formulaire POST ; contrôles réels réussis |
| CORS permissif, secret faible, environnement development | Paramètres et secret de production ; runtime contrôlé |
| Client pg_dump 15 contre serveur 18, dump vide | Image de sauvegarde PostgreSQL 18, publication atomique, nouveau dump restauré |
| Jour mensuel `1` comparé à `01` | Comparaison numérique, deux cas testés |
| GDAL insuffisant pour Django, ancien Gunicorn | Base Trixie/GDAL 3.10.3 et Gunicorn 27 ; contrôle de démarrage réussi, avis GDAL encore ouverts |
| Statistiques/export en erreur sur la cible | Mapping UUID explicite et agrégat par GPS ; recette finale réussie |
| Compatibilité des tests backend | Harnais AST actualisé et assertion du formulaire Django courant ; suite finale 53/53 |

La correction de démarrage de GDAL ne clôt pas ses avis de vulnérabilité.
OSV renvoie des entrées avec alias pour plusieurs CVE ; lire les détails et
ne pas les compter comme dix vulnérabilités indépendantes. Une mise à niveau
native compatible ou des correctifs fournisseur restent à qualifier.

## 10. Contrôles complémentaires et écarts ouverts

Les 13 modules complémentaires ont été exécutés : sept passent, six échouent.
Les échecs conservés sont `test_final_uuid_pk`, `test_mrv_teraka_dockwidget`,
`test_qgis_environment`, `test_resources`, `test_translations` et
`test_validation_defaults`. Les journaux montrent notamment une attente de clé
ancienne, un arrêt du processus QGIS, un environnement/provider différent,
un espace de ressources et une traduction historiques, ainsi que des enums
Qt5 absentes de Qt6. Ces résultats sont maintenus dans le bilan et suivis sous R08.

La copie QGIS4 générée et ses 12 tests dédiés passent, mais ne rendent pas
ces anciens scripts compatibles. `test_ui_responsiveness` repose sur des
vérifications simples ; son succès ne mesure pas une latence réelle sous charge.
Le conditionnement historique du plugin reste à aligner sur les modules runtime.

## 11. Registre des réserves de réception

Les responsables ci-dessous sont les fonctions concernées, à confirmer lors
de la réception. Les échéances restent à convenir ; aucune réserve n’est
réputée acceptée du seul fait de sa présence dans ce registre.

| ID | État et réserve | Critère de clôture | Fonction concernée |
|---|---|---|---|
| R01 | Différé : HTTPS et certificat | Domaine/TLS vérifiés, clients compatibles, cookies et redirection qualifiés ; politique HSTS décidée | Exploitation et sécurité |
| R02 | Ouverte : avis de sécurité GDAL | Avis et correctifs natifs qualifiés, image reconstruite et contrôles ciblés réussis | Maintenance et sécurité |
| R03 | Non exécuté : QGIS 3.36 | Paquet installé et parcours vérifiés sur la version minimale et les postes retenus | Maintenance QGIS |
| R04 | Non exécuté : mobile/Mergin complet | Mission représentative réussie, collecte hors connexion, conflits, synchronisation et publication contrôlés | Référent métier |
| R05 | Non exécuté : SMTP réel | Livraison et erreur d’envoi vérifiées avec un destinataire de recette autorisé | Exploitation |
| R06 | Non exécuté : charge représentative | Volumes, concurrence et objectifs convenus ; mesures et résultats examinés | Technique et métier |
| R07 | Ouverte : habilitations et reprise | Compte SQL, matrice, accès réseau, copie indépendante et objectifs de reprise validés | Exploitation et sécurité |
| R08 | Ouverte : anciens tests et paquet du plugin | Six modules qualifiés ; ZIP identifié, complet, empreinté et installé sur poste cible | Maintenance QGIS |

Le report de HTTPS est une décision d’exploitation consignée sur le serveur.
Il n’est pas assimilé à une acceptation des réserves par le client.
Les restrictions et mesures associées sont détaillées dans le
[dossier sécurité](DOSSIER_SECURITE_TERAKA.md) et le
[rapport du plugin](../../mrv_teraka/docs/RAPPORT_LIVRAISON_PLUGIN_MRV_TERAKA.md).

## 12. Matrice de réception fonctionnelle

| Parcours | Preuve disponible | Validation restante |
|---|---|---|
| Installation et connexion QGIS | Manuel illustré, tests de configuration et authentification | Poste utilisateur et version minimale |
| Chargement et correspondances | Tests plugin et widgets QGIS4 | Tables/territoires et volumes représentatifs |
| Préparation mission | Écrans réels, cas unitaires et manuel pas à pas | Mission et espace Mergin de recette |
| Collecte mobile | Parcours documenté | Appareil réel, hors connexion et synchronisation |
| Validation et publication | 12 tests QGIS4, règles unitaires, CRUD API d’essai | Arbitrage métier, suppressions et reprise partielle sur mission représentative |
| Administration et audit | 53 tests backend et 87 contrôles API | Matrice complète des profils et conservation des preuves |
| Déploiement et reprise | Construction, migration, service et restauration exécutés | Reprise complète et engagements RPO/RTO |

## 13. Pièces justificatives et traçabilité

Le répertoire `preuves/` de la remise contient les résultats retenus et un
index précisant leur portée et leur origine. Les résultats API détaillent
les 87 critères, valeurs attendues et valeurs observées. Les journaux backend
et QGIS documentent les nombres de tests et leurs environnements.

L’inventaire de l’environnement est un extrait structuré des contrôles
serveur de référence. Les chemins du poste de préparation sont expurgés dans
les copies remises ; les résultats et statuts des essais sont conservés.
Les journaux préparatoires complets restent archivés dans le dossier technique
interne. Aucun secret ou dump métier ne fait partie de la remise documentaire.

Les scripts de reproduction sont conservés dans les dépôts de maintenance.
Toute répétition doit préserver l’isolation des écritures et utiliser la
version d’image, la base, les profils et les critères identifiés dans sa fiche
de campagne. La preuve « No changes detected » signifie qu’aucune nouvelle
migration n’est générée depuis les modèles ; elle ne remplace ni la vérification
d’application des migrations ni la recette métier.

## 14. Suivi et procès-verbal de réception

| Rubrique | Valeur ou décision |
|---|---|
| État présenté | Configuration de production et résultats du 7 décembre 2026 |
| Documents remis | Onze pièces du bordereau TER-LIV-01 en Word/PDF, sources, illustrations et preuves |
| Réserves soumises à décision | R01 à R08 du registre ci-dessus |
| Responsable technique | À renseigner par l’organisation |
| Responsable métier | À renseigner après mission représentative |
| Responsable sécurité | À renseigner après revue des réserves |
| Date et décision de réception | À compléter : acceptation, acceptation avec réserves ou refus |
| Échéances et responsables des réserves | À attribuer explicitement |

Le procès-verbal de remise figure dans le
[dossier de livraison client](DOSSIER_LIVRAISON_CLIENT_TERAKA.md). La clôture
d’une réserve doit mentionner la preuve, la date et le décideur habilité.
