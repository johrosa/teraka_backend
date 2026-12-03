"""Restore the OneToOne constraint lost when migration 0014 replaced user_id."""

from django.db import migrations


SQL = r"""
LOCK TABLE public.core_userrole IN SHARE ROW EXCLUSIVE MODE;
DO $migration$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.core_userrole GROUP BY user_id HAVING count(*)>1
    ) THEN
        RAISE EXCEPTION 'Plusieurs rôles sont associés au même utilisateur : corriger les doublons avant la migration. Aucune ligne supprimée automatiquement.';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_index i
        JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attname='user_id'
        WHERE i.indrelid='public.core_userrole'::regclass
          AND i.indisunique AND i.indisvalid AND i.indisready
          AND i.indpred IS NULL AND i.indexprs IS NULL
          AND i.indnkeyatts=1 AND i.indkey[0]=a.attnum
    ) THEN
        ALTER TABLE public.core_userrole
            ADD CONSTRAINT core_userrole_user_id_unique UNIQUE (user_id);
    END IF;
END;
$migration$;
"""


class Migration(migrations.Migration):
    dependencies = [('core', '0022_serialize_audit_hash_chain')]
    operations = [migrations.RunSQL(SQL, reverse_sql="""
        ALTER TABLE public.core_userrole DROP CONSTRAINT IF EXISTS core_userrole_user_id_unique;
    """)]
