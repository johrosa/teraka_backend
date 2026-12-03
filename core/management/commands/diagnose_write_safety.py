"""Inspect every table without changing data or consuming sequence values."""

import json

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import connections, transaction

from core.write_safety import inspect_write_safety


class Command(BaseCommand):
    help = "Vérifier contraintes uniques, séquences et transactions ouvertes, sans écriture."

    def add_arguments(self, parser):
        parser.add_argument('--database', default='default')
        parser.add_argument('--schema', default='public')
        parser.add_argument('--json', action='store_true', dest='as_json')

    def handle(self, *args, **options):
        alias = options['database']
        connection = connections[alias]
        expected = {}
        for model in apps.get_models():
            expected.setdefault(model._meta.db_table, set()).update(
                field.column for field in model._meta.fields if field.unique
            )
        with transaction.atomic(using=alias):
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION READ ONLY')
                cursor.execute("SET LOCAL statement_timeout = '15s'")
                cursor.execute("SET LOCAL lock_timeout = '2s'")
                report = inspect_write_safety(cursor, options['schema'], expected)
        if options.get('as_json'):
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
            return
        self.stdout.write(f"Base : {report['database']['name']} / rôle : {report['database']['role']}")
        self.stdout.write(f"{len(report['tables'])} tables, {len(report['sequences'])} séquences inspectées.")
        for issue in report['issues']:
            self.stdout.write(self.style.WARNING(json.dumps(issue, ensure_ascii=False)))
        self.stdout.write(f"{len(report['transactions'])} transaction(s) ouverte(s) dans d'autres connexions.")
        for limitation in report['limitations']:
            self.stdout.write(limitation)
