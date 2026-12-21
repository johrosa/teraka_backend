#!/usr/bin/env python
"""
Comptes de test du module Voucher — base de DÉVELOPPEMENT LOCALE uniquement.

Crée (ou remet à jour) un compte par rôle du circuit voucher, avec le mot de
passe de test du projet (même convention que reset_passwords.py). Rejouable.
Refuse de tourner si DATABASE_URL ne pointe pas sur localhost.

    cd teraka_backend && source .venv/bin/activate
    export DATABASE_URL=postgres://postgres:<mdp>@localhost:5432/teraka
    python scripts/creer_comptes_voucher.py
"""
import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

hote = urlparse(os.environ.get('DATABASE_URL', '')).hostname
if hote not in ('localhost', '127.0.0.1', '::1'):
    sys.exit(f'Refusé : DATABASE_URL pointe sur « {hote} ». Comptes de test réservés à une base locale.')

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

MOT_DE_PASSE_TEST = 'test123'

# email, rôle (users.role → claim role_teraka), nom, prénom
COMPTES = [
    ('voucher_mrv@teraka.local', 'MRV', 'Test', 'MRV (voucher)'),
    ('voucher_finance@teraka.local', 'FINANCE', 'Test', 'Administration (voucher)'),
    ('voucher_ci@teraka.local', 'CONTROLEUR_INTERNE', 'Test', 'Contrôle interne (voucher)'),
    ('voucher_cofondateur@teraka.local', 'COFONDATEUR', 'Test', 'Cofondateur (voucher)'),
    ('voucher_admin@teraka.local', 'ADMIN', 'Test', 'Admin (voucher)'),
]

User = get_user_model()
for email, role, nom, prenom in COMPTES:
    user, cree = User.objects.get_or_create(
        email=email,
        defaults={'nom': nom, 'prenom': prenom, 'role': role, 'genre': 'H', 'is_active': True},
    )
    user.nom, user.prenom, user.role, user.is_active = nom, prenom, role, True
    user.set_password(MOT_DE_PASSE_TEST)
    user.save()
    print(f"{'créé ' if cree else 'à jour'}  {role:<19} {email}")
