"""Restore the managed history trigger on databases with an obsolete function body.

Migration 0018 already uses uuid_operateur. An existing deployment may have
another body for that function even when 0018 is recorded as applied. Unknown
legacy functions are reported, never disabled or overwritten automatically.
"""

from django.db import migrations


SQL = r"""
DO $check_legacy$
DECLARE
    conflicting_triggers text;
BEGIN
    SELECT string_agg(format('%I (%I.%I)', t.tgname, pn.nspname, p.proname), ', ')
    INTO conflicting_triggers
    FROM pg_trigger t
    JOIN pg_class c ON c.oid = t.tgrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_proc p ON p.oid = t.tgfoid
    JOIN pg_namespace pn ON pn.oid = p.pronamespace
    WHERE n.nspname = 'public'
      AND c.relname IN ('bosquet_gps', 'bosquet_geom_historique')
      AND NOT t.tgisinternal
      AND t.tgenabled <> 'D'
      AND NOT (pn.nspname = 'public' AND p.proname = 'archive_bosquet_gps_geom_change')
      AND p.prosrc ~* 'insert[[:space:]]+into[[:space:]]+("?public"?[.])?"?bosquet_geom_historique"?[[:space:]]*\([^)]*\moperateur_id\M';

    IF conflicting_triggers IS NOT NULL THEN
        RAISE EXCEPTION 'Autre déclencheur historique obsolète : %. Exécuter diagnose_bosquet_history et corriger cette fonction avant de relancer la migration.', conflicting_triggers;
    END IF;
END;
$check_legacy$;

CREATE OR REPLACE FUNCTION public.archive_bosquet_gps_geom_change()
RETURNS trigger
LANGUAGE plpgsql AS $archive$
BEGIN
    IF OLD.geom IS NOT NULL
       AND NEW.geom IS NOT NULL
       AND NOT ST_Equals(OLD.geom, NEW.geom)
    THEN
        INSERT INTO public.bosquet_geom_historique (
            uuid_bosquet_geom_historique,
            geom,
            uuid_bosquet_gps,
            uuid_operateur,
            uuid_verificateur,
            area_ha,
            date,
            source
        )
        VALUES (
            gen_random_uuid(),
            OLD.geom,
            OLD.uuid_bosquet_gps,
            COALESCE(OLD.uuid_operateur, NEW.uuid_operateur),
            COALESCE(OLD.uuid_verificateur, NEW.uuid_verificateur),
            OLD.area_ha,
            CURRENT_TIMESTAMP,
            'server_geom_trigger'
        );
    END IF;
    RETURN NEW;
END;
$archive$;

DROP TRIGGER IF EXISTS trg_archive_bosquet_gps_geom_change ON public.bosquet_gps;
CREATE TRIGGER trg_archive_bosquet_gps_geom_change
BEFORE UPDATE OF geom ON public.bosquet_gps
FOR EACH ROW EXECUTE FUNCTION public.archive_bosquet_gps_geom_change();
"""


class Migration(migrations.Migration):
    dependencies = [('core', '0020_grant_application_admin_access')]
    operations = [migrations.RunSQL(SQL, reverse_sql=migrations.RunSQL.noop)]
