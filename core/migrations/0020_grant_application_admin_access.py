"""Allow application administrators to use PostgREST without the DB owner role.

Matches the ADMIN grants already applied by the RBAC matrix importer.
"""

from django.db import migrations


SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ADMIN') THEN
        CREATE ROLE "ADMIN" NOLOGIN;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticator') THEN
        GRANT "ADMIN" TO authenticator;
    END IF;
END;
$$;

GRANT USAGE ON SCHEMA public TO "ADMIN";
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO "ADMIN";
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO "ADMIN";
NOTIFY pgrst, 'reload schema';
"""


class Migration(migrations.Migration):
    dependencies = [('core', '0019_stabilize_audit_hash_verification')]
    operations = [migrations.RunSQL(SQL, reverse_sql=migrations.RunSQL.noop)]
