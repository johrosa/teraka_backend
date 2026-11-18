#!/usr/bin/env python3
"""Apply the existing admin RBAC importer from an authorized server shell.

Validate only: python apply_rbac_matrix.py
Apply SQL grants and synchronize Django: python apply_rbac_matrix.py --apply
"""
import argparse
import os
from pathlib import Path
import sys

import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('matrix', nargs='?', default='rbac_matrix2.csv')
    parser.add_argument('--check-db', action='store_true', help='Check all referenced relations without changing permissions')
    parser.add_argument('--apply', action='store_true', help='Apply PostgreSQL grants and Django group permissions')
    args = parser.parse_args()
    path = Path(args.matrix)
    frame = pd.read_csv(path, skiprows=8, sep='\t', encoding='cp1252', keep_default_na=False)
    expected = ['Table', 'Expansion_L1', 'Expansion_L2', 'MRV_L1', 'MRV_L2', 'MRV_L3', 'Admin_L1', 'Admin_L2']
    if list(frame.columns) != expected or frame.empty:
        raise ValueError('Unexpected matrix columns or empty matrix')
    if frame['Table'].duplicated().any() or frame['Table'].str.strip().eq('').any():
        raise ValueError('Duplicate or empty table name')
    allowed = set('CRUDV')
    for value in frame.iloc[:, 1:].to_numpy().ravel():
        if value != '-' and (not value or not set(value) <= allowed):
            raise ValueError(f'Invalid permission: {value!r}')
    print(f'Matrix validated: {len(frame)} tables, {len(expected) - 1} roles.')
    if not (args.apply or args.check_db):
        print('No database changes. Use --apply to import and synchronize.')
        return

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    django.setup()
    from django.contrib.messages import ERROR, get_messages
    from django.contrib.messages.storage.fallback import FallbackStorage
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.core.management import call_command
    from django.db import connection, transaction
    from django.test import RequestFactory
    from core.admin import RBACImportView

    missing = []
    with connection.cursor() as cursor:
        for table in frame['Table']:
            name = table.strip().removeprefix('public.')
            cursor.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname=%s AND c.relkind IN ('r','p','v','m','f')", [name])
            if not cursor.fetchone():
                missing.append(table)
    if missing:
        raise ValueError('Relations missing in public: ' + ', '.join(missing))
    print('All matrix relations exist in public.')
    if not args.apply:
        return

    request = RequestFactory().post('/admin/rbac/import/', {
        'csv_file': SimpleUploadedFile(path.name, path.read_bytes(), content_type='text/csv'),
    })
    request.session = {}
    request._messages = FallbackStorage(request)
    # This is a local administration CLI, not an HTTP endpoint. Reuse the
    # importer implementation; browser authentication/CSRF remain unchanged.
    with transaction.atomic():
        response = RBACImportView().post(request)
        messages = list(get_messages(request))
        errors = [str(message) for message in messages if message.level >= ERROR]
        if errors or response.status_code != 302:
            raise RuntimeError('; '.join(errors) or f'Import failed: HTTP {response.status_code}')
        call_command('sync_rbac_permissions', full=True)
    print('RBAC matrix and Django group permissions applied successfully.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Import failed: {exc}', file=sys.stderr)
        sys.exit(1)
