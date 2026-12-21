# Production — HTTPS différé

Décision du 7 décembre 2026 : exécuter le backend en production et différer
l’activation de HTTPS. Cette indication doit rester présente sur le serveur.

Configuration attendue : `ENV=production`, `DEBUG=False`, Gunicorn, secret JWT
robuste partagé avec PostgREST, CORS limité et contrôles d’identité actifs.
Les secrets ne doivent pas figurer dans ce document.

L’accès actuel conserve HTTP sur le réseau autorisé, notamment
`http://100.102.9.89:8081` via la passerelle et le port applicatif configuré.
`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` restent
désactivés et `SECURE_HSTS_SECONDS=0` jusqu’à la disponibilité effective de TLS.
Les avertissements Django correspondants restent donc attendus et documentés.

Cette décision ne valide pas une exposition HTTP sur Internet. Limiter l’accès
au réseau prévu et aux postes autorisés. Le chiffrement du réseau Tailscale
ne constitue pas un certificat HTTPS pour l’application.

Pour terminer la mise en sécurité du transport : choisir le domaine, activer
et vérifier TLS, adapter les clients et les origines CORS/CSRF, puis activer
redirection et cookies sécurisés. Définir HSTS seulement après validation du
domaine et des possibilités de reprise. Le fichier `HTTPS.md` décrit la
variante Caddy disponible dans le dépôt.
