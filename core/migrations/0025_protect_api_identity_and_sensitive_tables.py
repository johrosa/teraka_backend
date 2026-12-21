"""Protect account/audit tables and revalidate JWT identity inside PostgREST."""
from django.db import migrations

SQL = r"""
DO $hardening$
DECLARE relation record;
BEGIN
    FOR relation IN
        SELECT c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m')
          AND (c.relname = 'users' OR c.relname LIKE 'auth\_%' ESCAPE '\'
               OR c.relname LIKE 'django\_%' ESCAPE '\'
               OR c.relname IN ('audit_log','audit_log_view','core_userrole','core_role','core_fieldmapping'))
    LOOP
        EXECUTE format('REVOKE SELECT ON TABLE public.%I FROM web_anon, PUBLIC', relation.relname);
    END LOOP;
END;
$hardening$;

-- New tables require an explicit publication decision instead of implicit access.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT ON TABLES FROM web_anon;

CREATE OR REPLACE FUNCTION public.enforce_api_identity() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $identity$
DECLARE
    claims jsonb := coalesce(nullif(current_setting('request.jwt.claims', true), '')::jsonb, '{}'::jsonb);
    actor uuid;
    account_active boolean;
    expected_role text;
BEGIN
    -- Anonymous reference reads remain controlled by explicit SQL grants.
    IF claims->>'role' IS NULL OR claims->>'role' = 'web_anon' THEN
        RETURN;
    END IF;
    BEGIN
        actor := (claims->>'user_id')::uuid;
    EXCEPTION WHEN invalid_text_representation THEN
        RAISE SQLSTATE 'PT401' USING MESSAGE = 'Invalid application identity.';
    END;
    SELECT u.is_active,
           coalesce(r.code, CASE WHEN u.is_superuser THEN 'ADMIN' ELSE 'Expansion_L1' END)
      INTO account_active, expected_role
      FROM public.users u
      LEFT JOIN public.core_userrole ur ON ur.user_id=u.uuid_user
      LEFT JOIN public.core_role r ON r.id=ur.role_id
      WHERE u.uuid_user=actor;
    IF account_active IS DISTINCT FROM true OR expected_role IS DISTINCT FROM claims->>'role' THEN
        RAISE SQLSTATE 'PT401' USING MESSAGE = 'Account or role changed. Sign in again.';
    END IF;
END;
$identity$;

NOTIFY pgrst, 'reload schema';
"""


class Migration(migrations.Migration):
    dependencies = [('core', '0024_add_voucher_roles')]
    # Revoked sensitive access must not be silently reopened by a rollback.
    operations = [migrations.RunSQL(SQL)]
