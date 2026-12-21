# Dossier fonctionnel — Plateforme Teraka

Référence : TER-FON-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Finalité

Teraka organise la préparation des missions, la collecte géographique et
attributaire sur le terrain, l’examen des observations puis leur publication
dans la base centrale. Le portail donne accès au profil, aux indicateurs et
aux fonctions d’administration selon les habilitations.

Ce document décrit les besoins, responsabilités, règles et résultats attendus.
Le [manuel utilisateur](../../mrv_teraka/docs/MANUEL_UTILISATEUR_PLATEFORME.md)
fournit l’installation des outils, les écrans actuels illustrés et les clics
de chaque parcours. Les commandes techniques restent dans les manuels dédiés.

## 2. Acteurs

| Acteur | Mission | Responsabilité |
|---|---|---|
| Opérateur QGIS | Choisir les données et préparer le projet | Respecter le territoire, les tables et les correspondances |
| Collecteur | Télécharger, observer et synchroniser | Vérifier la mission, préserver les données locales et signaler les anomalies |
| Validateur | Comparer, corriger et sélectionner les données | Assumer les arbitrages et vérifier le périmètre avant publication |
| Administrateur fonctionnel | Gérer comptes et habilitations | Appliquer les décisions d’accès et suivre les missions |
| Exploitant | Maintenir services, sauvegardes et incidents | Préserver la disponibilité et les possibilités de reprise |

Une personne peut cumuler des responsabilités après habilitation. Le nom de
son rôle affiché ne suffit pas à prouver tous ses droits effectifs.

## 3. Données et états du parcours

Les données incluent les territoires de référence, membres, bosquets, arbres,
observations initiales et de suivi, relations et informations de mission. Les
géométries et identifiants doivent rester cohérents avec la base centrale.

Le parcours de référence est : données sélectionnées → projet préparé → mission
terrain → données reçues → validation → publication complète ou publication
partielle à traiter. Il s’agit d’un parcours métier ; les fichiers locaux, le
service Mergin et la base centrale ne forment pas un état transactionnel unique.

## 4. Parcours détaillés et résultats attendus

### F01 — Installer et ouvrir les outils

Installer la version QGIS retenue, Mergin Maps et le plugin Teraka, puis activer
les extensions. Obtenir l’adresse de la plateforme, un compte et l’espace
Mergin autorisé. Ouvrir le panneau et vérifier la présence des onglets Missions
et Réglages. Le manuel précise la procédure sur ordinateur et sur mobile.

Critère : l’opérateur peut ouvrir les écrans sans erreur, avec les versions
qualifiées et les extensions requises.

### F02 — Se connecter et choisir son périmètre

Saisir les identifiants, vérifier le service et le rôle affichés, puis choisir
les filtres territoriaux nécessaires. Une erreur d’adresse ou de territoire
doit être résolue avant le chargement.

Critère : accès avec un compte autorisé, refus avec des identifiants invalides,
et compréhension du territoire effectivement choisi.

### F03 — Charger, comparer et actualiser

Ouvrir la sélection des données depuis l’action voulue. Sélectionner les
tables ; Ctrl et Maj permettent une sélection multiple dans la liste actuelle.
Vérifier ou modifier la correspondance avant l’opération. Contrôler les couches
obtenues, leurs champs, géométries et effectifs.

Critère : seules les données attendues sont traitées et la lecture paginée ne
perd pas de lignes du périmètre. Actualiser ne doit pas effacer sans examen
un travail local non publié.

### F04 — Utiliser l’assistant de projet

L’assistant propose quatre branches : migration initiale, préparation du
parcours terrain, actualisation et modification des correspondances. La
migration initiale écrit en base et appartient à une intervention autorisée.
Pour chaque branche, vérifier les couches incluses, champs renommés, champs
écartés, identifiants et géométries avant validation.

Critère : l’action choisie et son périmètre correspondent à la demande métier.

### F05 — Préparer la mission

Sélectionner les couches utiles ; vérifier les correspondances, nommer la
mission puis examiner la seconde confirmation de préparation terrain. Contrôler
le récapitulatif : données associées à une table, couches de support, archives
et éléments ignorés. Attendre la fin de la préparation et conserver ses fichiers.

Critère : projet ouvrable, données et formulaires attendus présents, fichiers
de mission conservés et espace Mergin correct.

### F06 — Collecter et synchroniser

Sur mobile, se connecter au bon espace, télécharger la mission et synchroniser
avant départ. Ouvrir les couches et formulaires, saisir ou modifier les éléments
autorisés puis enregistrer. En zone sans connexion, vérifier l’enregistrement
local. Au retour, synchroniser et traiter les erreurs avant de signaler la fin.

Critère : les observations sont disponibles après synchronisation ; aucune
mission locale non synchronisée n’est supprimée ou réinstallée.

### F07 — Récupérer et examiner

Actualiser la liste des missions, récupérer les données terrain et ouvrir la
validation. Examiner les cinq onglets : Validation, Problèmes, Comparaison,
Données, Résumé. Contrôler les pages suivantes, les couches différées et les
écarts de géométrie ou d’identifiants.

Critère : le validateur distingue données de base, données terrain et résultat
retenu, y compris les éléments en erreur ou exclus.

### F08 — Corriger, exclure et publier

Choisir les valeurs retenues, corriger manuellement si nécessaire, exclure les
éléments non recevables et vérifier les tables publiables. Une inclusion
explicite d’une ligne en erreur exige une décision consciente. Relire le Résumé
avant le bouton de publication : ce bouton commence les écritures dans le
parcours actuel, sans confirmation supplémentaire.

Critère : résultat conforme aux arbitrages, compte rendu de réussite ou
d’erreur lisible et contrôle dans la base. Toute réussite partielle reste
identifiée ; une annulation n’est pas considérée comme un retour arrière.

### F09 — Consulter le portail

Ouvrir le profil, vérifier les informations de compte, indicateurs et actions
disponibles. Les personnels habilités accèdent à l’administration, au RBAC et
à l’audit. Se déconnecter en fin d’utilisation sur un poste partagé.

Critère : affichage conforme au compte et refus des fonctions hors habilitation.
Après changement de rôle, se reconnecter ; après désactivation, les nouvelles
requêtes des anciens jetons sont refusées côté serveur.

### F10 — Déclarer une anomalie

Noter l’heure, l’étape, la mission, la couche/table, le nombre d’éléments et le
message d’erreur. Utiliser l’affichage détaillé, la copie ou l’export des erreurs
en retirant les informations sensibles avant envoi au support.

Critère : le support peut reproduire le problème sans recevoir de mot de passe,
de jeton ou une copie inutile des données personnelles.

## 5. Règles fonctionnelles à préserver

| Référence | Règle | Vérification |
|---|---|---|
| RF01 | Respecter le territoire et les tables choisis | Comparer échantillon, effectifs et filtres |
| RF02 | Conserver les identifiants métier et les relations | Examiner clés, nouvelles lignes et références |
| RF03 | Préserver une valeur zéro ou faux valide | Cas de validation dédiés |
| RF04 | Une valeur terrain vide peut conserver la base selon la règle actuelle | Comparer base/terrain/résultat et documenter le choix |
| RF05 | Toute correction manuelle doit être relue | Vérifier type, unité et résultat publié |
| RF06 | Distinguer exclusion, erreur et donnée validée | Vérifier Résumé et liste réellement envoyée |
| RF07 | Ne pas confondre synchronisation Mergin et publication centrale | Contrôler les deux états séparément |
| RF08 | Ne pas annoncer une publication complète après erreur partielle | Contrôler les lots et conserver la mission |
| RF09 | Respecter les habilitations côté serveur | Essais positifs et refus, indépendants de l’affichage QGIS |
| RF10 | Préserver missions et archives jusqu’à réception | Vérifier les fichiers avant purge ou réinstallation |

## 6. Réception et limites

Les contrôles exécutés couvrent la logique du plugin, une partie des écrans
et les API backend sur base restaurée. Le périmètre documentaire et les pièces
remises sont identifiés dans le [bordereau de livraison](DOSSIER_LIVRAISON_CLIENT_TERAKA.md).
La réception métier requiert aussi une mission représentative avec un poste
QGIS qualifié, un mobile, l’espace Mergin réel et un valideur habilité. Les
résultats effectués, les refus attendus et les blocages sont consignés dans le
[cahier de recette](CAHIER_RECETTE_TERAKA.md). Les résultats automatiques ne valent pas réception métier. La décision
revient au représentant client habilité, après examen des scénarios et
traitement ou acceptation explicite des réserves R01 à R08.
