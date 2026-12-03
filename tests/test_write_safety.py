"""Read-only diagnosis and concurrent PostgreSQL writes in disposable tables."""

from concurrent.futures import ThreadPoolExecutor
import ast
import os
from pathlib import Path
import runpy
import time
import unittest
from unittest.mock import Mock
from uuid import uuid4

from core.write_safety import inspect_write_safety, quote_identifier


class WriteSafetyInspectionTests(unittest.TestCase):
    def inspect(self, last_value=1, is_called=False, maximum=112, cache=1):
        cursor = Mock()
        cursor.fetchone.side_effect = [
            ('test_db', 'admin', 'read committed'),
            ('public', 'pg_infos_id_seq', 1, False, cache, True, True),
            (maximum,), (last_value, is_called), (None,),
        ]
        cursor.fetchall.side_effect = [
            [('pg_infos', False, True)], [('pg_infos', 'id', 'public.pg_infos_id_seq', True)], [],
        ]
        report = inspect_write_safety(cursor)
        self.assertTrue(all(call.args[0].lstrip().upper().startswith('SELECT')
                            for call in cursor.execute.call_args_list))
        return report

    def test_counter_behind_existing_ids_is_reported_without_advancing_it(self):
        report = self.inspect()
        self.assertEqual(report['sequences'][0]['status'], 'possible_collision')
        self.assertEqual(report['issues'][0]['code'], 'sequence_possible_collision')

    def test_empty_table_with_unused_sequence_is_valid(self):
        self.assertEqual(self.inspect(maximum=None)['issues'], [])

    def test_called_sequence_after_highest_id_is_valid(self):
        self.assertEqual(self.inspect(last_value=112, is_called=True)['issues'], [])

    def test_cached_sequence_is_not_certified_as_collision_free(self):
        self.assertEqual(self.inspect(last_value=200, is_called=True, cache=10)
                         ['sequences'][0]['status'], 'cache_requires_review')

    def test_identifiers_are_quoted(self):
        self.assertEqual(quote_identifier('odd"name'), '"odd""name"')


@unittest.skipUnless(os.environ.get('TERAKA_TEST_POSTGRES') == '1',
                     'Set TERAKA_TEST_POSTGRES=1 for isolated PostgreSQL concurrency tests.')
class ConcurrentPostgresWriteTests(unittest.TestCase):
    def migration_sql(self, filename, variable='SQL'):
        migration = Path(__file__).resolve().parents[1] / 'core' / 'migrations' / filename
        tree = ast.parse(migration.read_text(encoding='utf-8'))
        return ast.literal_eval(next(node.value for node in tree.body if isinstance(node, ast.Assign)
                                     and any(isinstance(target, ast.Name) and target.id == variable
                                             for target in node.targets)))

    def connect(self):
        import psycopg2
        connection = psycopg2.connect(**self.connection_options)
        self.addCleanup(connection.close)
        with connection.cursor() as cursor:
            cursor.execute("SET statement_timeout='8s'")
        connection.commit()
        return connection

    def setUp(self):
        from psycopg2 import sql
        cfg = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'config' / 'settings.py'))['DATABASES']['default']
        self.connection_options = dict(host=cfg['HOST'], port=cfg['PORT'], dbname=cfg['NAME'],
                                       user=cfg['USER'], password=cfg['PASSWORD'], connect_timeout=4)
        self.admin = self.connect()
        self.admin.autocommit = True
        self.schema = '_test_write_safety_' + uuid4().hex
        self.table = sql.Identifier(self.schema, 'records')
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(self.schema)))
        self.addCleanup(self.drop_schema)
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('CREATE TABLE {} (id bigserial PRIMARY KEY, business_uuid uuid UNIQUE, '
                                   "label text CHECK (label <> 'invalid'))").format(self.table))

    def drop_schema(self):
        from psycopg2 import sql
        # Only this test's generated schema may be removed.
        assert self.schema.startswith('_test_write_safety_') and len(self.schema) == len('_test_write_safety_') + 32
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(self.schema)))

    def competing_insert(self, commit_first):
        import psycopg2
        from psycopg2 import sql
        first, second = self.connect(), self.connect()
        with first.cursor() as cursor:
            cursor.execute(sql.SQL('INSERT INTO {} (id, label) VALUES (112, %s)').format(self.table), ['first'])
        with second.cursor() as cursor:
            cursor.execute(sql.SQL('SELECT id FROM {} WHERE id=112').format(self.table))
            self.assertEqual(cursor.fetchall(), [])
        second.commit()

        def insert_second():
            try:
                with second.cursor() as cursor:
                    cursor.execute(sql.SQL('INSERT INTO {} (id, label) VALUES (112, %s)').format(self.table), ['second'])
                second.commit()
                return 'inserted'
            except psycopg2.Error as exc:
                second.rollback()
                return exc.pgcode

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(insert_second)
            try:
                deadline = time.monotonic() + 4
                blocked = False
                while time.monotonic() < deadline:
                    with self.admin.cursor() as cursor:
                        cursor.execute('SELECT %s=ANY(pg_blocking_pids(%s))',
                                       [first.get_backend_pid(), second.get_backend_pid()])
                        blocked = cursor.fetchone()[0]
                    if blocked:
                        break
                    time.sleep(0.02)
                self.assertTrue(blocked, 'The second INSERT must wait for the first transaction.')
                self.assertFalse(future.done())
                first.commit() if commit_first else first.rollback()
                return future.result(timeout=6)
            finally:
                first.rollback()  # Also release the lock when an assertion fails.

    def test_uncommitted_insert_is_invisible_but_commit_causes_unique_conflict(self):
        self.assertEqual(self.competing_insert(commit_first=True), '23505')

    def test_rollback_of_first_insert_allows_waiting_insert(self):
        self.assertEqual(self.competing_insert(commit_first=False), 'inserted')

    def test_failed_transaction_restores_updates_and_inserts(self):
        import psycopg2
        from psycopg2 import sql
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('INSERT INTO {} (id, label) VALUES (112, %s)').format(self.table), ['original'])
        connection = self.connect()
        with self.assertRaises(psycopg2.errors.CheckViolation):
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL('UPDATE {} SET label=%s WHERE id=112').format(self.table), ['changed'])
                cursor.execute(sql.SQL('INSERT INTO {} (label) VALUES (%s), (%s)').format(self.table), ['valid', 'invalid'])
        connection.rollback()
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('SELECT id, label FROM {}').format(self.table))
            self.assertEqual(cursor.fetchall(), [(112, 'original')])

    def test_diagnostic_finds_explicit_id_import_without_resetting_sequence(self):
        from psycopg2 import sql
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('INSERT INTO {} (id, label) VALUES (112, %s)').format(self.table), ['imported'])
            report = inspect_write_safety(cursor, self.schema, {'records': ['id', 'business_uuid']})
        self.assertEqual(report['sequences'][0]['status'], 'possible_collision')
        self.assertEqual(report['sequences'][0]['last_value'], 1)
        self.assertFalse(report['sequences'][0]['is_called'])
        self.assertFalse(any(issue['code'] == 'missing_unique_constraint' for issue in report['issues']))

    def create_userrole_fixture(self, duplicate=False):
        from psycopg2 import sql
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('CREATE TABLE {} (id bigserial PRIMARY KEY, user_id uuid NOT NULL)').format(
                sql.Identifier(self.schema, 'core_userrole')))
            user_id = str(uuid4())
            cursor.execute(sql.SQL('INSERT INTO {} (user_id) VALUES (%s)').format(
                sql.Identifier(self.schema, 'core_userrole')), [user_id])
            if duplicate:
                cursor.execute(sql.SQL('INSERT INTO {} (user_id) VALUES (%s)').format(
                    sql.Identifier(self.schema, 'core_userrole')), [user_id])
        return user_id

    def test_userrole_repair_restores_uniqueness_without_deleting_assignments(self):
        import psycopg2
        from psycopg2 import sql
        user_id = self.create_userrole_fixture()
        connection = self.connect()
        repair = self.migration_sql('0023_restore_userrole_user_uniqueness.py').replace('public.', self.schema + '.')
        with connection.cursor() as cursor:
            cursor.execute(repair)
            cursor.execute(repair)
        connection.commit()
        with self.assertRaises(psycopg2.errors.UniqueViolation):
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL('INSERT INTO {} (user_id) VALUES (%s)').format(
                    sql.Identifier(self.schema, 'core_userrole')), [user_id])
        connection.rollback()
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(self.schema, 'core_userrole')))
            self.assertEqual(cursor.fetchone()[0], 1)

    def test_userrole_repair_refuses_existing_duplicates_without_deleting_them(self):
        import psycopg2
        from psycopg2 import sql
        self.create_userrole_fixture(duplicate=True)
        connection = self.connect()
        repair = self.migration_sql('0023_restore_userrole_user_uniqueness.py').replace('public.', self.schema + '.')
        with self.assertRaises(psycopg2.errors.RaiseException):
            with connection.cursor() as cursor:
                cursor.execute(repair)
        connection.rollback()
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(self.schema, 'core_userrole')))
            self.assertEqual(cursor.fetchone()[0], 2)

    def test_audit_hash_chain_remains_linear_with_two_concurrent_transactions(self):
        from psycopg2 import sql
        migration = Path(__file__).resolve().parents[1] / 'core' / 'migrations' / '0022_serialize_audit_hash_chain.py'
        tree = ast.parse(migration.read_text(encoding='utf-8'))
        statements = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
                      if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('CREATE TABLE {} (id bigserial PRIMARY KEY, event_time timestamptz, '
                                   'event_date date, schema_name text, table_name text, operation text, '
                                   'row_data jsonb, changed_by text, txid bigint, prev_hash text, '
                                   'row_hash text, hash_version integer, hash_time text)').format(
                                       sql.Identifier(self.schema, 'audit_log')))
            cursor.execute("SELECT pg_get_functiondef('public.audit_log_trigger()'::regprocedure)")
            definition = cursor.fetchone()[0].replace('public.audit_log', self.schema + '.audit_log')
            cursor.execute(definition)
            repair = statements['SQL'].replace('public.audit_log', self.schema + '.audit_log')
            cursor.execute(repair)
            cursor.execute(repair)  # Installation is idempotent.
            cursor.execute(sql.SQL('CREATE TRIGGER test_audit AFTER INSERT ON {} FOR EACH ROW '
                                   'EXECUTE FUNCTION {}()').format(
                                       self.table, sql.Identifier(self.schema, 'audit_log_trigger')))

        first, second = self.connect(), self.connect()
        with first.cursor() as cursor:
            cursor.execute(sql.SQL('INSERT INTO {} (label) VALUES (%s)').format(self.table), ['first'])

        def write_second():
            with second.cursor() as cursor:
                cursor.execute(sql.SQL('INSERT INTO {} (label) VALUES (%s)').format(self.table), ['second'])
            second.commit()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(write_second)
            try:
                deadline = time.monotonic() + 4
                blocked = False
                while time.monotonic() < deadline:
                    with self.admin.cursor() as cursor:
                        cursor.execute('SELECT %s=ANY(pg_blocking_pids(%s))',
                                       [first.get_backend_pid(), second.get_backend_pid()])
                        blocked = cursor.fetchone()[0]
                    if blocked:
                        break
                    time.sleep(0.02)
                self.assertTrue(blocked)
                first.commit()
                future.result(timeout=6)
            finally:
                first.rollback()
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL('SELECT prev_hash, row_hash FROM {} ORDER BY id').format(
                sql.Identifier(self.schema, 'audit_log')))
            rows = cursor.fetchall()
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][0], rows[0][1])
            cursor.execute(statements['REVERSE_SQL'].replace('public.audit_log', self.schema + '.audit_log'))
            cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', [self.schema + '.audit_log_trigger()'])
            self.assertNotIn('teraka_audit_chain_lock', cursor.fetchone()[0])


if __name__ == '__main__':
    unittest.main()
