"""Mirror effective PostgreSQL table privileges into Django core permissions.

Row policies and column-only grants cannot be represented by Django's model
permissions. In particular, UPDATE(status_validation) is not a model-wide change.
"""
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from core.models_rbac import DEFAULT_POSTGRES_ROLE_CODES, Role


PRIVILEGES = {'view': 'SELECT', 'add': 'INSERT', 'change': 'UPDATE', 'delete': 'DELETE'}


class Command(BaseCommand):
    help = 'Mirror effective PostgreSQL privileges into Django core group permissions'

    def add_arguments(self, parser):
        parser.add_argument('--create', action='store_true', help='Apply permission changes')
        parser.add_argument('--full', action='store_true', help='Create missing groups and apply permissions')
        parser.add_argument('--dry-run', action='store_true', help='Preview without writing')

    def handle(self, *args, **options):
        matrix = self._build_permission_matrix()
        apply = (options['create'] or options['full']) and not options['dry_run']
        self.stdout.write('Effective PostgreSQL privileges → Django permissions')
        self.stdout.write('Column-only grants and row policies are not model-wide permissions.')
        with transaction.atomic():
            for code, expected in matrix.items():
                group = Group.objects.filter(name=code).first()
                if group is None:
                    self.stdout.write(f'{code}: missing Django group')
                    if apply and options['full']:
                        group = Group.objects.create(name=code)
                    else:
                        continue
                current = set(group.permissions.filter(content_type__app_label='core'))
                expected = set(expected)
                self.stdout.write(f'{code}: +{len(expected - current)} / -{len(current - expected)}')
                if apply:
                    group.permissions.remove(*(current - expected))
                    group.permissions.add(*(expected - current))
        self.stdout.write('Applied.' if apply else 'Preview only; use --full to apply and create missing groups.')

    def _build_permission_matrix(self):
        roles = sorted(set(DEFAULT_POSTGRES_ROLE_CODES) | set(Role.objects.values_list('code', flat=True)))
        permissions = {
            (p.content_type.model, p.codename): p
            for p in Permission.objects.filter(content_type__app_label='core').select_related('content_type')
        }
        matrix = {}
        with connection.cursor() as cursor:
            cursor.execute('SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)', [roles])
            existing = {r[0] for r in cursor.fetchall()}
            missing = set(roles) - existing
            if missing:
                raise CommandError('Missing PostgreSQL roles: ' + ', '.join(sorted(missing)) + '. Import the RBAC matrix first.')
            # Read everything before changing groups: errors must not cause partial sync.
            for code in roles:
                matrix[code] = []
                for model in apps.get_app_config('core').get_models():
                    table = model._meta.db_table
                    cursor.execute('SELECT to_regclass(%s)', [table])
                    relation = cursor.fetchone()[0]
                    if relation is None:
                        continue
                    cursor.execute('SELECT has_schema_privilege(%s, n.nspname, %s) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.oid=to_regclass(%s)', [code, 'USAGE', table])
                    if not cursor.fetchone()[0]:
                        continue
                    for action, privilege in PRIVILEGES.items():
                        cursor.execute('SELECT has_table_privilege(%s, to_regclass(%s), %s)', [code, table, privilege])
                        if cursor.fetchone()[0]:
                            perm = permissions.get((model._meta.model_name, f'{action}_{model._meta.model_name}'))
                            if perm is not None:
                                matrix[code].append(perm)
        return matrix
