"""Database-free regression tests for SQL privilege → Django permission sync."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from core.management.commands.sync_rbac_permissions import Command


class PermissionSyncTests(TestCase):
    def build(self, privilege='SELECT', schema=True, existing=True, relation=True):
        module = 'core.management.commands.sync_rbac_permissions'
        model = SimpleNamespace(_meta=SimpleNamespace(db_table='users', model_name='users'))
        perms = [SimpleNamespace(content_type=SimpleNamespace(model='users'), codename=f'{a}_users')
                 for a in ['view', 'add', 'change', 'delete']]
        cursor = MagicMock()
        def execute(sql, args):
            if 'to_regclass' in sql and sql.startswith('SELECT to_regclass'):
                cursor.fetchone.return_value = ['users' if relation else None]
            elif 'has_schema_privilege' in sql:
                cursor.fetchone.return_value = [schema]
            elif 'has_table_privilege' in sql:
                cursor.fetchone.return_value = [args[-1] == privilege]
        cursor.execute.side_effect = execute
        cursor.fetchall.return_value = [('MRV',)] if existing else []
        db = MagicMock()
        db.cursor.return_value.__enter__.return_value = cursor
        with patch(module + '.connection', db), patch(module + '.DEFAULT_POSTGRES_ROLE_CODES', ['MRV']), patch(module + '.Role') as roles, patch(module + '.Permission') as permissions, patch(module + '.apps') as apps:
            roles.objects.values_list.return_value = ['MRV']
            permissions.objects.filter.return_value.select_related.return_value = perms
            apps.get_app_config.return_value.get_models.return_value = [model]
            return Command()._build_permission_matrix()

    def test_inherited_select_maps_to_view(self):
        self.assertEqual([p.codename for p in self.build()['MRV']], ['view_users'])

    def test_insert_maps_to_add_instead_of_fixed_role_matrix(self):
        self.assertEqual([p.codename for p in self.build('INSERT')['MRV']], ['add_users'])

    def test_column_only_update_is_not_model_change(self):
        self.assertEqual(self.build('COLUMN_UPDATE')['MRV'], [])

    def test_missing_schema_usage_does_not_grant_django_permission(self):
        self.assertEqual(self.build(schema=False)['MRV'], [])

    def test_missing_relation_is_skipped(self):
        self.assertEqual(self.build(relation=False)['MRV'], [])

    def test_missing_role_aborts_sync(self):
        with self.assertRaises(CommandError):
            self.build(existing=False)
