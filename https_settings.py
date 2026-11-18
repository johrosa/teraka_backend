"""Production settings for the Caddy HTTPS gateway only."""
import os
import re

from config.settings import *  # noqa: F403,F401
from django.core.exceptions import ImproperlyConfigured

_domain = os.environ.get('HTTPS_DOMAIN', '').strip()
if not re.fullmatch(r'(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}', _domain):
    raise ImproperlyConfigured('HTTPS_DOMAIN must be a DNS hostname without scheme, path or port.')

DEBUG = False
ALLOWED_HOSTS = [_domain, 'localhost', '127.0.0.1']
CSRF_TRUSTED_ORIGINS = [f'https://{_domain}']
# Caddy overwrites this header; the direct backend port is bound to localhost.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = [
    origin.strip() for origin in os.environ.get('CORS_ALLOWED_ORIGINS', '').split(',')
    if origin.strip()
]
