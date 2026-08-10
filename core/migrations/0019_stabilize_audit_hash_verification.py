"""Stabilize audit log hash verification for new entries."""
from django.db import migrations


sql = r"""
ALTER TABLE public.audit_log
    ADD COLUMN IF NOT EXISTS event_date date,
    ADD COLUMN IF NOT EXISTS hash_version integer,
    ADD COLUMN IF NOT EXISTS hash_time text;

UPDATE public.audit_log
SET event_date = event_time::date
WHERE event_date IS NULL;

ALTER TABLE public.audit_log
    ALTER COLUMN event_date SET DEFAULT CURRENT_DATE;

COMMENT ON COLUMN public.audit_log.hash_version IS 'Hash algorithm version. Version 2 stores hash_time for deterministic verification.';
COMMENT ON COLUMN public.audit_log.hash_time IS 'Exact timestamp text used in the row_hash payload for deterministic verification.';

DROP VIEW IF EXISTS public.audit_log_view;

CREATE OR REPLACE FUNCTION public.audit_log_trigger() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    payload text;
    p_hash text;
    new_row jsonb;
    computed_hash text;
    actor text;
    jwt_claims jsonb;
    current_txid bigint;
    audit_time timestamptz;
    audit_time_text text;
BEGIN
    -- avoid recursion
    IF TG_TABLE_NAME = 'audit_log' THEN
        RETURN NULL;
    END IF;

    IF (TG_OP = 'DELETE') THEN
        new_row := to_jsonb(OLD);
    ELSE
        new_row := to_jsonb(NEW);
    END IF;

    SELECT row_hash INTO p_hash FROM public.audit_log
      WHERE schema_name = TG_TABLE_SCHEMA AND table_name = TG_TABLE_NAME
      ORDER BY id DESC LIMIT 1;

    BEGIN
        jwt_claims := nullif(current_setting('request.jwt.claims', true), '')::jsonb;
    EXCEPTION WHEN others THEN
        jwt_claims := NULL;
    END;

    actor := coalesce(
        nullif(nullif(current_setting('app.audit_user', true), ''), 'anonymous'),
        nullif(current_setting('request.jwt.claim.user_id', true), ''),
        nullif(jwt_claims ->> 'user_id', ''),
        nullif(current_setting('request.jwt.claim.sub', true), ''),
        nullif(jwt_claims ->> 'sub', ''),
        current_user
    );

    current_txid := txid_current();
    audit_time := clock_timestamp();
    audit_time_text := extract(epoch from audit_time)::text;

    payload := jsonb_build_object(
        'op', TG_OP,
        'schema', TG_TABLE_SCHEMA,
        'table', TG_TABLE_NAME,
        'data', new_row,
        'txid', current_txid,
        'actor', actor
    )::text;

    computed_hash := encode(digest(coalesce(p_hash,'') || payload || audit_time_text, 'sha256'), 'hex');

    INSERT INTO public.audit_log(
        event_time,
        event_date,
        schema_name,
        table_name,
        operation,
        row_data,
        changed_by,
        txid,
        prev_hash,
        row_hash,
        hash_version,
        hash_time
    )
    VALUES (
        audit_time,
        audit_time::date,
        TG_TABLE_SCHEMA,
        TG_TABLE_NAME,
        TG_OP,
        new_row,
        actor,
        current_txid,
        p_hash,
        computed_hash,
        2,
        audit_time_text
    );

    RETURN NULL;
END;
$$ SECURITY DEFINER;

CREATE OR REPLACE VIEW public.audit_log_view AS
SELECT
  a.id,
  a.event_date,
  a.event_time,
  a.schema_name,
  a.table_name,
  a.operation,
  a.row_data,
  a.changed_by,
  u.email AS changed_by_email,
  a.txid,
  a.prev_hash,
  a.row_hash,
  a.hash_version,
  a.hash_time
FROM public.audit_log a
LEFT JOIN public.users u ON u.uuid_user::text = a.changed_by;
"""


reverse_sql = r"""
DROP VIEW IF EXISTS public.audit_log_view;

CREATE OR REPLACE FUNCTION public.audit_log_trigger() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    payload text;
    p_hash text;
    new_row jsonb;
    computed_hash text;
    actor text;
    jwt_claims jsonb;
BEGIN
    IF TG_TABLE_NAME = 'audit_log' THEN
        RETURN NULL;
    END IF;

    IF (TG_OP = 'DELETE') THEN
        new_row := to_jsonb(OLD);
    ELSE
        new_row := to_jsonb(NEW);
    END IF;

    SELECT row_hash INTO p_hash FROM public.audit_log
      WHERE schema_name = TG_TABLE_SCHEMA AND table_name = TG_TABLE_NAME
      ORDER BY id DESC LIMIT 1;

    BEGIN
        jwt_claims := nullif(current_setting('request.jwt.claims', true), '')::jsonb;
    EXCEPTION WHEN others THEN
        jwt_claims := NULL;
    END;

    actor := coalesce(
        nullif(nullif(current_setting('app.audit_user', true), ''), 'anonymous'),
        nullif(current_setting('request.jwt.claim.user_id', true), ''),
        nullif(jwt_claims ->> 'user_id', ''),
        nullif(current_setting('request.jwt.claim.sub', true), ''),
        nullif(jwt_claims ->> 'sub', ''),
        current_user
    );

    payload := jsonb_build_object(
        'op', TG_OP,
        'schema', TG_TABLE_SCHEMA,
        'table', TG_TABLE_NAME,
        'data', new_row,
        'txid', txid_current(),
        'actor', actor
    )::text;

    computed_hash := encode(digest(coalesce(p_hash,'') || payload || now()::text, 'sha256'), 'hex');

    INSERT INTO public.audit_log(schema_name, table_name, operation, row_data, changed_by, txid, prev_hash, row_hash)
    VALUES (TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP, new_row, actor, txid_current(), p_hash, computed_hash);

    RETURN NULL;
END;
$$ SECURITY DEFINER;

CREATE OR REPLACE VIEW public.audit_log_view AS
SELECT
  a.id,
  a.event_time,
  a.schema_name,
  a.table_name,
  a.operation,
  a.row_data,
  a.changed_by,
  u.email AS changed_by_email,
  a.txid,
  a.prev_hash,
  a.row_hash
FROM public.audit_log a
LEFT JOIN public.users u ON u.uuid_user::text = a.changed_by;

ALTER TABLE public.audit_log
    DROP COLUMN IF EXISTS hash_time,
    DROP COLUMN IF EXISTS hash_version;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0018_archive_bosquet_geom_changes'),
    ]

    operations = [
        migrations.RunSQL(sql, reverse_sql),
    ]
