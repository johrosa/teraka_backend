"""Read-only inspection of the database objects used for bosquet geometry history."""

import re


LEGACY_INSERT = re.compile(
    r'insert\s+into\s+(?:"?public"?\.)?"?bosquet_geom_historique"?\s*'
    r'\([^)]*\boperateur_id\b', re.IGNORECASE,
)


def inspect_bosquet_history(cursor):
    cursor.execute("""
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name IN ('bosquet_gps', 'bosquet_geom_historique')
        ORDER BY table_name, ordinal_position
    """)
    columns = {}
    for table, column in cursor.fetchall():
        columns.setdefault(table, []).append(column)

    cursor.execute("""
        SELECT c.relname, t.tgname, t.tgenabled,
               pn.nspname || '.' || p.proname,
               pg_get_triggerdef(t.oid), pg_get_functiondef(p.oid)
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_proc p ON p.oid = t.tgfoid
        JOIN pg_namespace pn ON pn.oid = p.pronamespace
        WHERE n.nspname = 'public'
          AND c.relname IN ('bosquet_gps', 'bosquet_geom_historique')
          AND NOT t.tgisinternal
        ORDER BY c.relname, t.tgname
    """)
    triggers = [dict(zip(
        ('table', 'name', 'enabled', 'function', 'definition', 'function_definition'), row,
    )) for row in cursor.fetchall()]
    issues = []
    history_columns = columns.get('bosquet_geom_historique', [])
    for table in ('bosquet_gps', 'bosquet_geom_historique'):
        if table not in columns:
            issues.append(f'Table public.{table} absente ou non visible par cet utilisateur.')
    if history_columns and 'uuid_operateur' not in history_columns:
        issues.append('La colonne bosquet_geom_historique.uuid_operateur est absente.')
    if 'operateur_id' not in history_columns:
        for trigger in triggers:
            if LEGACY_INSERT.search(trigger['function_definition']):
                issues.append(
                    f"{trigger['name']} appelle {trigger['function']} qui insère operateur_id "
                    'dans bosquet_geom_historique, où cette colonne est absente.'
                )
    if not any(trigger['table'] == 'bosquet_gps' and
               trigger['function'] == 'public.archive_bosquet_gps_geom_change' for trigger in triggers):
        issues.append("Le déclencheur d'archivage géré par les migrations n'est pas installé sur bosquet_gps.")
    return {'columns': columns, 'triggers': triggers, 'issues': issues}
