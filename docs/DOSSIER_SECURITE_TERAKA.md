# Dossier de sécurité — Plateforme Teraka

Référence : TER-SEC-01 · Version 1.1 · 7 décembre 2026 · Édition client.

## 1. Périmètre et portée

Ce dossier couvre les comptes, sessions et JWT, les rôles SQL, Django,
PostgREST, les données métier, les projets terrain, les sauvegardes et l’audit.
Il distingue les constats initiaux des corrections réellement déployées.
Le [cahier de recette](CAHIER_RECETTE_TERAKA.md) répertorie les preuves.

La recette finale emploie l’image Docker déployée et une restauration complète
dans une base temporaire du cluster PostgreSQL du serveur. Les comptes et les
écritures d’essai restent dans cette copie. Les contrôles HTTP de production
sont limités à la disponibilité et aux refus d’accès. Cette campagne ne constitue
ni un test d’intrusion exhaustif, ni une certification de conformité.

La décision d’exploitation à la date de remise est de différer HTTPS (R01). Le serveur est en mode production,
mais la sécurité du transport applicatif reste une réserve explicite.

## 2. Actifs et frontières de confiance

| Actif | Menace | Protection et responsabilité |
|---|---|---|
| Identifiants et JWT | Vol, usurpation, maintien d’un ancien accès | Hachage, secret robuste, contrôle du compte et du rôle ; protection des postes |
| Données personnelles et géographiques | Lecture ou export excessifs | Privilèges SQL, habilitation nominative, conservation limitée des copies |
| Base centrale | Modification ou suppression hors périmètre | Autorisations, contraintes, transactions, sauvegardes et contrôles négatifs |
| Missions et correspondances | Mauvais rattachement, perte ou écrasement | Vérification du territoire, des identifiants et versions ; archives conservées |
| Audit | Effacement ou altération | Chaînage, vérification et copie indépendante à accès restreint |
| Sauvegardes | Archive vide, vol, perte ou restauration impossible | Droits restrictifs, client compatible, vérification et restauration éprouvée |
| Images et dépendances | Vulnérabilité ou construction non reproductible | Inventaire, qualification des avis et conservation des images validées |

Les frontières sont le poste QGIS, le mobile, Mergin, la passerelle, Django,
PostgREST et PostgreSQL. Un bouton masqué ne protège pas une API. Les missions
et sauvegardes peuvent contenir les mêmes données sensibles que la base.

## 3. Corrections de sécurité livrées

### SEC01 — Lecture anonyme de tables sensibles : corrigée

La recette initiale autorisait une sélection de colonne de mot de passe avec
zéro ligne retournée ; aucun hash n’a été extrait pour ce contrôle. La migration
0024 révoque la lecture de `web_anon` et de `PUBLIC` sur les tables d’identité,
d’authentification, de session, d’audit et de configuration RBAC. Elle retire
aussi la lecture anonyme par défaut pour les futures tables.

Les lectures du proxy par session portent désormais un JWT du rôle courant,
sans accès de repli anonyme. La recette finale contrôle les chemins anonyme,
session et JWT. Sur le service réel, les sélections de zéro ligne sur `users`,
`audit_log` et `django_session` sont refusées. Le port PostgREST reste lié à
loopback ; la protection SQL s’applique indépendamment de cette restriction réseau.

### SEC02 — JWT après désactivation ou changement de rôle : corrigé

Le proxy recharge le compte avec `JWTAuthentication`, vérifie son activité et
compare le rôle signé à l’affectation actuelle. PostgREST appelle aussi
`public.enforce_api_identity` avant la requête. Cette fonction SQL utilise un
`search_path` fixé et refuse un compte absent, inactif ou un rôle devenu obsolète.
La recette finale vérifie ces refus sur les deux chemins.

Le contrôle porte sur les nouvelles requêtes. Il ne retire pas une copie locale,
n’annule pas une requête déjà engagée et ne remplace pas le traitement du compte
Mergin. Un changement de mot de passe seul n’est pas présenté comme une liste
de révocation de tous les JWT : désactiver le compte en cas de retrait d’accès.

Les tokens d’accès restent configurés pour une journée ; aucune route standard
de rafraîchissement n’est déclarée. Après changement de rôle ou rotation du
secret, les utilisateurs doivent se reconnecter.

### SEC03 — Configuration permissive : corrigée, transport réservé

`ENV=production` impose `DEBUG=False` et `CORS_ALLOW_ALL_ORIGINS=False`.
Les origines autorisées sont explicites. Un secret faible empêche le démarrage.
Le secret partagé Django/PostgREST a été renouvelé sans le joindre aux preuves.
Le service réel refuse l’origine web non approuvée utilisée pour le contrôle.

HTTPS reste différé selon la décision d’exploitation consignée (R01). Les indicateurs
`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` sont faux
et `SECURE_HSTS_SECONDS=0`. Les avertissements Django W004, W008, W012 et W016
sont donc attendus et ne sont pas masqués. Le fichier serveur
`PRODUCTION_SANS_HTTPS.md` consigne cette situation.

Tailscale fournit un réseau chiffré entre ses membres ; cela ne constitue pas
un certificat HTTPS de l’application. Vérifier les règles d’accès du réseau
et du serveur. Une écoute sur toutes les interfaces ne démontre pas à elle
seule une accessibilité depuis Internet ; aucun audit complet du pare-feu ou
des ACL Tailscale n’a été effectué ici.

### SEC04 — Diagnostics publics : corrigés

`/api/postgrest-info/` exige un compte staff ; `/test/` est masquée en production.
Les contrôles HTTP réels reçoivent respectivement 403 et 404 sans compte.
Le login reste accessible et le proxy métier anonyme répond 401.

### SEC05 — Déconnexion par GET : corrigée

La déconnexion exige POST avec protection CSRF Django. Le formulaire a été
adapté, y compris dans l’ancien profil présent sur le serveur. Un GET reçoit
405. Les écritures PostgREST via le proxy exigent toujours un Bearer JWT ;
la session seule ne permet pas d’écrire par ce chemin.

### SEC06 — Dépendances et sauvegardes : mises à jour, qualification maintenue

L’environnement livré emploie Gunicorn 27.0.1, Django 6.1.4 et GDAL 3.10.3 sur Python 3.12
et Debian Trixie. `pip check` ne relève pas d’incohérence. L’image de sauvegarde
utilise les outils PostgreSQL 18, compatibles avec le serveur 18.6 ; l’ancien
client 15 avait produit un fichier vide.

Le planificateur écrit une archive partielle, vérifie taille et catalogue,
puis la publie par renommage. Un dump invalide n’est pas marqué réussi.
La nouvelle archive réelle a été restaurée et les essais ont été rejoués sur
cette restauration. L’ancien fichier vide est conservé avec un suffixe invalide.

`dependances_osv.json` décrit l’ancien interpréteur local ; il ne faut pas
l’attribuer à l’image mise à jour. `paquets_image_production.json` décrit les
25 distributions de l’image déployée ; `dependances_image_production_osv.json`
porte leur interrogation OSV séparée. Le résultat signale GDAL 3.10.3 ; les
24 autres distributions ne reçoivent pas d’avis dans cette interrogation. Les
entrées GDAL comportent des alias et ne doivent pas être additionnées comme
des vulnérabilités distinctes. Les détails sont dans `avis_gdal_osv_details.json`.
Cette analyse PyPI ne couvre pas Debian, toutes les bibliothèques natives,
QGIS, PostgreSQL, PostgREST, Mergin ou les autres applications du serveur.

## 4. Contrôles exécutés et limites

Les 87 contrôles API finaux couvrent login/CSRF, jetons altérés, expirés ou
malformés, rôles, activité du compte, accès anonyme, session et JWT, CRUD d’une
table d’essai, refus d’un rôle de lecture, accès staff, statistiques, export
limité, attribution d’acteur et altération volontaire d’un hash d’essai.
Les 53 tests backend passent avec PostgreSQL réel, dont les neuf essais SQL
de concurrence, rollback, historique, séquences et unicité des rôles.

Ces succès ne démontrent pas l’exhaustivité des habilitations de chaque table
métier, ni un contrôle territorial de toutes les requêtes possibles. Une
mission terrain représentative et une matrice complète des profils restent
nécessaires pour la réception métier. L’envoi SMTP réel n’a pas été effectué.

## 5. Réserves de réception et mesures complémentaires

Les mesures ci-dessous précisent les réserves R01, R02, R03, R04, R07 et R08
du registre commun du cahier de recette. Leur suivi conserve le même identifiant
dans le procès-verbal client ; les responsables et échéances sont à convenir.

| Réserve | Action et condition de clôture |
|---|---|
| Transport HTTP maintenu | Choisir le domaine, activer TLS, tester clients et proxy, puis cookies sécurisés/redirection ; définir HSTS après qualification |
| Compte SQL applicatif privilégié observé | Séparer comptes d’administration, service et migration ; qualifier les droits minimaux sur une copie avant bascule |
| Audit dans la même base | Archiver des preuves indépendantes ; vérifier les hashes anciens non vérifiables |
| Images non entièrement figées, processus root | Qualifier versions/digests et utilisateur de service avec les volumes et permissions |
| JWT dans QSettings | Protéger le profil utilisateur ; aucun chiffrement intrinsèque du stockage n’est garanti par le plugin |
| Postes mobiles et Mergin | Verrouillage, habilitations des espaces, conservation et traitement d’un terminal perdu |
| Tentatives d’authentification | Définir et éprouver limitation, alertes et supervision ; SimpleJWT seul n’en prouve pas l’existence |
| Publication partielle | Préserver les archives et réconcilier les lots réussis avant toute reprise |
| Runtime et conditionnement plugin | Qualifier QGIS 3.36, résoudre les anciens tests incompatibles QGIS 4 et compléter le paquet historique |
| Reprise et conservation | Fixer RPO/RTO et rétention ; organiser copie externe et exercices incluant médias, missions et configuration |

## 6. Secrets et rotation

Inventorier les consommateurs du secret JWT et les accès SQL, Mergin, SSH et
SMTP. Préparer le secret par un canal protégé, conserver une configuration
restaurable, recréer les services ensemble puis vérifier nouveau login, rejet
des anciennes signatures et reconnexion des clients. Ici Django et PostgREST
partagent le secret : une rotation affecte aussi les signatures et sessions
Django. Ne jamais imprimer `.env` dans un ticket ou un procès-verbal.

Les mots de passe du serveur et de la base ne figurent pas dans la livraison.
Les instantanés contenant `.env` restent privés sur le serveur et sont exclus
du contexte Docker et de l’archive documentaire.

## 7. Réponse à incident

1. Identifier l’accès, le service, la période et les données potentiellement touchées.
2. Contenir l’accès avec l’exploitation sans effacer les preuves.
3. Préserver journaux expurgés, versions, configuration privée et sauvegardes utiles.
4. Examiner comptes, rôles, sessions, missions et audit ; comparer aux copies indépendantes.
5. Corriger la cause, coordonner les rotations et restaurer un ensemble compatible.
6. Rejouer les contrôles ciblés, faire constater la reprise et suivre les réserves.

Les obligations de notification et de conservation sont définies par les
responsables selon le cadre applicable ; aucun délai réglementaire universel
n’est supposé dans ce dossier.

## 8. Décision de réception

Les corrections décrites ont été appliquées et contrôlées. La livraison est présentée à l’examen sécurité avec les réserves ci-dessus,
notamment HTTPS différé,
privilèges SQL, couverture des dépendances et parcours terrain. La décision de réception reste à formaliser par le client dans
le [dossier de livraison](DOSSIER_LIVRAISON_CLIENT_TERAKA.md). Aucune
certification ni réception sans réserve n’est prononcée.

Références : [contrôles Django](https://docs.djangoproject.com/en/6.0/topics/checks/),
[déploiement Django](https://docs.djangoproject.com/en/6.0/howto/deployment/),
[API OSV](https://google.github.io/osv.dev/post-v1-querybatch/).
