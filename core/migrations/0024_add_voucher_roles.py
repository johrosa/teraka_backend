"""Rôles du module Voucher (api-expansion) : CONTROLEUR_INTERNE et COFONDATEUR.

Les valeurs sont ajoutées à l'enum public."Role" par la migration Prisma
20261214000000_voucher_module d'api-teraka (à appliquer avant). Ici, on crée
les rôles RBAC correspondants (core_role) pour PostgREST : lecture seule,
hérités de MRV_L1 lors de l'import de la matrice RBAC.
"""

from django.db import migrations


VOUCHER_ROLES = [
    ('CONTROLEUR_INTERNE', 'Enum users.role CONTROLEUR_INTERNE - inherits from MRV_L1', 1),
    ('COFONDATEUR', 'Enum users.role COFONDATEUR - inherits from MRV_L1', 1),
]


def add_voucher_roles(apps, schema_editor):
    Role = apps.get_model('core', 'Role')
    for code, description, level in VOUCHER_ROLES:
        Role.objects.update_or_create(
            code=code,
            defaults={'description': description, 'level': level},
        )


def remove_voucher_roles(apps, schema_editor):
    Role = apps.get_model('core', 'Role')
    Role.objects.filter(
        code__in=[code for code, _, _ in VOUCHER_ROLES],
        user_roles__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0023_restore_userrole_user_uniqueness'),
    ]

    operations = [
        migrations.RunPython(add_voucher_roles, reverse_code=remove_voucher_roles),
    ]
