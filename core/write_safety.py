"""Read-only inspection of uniqueness, sequences and concurrent transactions."""


def quote_identifier(value):
    return '"' + str(value).replace('"', '""') + '"'


def inspect_write_safety(cursor, schema='public', expected_unique_fields=None):
    report = {'database': {}, 'tables': [], 'sequences': [], 'transactions': [], 'issues': []}
    cursor.execute('SELECT current_database(), current_user, current_setting(\'transaction_isolation\')')
    database, role, isolation = cursor.fetchone()
    report['database'] = {'name': database, 'role': role, 'isolation': isolation, 'schema': schema}
    cursor.execute("""
        SELECT c.relname, c.relrowsecurity,
               EXISTS (SELECT 1 FROM pg_constraint p WHERE p.conrelid=c.oid AND p.contype='p')
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname=%s AND c.relkind IN ('r', 'p') ORDER BY c.relname
    """, [schema])
    for table, rls, primary_key in cursor.fetchall():
        report['tables'].append({'name': table, 'row_security': rls, 'primary_key': primary_key})
        if not primary_key:
            report['issues'].append({'code': 'missing_primary_key', 'table': table})

    cursor.execute("""
        SELECT c.relname, a.attname,
               pg_get_serial_sequence(format('%%I.%%I', n.nspname, c.relname), a.attname),
               EXISTS (
                   SELECT 1 FROM pg_index i WHERE i.indrelid=c.oid
                   AND i.indisunique AND i.indisvalid AND i.indisready
                   AND i.indpred IS NULL AND i.indexprs IS NULL
                   AND i.indnkeyatts=1 AND a.attnum=i.indkey[0]
               )
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
        WHERE n.nspname=%s AND c.relkind IN ('r', 'p')
        ORDER BY c.relname, a.attnum
    """, [schema])
    columns = cursor.fetchall()
    unique_columns = {(table, column) for table, column, _, unique in columns if unique}
    inspected_tables = {table['name'] for table in report['tables']}
    report['models_outside_inspected_tables'] = sorted(set(expected_unique_fields or {}) - inspected_tables)
    inspected_tables = {table['name'] for table in report['tables']}
    report['models_outside_inspected_tables'] = sorted(set(expected_unique_fields or {}) - inspected_tables)
    for table, fields in (expected_unique_fields or {}).items():
        if table not in inspected_tables:
            continue
        if table not in inspected_tables:
            continue
        for field in fields:
            if (table, field) not in unique_columns:
                report['issues'].append({'code': 'missing_unique_constraint', 'table': table, 'column': field})

    for table, column, sequence, _ in columns:
        if not sequence:
            continue
        item = {'table': table, 'column': column, 'sequence': sequence}
        # Check privileges first: a failed SELECT would abort a read-only transaction.
        cursor.execute("""
            SELECT n.nspname, c.relname, s.seqincrement, s.seqcycle, s.seqcache,
                   has_sequence_privilege(c.oid, 'SELECT'),
                   has_table_privilege(%s, 'SELECT')
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            JOIN pg_sequence s ON s.seqrelid=c.oid WHERE c.oid=%s::regclass
        """, [quote_identifier(schema) + '.' + quote_identifier(table), sequence])
        seq_schema, seq_name, increment, cycle, cache, can_read_seq, can_read_table = cursor.fetchone()
        item.update(increment=increment, cache=cache, cycle=cycle)
        if not can_read_seq or not can_read_table:
            item['status'] = 'not_checked_permissions'
        else:
            qualified_table = quote_identifier(schema) + '.' + quote_identifier(table)
            aggregate = 'MAX' if increment > 0 else 'MIN'
            cursor.execute(f'SELECT {aggregate}({quote_identifier(column)}) FROM {qualified_table}')
            extreme = cursor.fetchone()[0]
            cursor.execute(f'SELECT last_value, is_called FROM {quote_identifier(seq_schema)}.{quote_identifier(seq_name)}')
            last_value, is_called = cursor.fetchone()
            next_bound = last_value + increment if is_called else last_value
            item.update(extreme_id=extreme, last_value=last_value, is_called=is_called,
                        next_value_without_cache=next_bound)
            behind = extreme is not None and (next_bound <= extreme if increment > 0 else next_bound >= extreme)
            item['status'] = 'possible_collision' if behind or cycle else ('cache_requires_review' if cache > 1 else 'ok_at_snapshot')
        report['sequences'].append(item)
        if item['status'] != 'ok_at_snapshot':
            report['issues'].append({'code': 'sequence_' + item['status'], 'table': table, 'column': column})

    cursor.execute("""
        SELECT pid, usename, application_name, state, wait_event_type, wait_event,
               xact_start::text, pg_blocking_pids(pid)
        FROM pg_stat_activity
        WHERE datname=current_database() AND pid<>pg_backend_pid()
          AND (xact_start IS NOT NULL OR cardinality(pg_blocking_pids(pid))>0)
        ORDER BY pid
    """)
    keys = ('pid', 'role', 'application', 'state', 'wait_type', 'wait_event', 'transaction_start', 'blocking_pids')
    report['transactions'] = [dict(zip(keys, row)) for row in cursor.fetchall()]
    cursor.execute("SELECT to_regprocedure(%s)", [quote_identifier(schema) + '.audit_log_trigger()'])
    audit_function = cursor.fetchone()[0]
    if audit_function:
        cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', [audit_function])
        definition = cursor.fetchone()[0].lower()
        if 'select row_hash' in definition and 'pg_advisory_xact_lock' not in definition:
            report['issues'].append({'code': 'audit_chain_concurrency_review', 'table': 'audit_log'})
    report['limitations'] = [
        'Snapshot only: concurrent writes can change these results.',
        'Uncommitted rows from other transactions are invisible; unique indexes still check them during INSERT.',
        'Sequence caches and row security can prevent a complete sequence diagnosis; use an administrator.',
        'This command does not reserve identifiers, repair sequences, or prevent overwriting concurrent updates.',
    ]
    return report
