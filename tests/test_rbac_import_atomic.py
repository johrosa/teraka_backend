"""The actual RBAC SQL block must commit or roll back as one transaction."""

import ast
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock
import pandas as pd


class RbacAtomicImportTests(unittest.TestCase):
    def execute_import_block(self, fail=False):
        source = Path(__file__).resolve().parents[1] / 'core' / 'admin.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        view = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'RBACImportView')
        post = next(node for node in view.body if isinstance(node, ast.FunctionDef) and node.name == 'post')
        block = next(node for node in ast.walk(post) if isinstance(node, ast.With)
                     and any(isinstance(item.context_expr, ast.Call)
                             and isinstance(item.context_expr.func, ast.Attribute)
                             and item.context_expr.func.attr == 'atomic' for item in node.items))
        events = []

        @contextmanager
        def atomic():
            events.append('begin')
            try:
                yield
            except Exception:
                events.append('rollback')
                raise
            else:
                events.append('commit')

        cursor = MagicMock()
        cursor.fetchone.return_value = (1,)

        def execute(sql, params=None):
            events.append(sql)
            cursor.fetchone.return_value = ('test_table',) if 'SELECT c.relname' in sql else (1,)
            if fail and sql.startswith('GRANT INSERT'):
                raise RuntimeError('simulated permission failure')

        cursor.execute.side_effect = execute
        connection = MagicMock()
        connection.settings_dict = {'USER': 'authenticator'}
        connection.ops.quote_name = lambda value: '"' + value.replace('"', '""') + '"'
        connection.cursor.return_value.__enter__.return_value = cursor
        namespace = dict(connection=connection, transaction=SimpleNamespace(atomic=atomic),
                         os=SimpleNamespace(environ={}),
                         roles=['Writer'], matrix_roles=['Writer'], USER_ROLE_PERMISSION_ALIASES={},
                         ADMIN_ALL_ACCESS_ROLES=set(),
                         df=pd.DataFrame([{'Table': 'test_table', 'Writer': 'C'}]))
        try:
            exec(compile(ast.Module(body=[block], type_ignores=[]), str(source), 'exec'), namespace)
        except RuntimeError:
            if not fail:
                raise
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()
        return events

    def test_success_commits_after_all_permission_changes(self):
        events = self.execute_import_block()
        self.assertEqual(events[0], 'begin')
        lock = events.index('SELECT pg_advisory_xact_lock(72442, 1)')
        self.assertLess(lock, next(i for i, event in enumerate(events) if event.startswith('REVOKE')))
        self.assertEqual(events[-1], 'commit')

    def test_error_after_revoke_rolls_back_instead_of_leaving_partial_permissions(self):
        events = self.execute_import_block(fail=True)
        self.assertTrue(any(event.startswith('REVOKE') for event in events))
        self.assertEqual(events[-1], 'rollback')
        self.assertNotIn('commit', events)
