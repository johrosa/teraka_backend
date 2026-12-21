# Dossier de livraison client — Plateforme Teraka

Référence : TER-LIV-01 · Version 1.0 · 7 décembre 2026.

## 1. Objet de la remise

Le présent dossier constitue le point d’entrée de la livraison documentaire
Teraka. Il présente les composants couverts, l’état technique constaté, les
pièces remises, les responsabilités de reprise et les conditions de réception.
Il est destiné aux représentants du client, aux utilisateurs référents et
aux équipes habilitées de maintenance, d’exploitation et de sécurité.

La remise comprend onze documents en Word modifiable et PDF, les sources
éditables, les illustrations de l’interface et une sélection de preuves de
recette. Le statut du dossier est **remis pour examen et réception**.
La décision de réception appartient aux représentants désignés par le client.

| Identification | Valeur |
|---|---|
| Produit | Plateforme Teraka et plugin QGIS MRV Teraka |
| Émetteur documentaire | iTeraka |
| Destinataire | Équipe cliente Teraka |
| Date de l’édition et de la campagne technique de référence | 7 décembre 2026 |
| Révision des documents techniques et fonctionnels | 1.1 |
| Révision du manuel utilisateur | 1.4 |
| Statut de réception | En attente de décision du client |
| Diffusion | Client et équipes habilitées |

Les versions documentaires identifient les documents remis. Elles ne changent
pas la version déclarée du plugin et ne remplacent pas l’identification du
paquet applicatif distribué.

## 2. Périmètre livré et dépendances

| Composant | Fonction couverte par le dossier | Limite de la remise |
|---|---|---|
| Plugin QGIS MRV Teraka | Connexion, données, préparation de mission, validation et publication | Compatibilité du paquet utilisateur à confirmer sur les postes cibles |
| Portail Django | Connexion, profil, indicateurs, administration et audit | Fonctions accessibles selon les habilitations |
| API Django et PostgREST | Authentification, lecture et écritures autorisées | Privilèges SQL et schéma métier requis |
| PostgreSQL/PostGIS | Données, géométries, droits, historique et sauvegardes | Le schéma métier existant doit être conservé et versionné |
| Services Docker | Backend, API de données, passerelle et planificateur de sauvegarde | Infrastructure PostgreSQL externe à la composition applicative |
| Mergin Maps | Parcours de préparation, collecte et synchronisation documenté | Service tiers, comptes et recette sur mobile à qualifier avec le client |

Le périmètre applicatif examiné correspond aux dépôts `mrv_teraka` et
`backend_django`. Les autres applications éventuellement hébergées sur le
même serveur, les licences et abonnements tiers et les engagements de service
ne sont pas réputés couverts par cette remise documentaire.
L’archive documentaire ne constitue pas l’archive d’installation du plugin.

## 3. Bordereau des documents remis

| Référence | Document | Destinataire principal | Version |
|---|---|---|---|
| TER-LIV-01 | Dossier de livraison client | Représentants du client | 1.0 |
| TER-DEV-01 | Rapport de développement | Responsable technique et maintenance | 1.1 |
| TER-PLG-01 | Rapport de développement et de livraison du plugin | Maintenance QGIS | 1.1 |
| TER-DAT-01 | Dossier d’architecture technique | Architecture et exploitation | 1.1 |
| TER-DEP-01 | Manuel de déploiement | Équipe de déploiement | 1.1 |
| TER-EXP-01 | Manuel d’exploitation et d’administration | Exploitant et administrateurs | 1.1 |
| TER-MIG-01 | Guide des migrations et changements de base | Administrateur de base et maintenance | 1.1 |
| TER-FON-01 | Dossier fonctionnel | Référents métier | 1.1 |
| TER-MU-01 | Manuel utilisateur illustré | Utilisateurs finaux | 1.4 |
| TER-SEC-01 | Dossier de sécurité | Responsable sécurité | 1.1 |
| TER-REC-01 | Cahier de recette et résultats | Équipe de réception | 1.1 |

Le fichier `README.md` de l’archive donne accès à chaque Word et PDF.
`manifest.json` associe références, versions et fichiers ; les empreintes
SHA-256 des documents figurent dans `preuves/EMPREINTES_DOCUMENTS.json`.
Les PDF doivent rester regroupés pour conserver leurs liens croisés.

Le manuel utilisateur présente l’installation et les parcours métier, avec
18 illustrations d’écrans utilisant des données de démonstration. Les
commandes d’administration et de migration se trouvent dans les guides
techniques, pour leurs destinataires habilités.

## 4. État technique constaté

Le backend a été configuré en production : `ENV=production`, `DEBUG=False`,
CORS limité, secret partagé renouvelé et accès sensibles protégés. Les
migrations 0021 à 0024 ont été appliquées. Les services applicatifs ont été
recréés et leur disponibilité a été vérifiée.

L’environnement constaté utilise Python 3.12, Django 6.1.4, Gunicorn 27.0.1,
GDAL 3.10.3 et PostgreSQL 18.6. L’inventaire expurgé de l’environnement et
les éléments de vérification sont joints au dossier de preuves.

| Vérification de référence | Résultat |
|---|---|
| Logique du plugin hors QGIS | 107 tests réussis |
| Compatibilité QGIS4/Qt6 sur la copie générée | 12 tests réussis |
| Backend avec PostgreSQL réel | 53 tests réussis |
| Authentification, droits, audit et opérations API d’essai | 87 contrôles réussis |
| Sauvegarde par le service corrigé | Archive valide de 77 240 202 octets |
| Restauration de cette archive | Réussie sur base isolée, puis recette backend/API réussie |
| Cohérence modèles/migrations | Aucune modification de migration détectée |

Ces résultats désignent les contrôles exécutés ; ils ne constituent pas un
pourcentage de couverture ni une validation de tous les parcours terrain.
La révision éditoriale du dossier ne constitue pas une nouvelle exécution des
tests applicatifs. Le [cahier de recette](CAHIER_RECETTE_TERAKA.md) précise
les environnements, critères, résultats et limites.

## 5. Réserves présentées à la réception

Le registre de référence est la section 11 du cahier de recette. Les mêmes
identifiants sont utilisés dans les autres documents.

| Référence | Réserve ouverte | Traitement attendu |
|---|---|---|
| R01 | HTTPS différé à la date de remise | Planifier domaine/TLS et qualifier les clients ; conserver l’indication serveur |
| R02 | Avis de sécurité sur GDAL 3.10.3 | Qualifier les avis et les correctifs de la bibliothèque native puis rejouer la recette |
| R03 | Runtime QGIS 3.36 non exécuté | Qualifier la version minimale annoncée et les postes retenus |
| R04 | Parcours mobile/Mergin complet non exécuté | Réaliser une mission représentative, incluant le travail hors connexion |
| R05 | Livraison SMTP réelle non exécutée | Vérifier l’envoi et les erreurs avec un destinataire de recette autorisé |
| R06 | Charge représentative non exécutée | Définir les volumes et objectifs, puis mesurer |
| R07 | Habilitations et reprise à compléter | Revoir compte SQL, matrice, accès réseau, copie indépendante et objectifs de reprise |
| R08 | Tests historiques et identification du paquet plugin | Qualifier les six modules en échec, le conditionnement et l’empreinte du ZIP applicatif |

Le report de HTTPS est consigné dans `PRODUCTION_SANS_HTTPS.md` sur le serveur.
Les quatre avertissements Django de transport sont attendus dans ce mode.
Cette décision d’exploitation ne vaut pas acceptation automatique des réserves
par le client. Aucune réception sans réserve n’est déclarée dans ce dossier.

## 6. Transfert à l’exploitation et au support

| Élément à transférer | Support de référence | Modalité |
|---|---|---|
| Architecture et dépendances | DAT | Revue avec l’équipe technique cliente |
| Configuration et commandes | Déploiement, exploitation et migrations | Remise à l’équipe habilitée ; vérification sur l’environnement cible |
| Utilisation et consignes de mission | Manuel utilisateur et dossier fonctionnel | Prise en main avec un référent métier |
| Identifiants et secrets | Canal d’accès sécurisé distinct | Aucun secret dans les documents ou l’archive |
| Sauvegardes et copies des données | Politique d’exploitation | Stockage protégé, séparé de l’archive documentaire |
| Incidents et demandes d’évolution | Manuel d’exploitation, section incidents | Désignation du point d’entrée client et du circuit d’escalade |

Les noms des intervenants, les coordonnées de support, les horaires et délais
de service, les objectifs de reprise et les échéances des réserves sont à
convenir lors du transfert. Aucun engagement de service non approuvé n’est
créé par cette documentation. Les demandes de support doivent préciser
l’étape, la mission, l’heure et le message expurgé, sans mot de passe ni jeton.

## 7. Conditions et procédure de réception

1. Vérifier le bordereau, l’ouverture des fichiers et les empreintes de la remise.
2. Examiner les résultats de recette et leurs preuves avec l’équipe technique.
3. Réaliser les scénarios métier complémentaires sur les postes, comptes et missions retenus.
4. Examiner chaque réserve, désigner son responsable et convenir de sa décision et de son échéance.
5. Formaliser la réception, la réception avec réserves ou le refus motivé dans le procès-verbal.
6. Conserver le dossier reçu, la version applicative correspondante et les décisions signées.

Une évolution ultérieure doit mettre à jour les documents et rejouer les
contrôles affectés. La présence d’un formulaire de signature ne vaut pas
signature ou approbation de la livraison.

## 8. Procès-verbal de remise et de réception

| Rubrique | Information à compléter lors de la réception |
|---|---|
| Client / organisation | |
| Représentant client — nom et fonction | |
| Représentant technique — nom et fonction | |
| Date et lieu de la remise | |
| Référence du dossier reçu | TER-LIV-01, version 1.0, édition du 7 décembre 2026 |
| Identifiant et empreinte du paquet applicatif retenu | |
| Décision | Réception / réception avec réserves / refus motivé |
| Réserves retenues et justificatifs de clôture | R01 à R08 à examiner individuellement |
| Responsables et échéances convenus | |
| Observations du client | |
| Date et signature du représentant client | |
| Date et signature du représentant technique | |

La liste détaillée des contrôles et le registre de suivi figurent dans le
[cahier de recette](CAHIER_RECETTE_TERAKA.md). Le présent bordereau et ce
cahier doivent être conservés avec la même édition documentaire.
