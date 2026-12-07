# Activer HTTPS

Le fichier `docker-compose.https.yml` remplace le proxy Nginx par Caddy pour obtenir et renouveler automatiquement un certificat public et rediriger HTTP vers HTTPS. La configuration HTTP existante reste utilisable seule.

Prérequis : un domaine dont les enregistrements A/AAAA pointent vers ce serveur, les ports TCP 80 et 443 accessibles et libres, Docker Compose >= 2.24.4. Ne pas conserver un enregistrement AAAA pointant vers un autre serveur.

Dans `.env`, renseigner le domaine réel sans protocole, chemin ni port :

```dotenv
HTTPS_DOMAIN=api.votredomaine.com
```

Si un frontend utilise une autre origine, renseigner également son URL HTTPS dans `CORS_ALLOWED_ORIGINS`.

```bash
docker compose -f docker-compose.prod.yml -f docker-compose.https.yml config --quiet
docker compose -f docker-compose.prod.yml -f docker-compose.https.yml up -d --build
docker compose -f docker-compose.prod.yml -f docker-compose.https.yml logs --tail 100 gateway
curl -I http://api.votredomaine.com/admin/
curl -I https://api.votredomaine.com/admin/
```

HTTP doit rediriger vers HTTPS. L'URL HTTPS de l'administration peut répondre par une redirection vers la page de connexion. Ne pas utiliser `curl -k` pour vérifier le certificat.

Utiliser les deux arguments `-f` pour les futures commandes `up` afin de conserver HTTPS. Les certificats sont persistés dans le volume `caddy_data` ; ne pas le supprimer avec `down -v`.

Django utilise `https_settings`, les cookies sécurisés et l'en-tête HTTPS fourni par Caddy. Le port Django direct est limité à `127.0.0.1`. PostgREST reste interne ou accessible sur la boucle locale ; utiliser `/api/data/` sur le domaine HTTPS pour les clients distants.

L'obtention effective du certificat doit être vérifiée dans les logs du serveur après le démarrage. Un autre proxy utilisant déjà les ports 80/443 doit être configuré avant ce déploiement.
