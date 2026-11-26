"""History trigger diagnosis and isolated PostgreSQL/PostGIS repair regression."""

import ast
from io import StringIO
import json
import os
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, MagicMock
from uuid import uuid4

from core.bosquet_history import inspect_bosquet_history


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / 'core' / 'migrations' / '0021_repair_bosquet_history_operator_column.py'
TREE = ast.parse(MIGRATION.read_text(encoding='utf-8'))
REPAIR_SQL = ast.literal_eval(next(node.value for node in TREE.body
                                  if isinstance(node, ast.Assign) and any(
                                      isinstance(target, ast.Name) and target.id == 'SQL' for target in node.targets)))


class HistoryInspectionTests(unittest.TestCase):
    def inspect(self, function_body, function='public.archive_bosquet_gps_geom_change'):
        cursor = Mock()
        cursor.fetchall.side_effect = [
            [('bosquet_gps', 'operateur_id'), ('bosquet_geom_historique', 'uuid_operateur')],
            [('bosquet_gps', 'history_trigger', 'O', function, 'CREATE TRIGGER history_trigger', function_body)],
        ]
        report = inspect_bosquet_history(cursor)
        self.assertTrue(all(call.args[0].lstrip().startswith('SELECT') for call in cursor.execute.call_args_list))
        return report

    def test_current_function_and_source_operator_field_are_valid(self):
        report = self.inspect('INSERT INTO public.bosquet_geom_historique (uuid_operateur) VALUES (OLD.operateur_id);')
        self.assertEqual(report['issues'], [])

    def test_obsolete_target_column_is_reported_with_trigger_and_function(self):
        report = self.inspect('INSERT INTO "public"."bosquet_geom_historique" (geom, "operateur_id") VALUES (OLD.geom, OLD.operateur_id);')
        self.assertEqual(len(report['issues']), 1)
        self.assertIn('history_trigger', report['issues'][0])
        self.assertIn('public.archive_bosquet_gps_geom_change', report['issues'][0])

    def test_another_legacy_function_is_identified(self):
        report = self.inspect('INSERT INTO bosquet_geom_historique (operateur_id) VALUES (OLD.operateur_id);',
                              'public.custom_history')
        self.assertTrue(any('custom_history' in issue for issue in report['issues']))

    def test_missing_tables_and_archiving_trigger_are_reported(self):
        cursor = Mock()
        cursor.fetchall.side_effect = [[], []]
        report = inspect_bosquet_history(cursor)
        self.assertEqual(len(report['issues']), 3)

    def test_diagnostic_command_outputs_report_without_credentials(self):
        source = ROOT / 'core' / 'management' / 'commands' / 'diagnose_bosquet_history.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        command = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Command')
        command.bases = []
        report = {'columns': {}, 'triggers': [], 'issues': []}
        connection = MagicMock()
        connection.settings_dict = {'NAME': 'test_database', 'PASSWORD': 'private-password'}
        inspect = Mock(return_value=report)
        namespace = {'connections': {'default': connection}, 'inspect_bosquet_history': inspect, 'json': json}
        exec(compile(ast.Module(body=[command], type_ignores=[]), str(source), 'exec'), namespace)
        instance = namespace['Command']()
        instance.stdout = StringIO()
        instance.style = SimpleNamespace(WARNING=lambda value: value, SUCCESS=lambda value: value)
        instance.handle(database='default', as_json=True)
        self.assertEqual(json.loads(instance.stdout.getvalue()), report)
        self.assertNotIn('private-password', instance.stdout.getvalue())


@unittest.skipUnless(os.environ.get('TERAKA_TEST_POSTGRES') == '1',
                     'Set TERAKA_TEST_POSTGRES=1 to run tests in a rolled-back isolated PostGIS schema.')
class HistoryRepairPostgresTests(unittest.TestCase):
    def setUp(self):
        import psycopg2
        from psycopg2 import sql
        database = runpy.run_path(str(ROOT / 'config' / 'settings.py'))['DATABASES']['default']
        self.connection = psycopg2.connect(
            host=database['HOST'], port=database['PORT'], dbname=database['NAME'],
            user=database['USER'], password=database['PASSWORD'], connect_timeout=5,
        )
        self.addCleanup(self.connection.close)
        self.addCleanup(self.connection.rollback)
        self.cursor = self.connection.cursor()
        self.addCleanup(self.cursor.close)
        self.schema = '_test_bosquet_history_' + uuid4().hex
        self.cursor.execute("SET LOCAL statement_timeout = '10s'")
        self.cursor.execute("SET LOCAL lock_timeout = '3s'")
        self.cursor.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(self.schema)))
        self.cursor.execute(sql.SQL('SET LOCAL search_path TO {}, public').format(sql.Identifier(self.schema)))
        self.repair_sql = REPAIR_SQL.replace('public.', self.schema + '.').replace("'public'", "'" + self.schema + "'")
        self.cursor.execute("""
            CREATE TABLE bosquet_gps (
                uuid_bosquet_gps uuid PRIMARY KEY, geom geometry(Polygon, 32738),
                uuid_operateur uuid NOT NULL, uuid_verificateur uuid NOT NULL,
                area_ha double precision, operateur_id uuid
            );
            CREATE TABLE bosquet_geom_historique (
                uuid_bosquet_geom_historique uuid PRIMARY KEY,
                geom geometry(Polygon, 32738) NOT NULL,
                uuid_bosquet_gps uuid REFERENCES bosquet_gps(uuid_bosquet_gps),
                uuid_operateur uuid NOT NULL, uuid_verificateur uuid NOT NULL,
                area_ha double precision, date timestamp, source text
            );
            CREATE TABLE audit_probe (changes integer);
            INSERT INTO audit_probe VALUES (0);
            CREATE FUNCTION audit_probe_trigger() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN UPDATE audit_probe SET changes = changes + 1; RETURN NULL; END; $$;
            CREATE TRIGGER audit_bosquet_gps AFTER UPDATE ON bosquet_gps
            FOR EACH ROW EXECUTE FUNCTION audit_probe_trigger();
            INSERT INTO bosquet_gps VALUES (
                '00000000-0000-0000-0000-000000000001',
                ST_GeomFromText('POLYGON((500000 8000000,500010 8000000,500010 8000010,500000 8000000))', 32738),
                '00000000-0000-0000-0000-000000000002',
                '00000000-0000-0000-0000-000000000003', 1.25, NULL
            );
        """)
        # Simulate a deployed function whose old body targets the missing column.
        self.broken_sql = self.repair_sql.replace('            uuid_operateur,', '            operateur_id,', 1)
        self.cursor.execute(self.broken_sql)

    def test_repair_resolves_42703_and_archives_old_values_without_removing_audit(self):
        import psycopg2
        self.cursor.execute('SAVEPOINT broken_update')
        with self.assertRaises(psycopg2.errors.UndefinedColumn):
            self.cursor.execute('UPDATE bosquet_gps SET geom = ST_Translate(geom, 1, 0)')
        self.cursor.execute('ROLLBACK TO SAVEPOINT broken_update')
        self.cursor.execute(self.repair_sql)
        self.cursor.execute(self.repair_sql)  # Reapplying must not duplicate archiving.
        self.cursor.execute('SELECT ST_AsEWKT(geom) FROM bosquet_gps')
        old_geometry = self.cursor.fetchone()[0]
        self.cursor.execute('UPDATE bosquet_gps SET area_ha = 1.5')
        self.cursor.execute('UPDATE bosquet_gps SET geom = geom')
        self.cursor.execute('SELECT count(*) FROM bosquet_geom_historique')
        self.assertEqual(self.cursor.fetchone()[0], 0)
        self.cursor.execute('UPDATE bosquet_gps SET geom = ST_Translate(geom, 1, 0)')
        self.cursor.execute('SELECT ST_AsEWKT(geom), uuid_operateur::text, uuid_verificateur::text, area_ha, source FROM bosquet_geom_historique')
        self.assertEqual(self.cursor.fetchall(), [(
            old_geometry, '00000000-0000-0000-0000-000000000002',
            '00000000-0000-0000-0000-000000000003', 1.5, 'server_geom_trigger',
        )])
        self.cursor.execute('SELECT changes FROM audit_probe')
        self.assertEqual(self.cursor.fetchone()[0], 3)

    def test_unknown_legacy_trigger_stops_repair_without_disabling_it(self):
        import psycopg2
        self.cursor.execute("""
            CREATE FUNCTION custom_history() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                INSERT INTO bosquet_geom_historique (operateur_id) VALUES (OLD.operateur_id);
                RETURN NEW;
            END; $$;
            CREATE TRIGGER custom_history_trigger BEFORE UPDATE OF geom ON bosquet_gps
            FOR EACH ROW EXECUTE FUNCTION custom_history();
        """)
        self.cursor.execute('SAVEPOINT unknown_trigger')
        with self.assertRaisesRegex(psycopg2.errors.RaiseException, 'custom_history_trigger'):
            self.cursor.execute(self.repair_sql)
        self.cursor.execute('ROLLBACK TO SAVEPOINT unknown_trigger')
        self.cursor.execute("SELECT tgenabled FROM pg_trigger WHERE tgrelid = 'bosquet_gps'::regclass AND tgname = 'custom_history_trigger'")
        self.assertEqual(self.cursor.fetchone()[0], 'O')


if __name__ == '__main__':
    unittest.main()
