"""Inspect history triggers without writing any application data."""

import json

from django.core.management.base import BaseCommand
from django.db import connections

from core.bosquet_history import inspect_bosquet_history


class Command(BaseCommand):
    help = "Diagnostiquer les colonnes et déclencheurs d'historisation des bosquets, sans écriture."

    def add_arguments(self, parser):
        parser.add_argument('--database', default='default')
        parser.add_argument('--json', action='store_true', dest='as_json')

    def handle(self, *args, **options):
        connection = connections[options['database']]
        with connection.cursor() as cursor:
            report = inspect_bosquet_history(cursor)
        if options.get('as_json'):
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
            return
        self.stdout.write(f"Base inspectée : {connection.settings_dict['NAME']}")
        for table, columns in report['columns'].items():
            self.stdout.write(f"{table} : {', '.join(columns)}")
        for trigger in report['triggers']:
            self.stdout.write(f"\n{trigger['table']} / {trigger['name']} [{trigger['enabled']}]")
            self.stdout.write(trigger['definition'])
            self.stdout.write(trigger['function_definition'])
        for issue in report['issues']:
            self.stdout.write(self.style.WARNING(issue))
        if not report['issues']:
            self.stdout.write(self.style.SUCCESS('Aucune incohérence détectée dans les déclencheurs inspectés.'))
