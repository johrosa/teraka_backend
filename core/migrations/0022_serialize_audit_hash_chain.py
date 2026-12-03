"""Serialize each table's audit chain before reading its predecessor hash."""

from django.db import migrations


SQL = r"""
DO $migration$
DECLARE
    definition text;
    anchor text := '    SELECT row_hash INTO p_hash FROM public.audit_log';
    guard text := E'    -- teraka_audit_chain_lock\n    PERFORM pg_advisory_xact_lock(72443, hashtext(TG_TABLE_SCHEMA || ''.'' || TG_TABLE_NAME));\n\n';
BEGIN
    SELECT pg_get_functiondef('public.audit_log_trigger()'::regprocedure) INTO definition;
    IF position('-- teraka_audit_chain_lock' IN definition) > 0 THEN
        RETURN;
    END IF;
    IF position(anchor IN definition) = 0 THEN
        RAISE EXCEPTION 'Fonction audit_log_trigger personnalisée : vérifier la lecture du hash précédent avant de poursuivre.';
    END IF;
    EXECUTE replace(definition, anchor, guard || anchor);
END;
$migration$;
"""

REVERSE_SQL = r"""
DO $migration$
DECLARE
    definition text;
    guard text := E'    -- teraka_audit_chain_lock\n    PERFORM pg_advisory_xact_lock(72443, hashtext(TG_TABLE_SCHEMA || ''.'' || TG_TABLE_NAME));\n\n';
BEGIN
    SELECT pg_get_functiondef('public.audit_log_trigger()'::regprocedure) INTO definition;
    EXECUTE replace(definition, guard, '');
END;
$migration$;
"""


class Migration(migrations.Migration):
    dependencies = [('core', '0021_repair_bosquet_history_operator_column')]
    operations = [migrations.RunSQL(SQL, reverse_sql=REVERSE_SQL)]
