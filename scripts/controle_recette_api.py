"""Real API/security acceptance checks, restricted to the disposable test cluster.

Requires run_delivery_controls.py's teraka_recette database and PostgREST.
No credentials, tokens, business rows or account identifiers are exported.
"""
from datetime import timedelta
import json
import os
from pathlib import Path
import secrets
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, override_settings
from rest_framework_simplejwt.tokens import AccessToken
from core.models_rbac import Role, UserRole, DEFAULT_POSTGRES_ROLE_CODES
import requests

RESULTS = []
OUT = Path(os.environ.get('TERAKA_RECETTE_OUTPUT', str(ROOT.parent/'mrv_teraka/docs/livraison/preuves/API-SECURITY.json')))


def check(ident, fn):
    try:
        value = fn()
        if isinstance(value, tuple):
            ok, detail = value
        else:
            ok, detail = bool(value), value
        RESULTS.append(dict(id=ident, status='PASS' if ok else 'FAIL', detail=detail))
    except Exception as exc:
        # Errors may contain DB row values: only publish the exception class.
        RESULTS.append(dict(id=ident, status='ERROR', detail=type(exc).__name__))
    OUT.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding='utf-8')
    print(ident, RESULTS[-1]['status'], json.dumps(RESULTS[-1]['detail'], ensure_ascii=True), flush=True)


def status(response, expected):
    return response.status_code == expected, dict(observed=response.status_code, expected=expected)


def main():
    cfg = settings.DATABASES['default']
    local_isolated = cfg['NAME'] == 'teraka_recette' and cfg['HOST'] == '127.0.0.1' and cfg['USER'] == 'teraka_recette_admin'
    remote_isolated = (cfg['NAME'].startswith('_teraka_recette_')
                       and os.environ.get('TERAKA_ISOLATED_ACCEPTANCE') == '1')
    if not (local_isolated or remote_isolated):
        raise RuntimeError('Acceptance checks require the independent disposable cluster.')
    User = get_user_model()
    with connection.cursor() as cursor:
        cursor.execute('SELECT genre FROM public.users LIMIT 1')
        row = cursor.fetchone()
        gender = row[0] if row else 'H'
    password = secrets.token_urlsafe(24)
    admin = User.objects.create_superuser(email=f'recette-{uuid4().hex}@example.invalid',
                                          password=password, genre=gender, nom='Recette')
    user = User.objects.create_user(email=f'recette-{uuid4().hex}@example.invalid',
                                    password=password, genre=gender, nom='Recette',
                                    role='MRV', is_active=True)
    role, _ = Role.objects.get_or_create(code='MRV_L1', defaults={'description': 'Recette'})
    UserRole.objects.create(user=user, role=role)
    anon = Client(enforce_csrf_checks=True)
    for path in ['/', '/accounts/profile/', '/admin/', '/admin/rbac/',
                 '/admin/rbac/import/', '/admin/rbac/status/', '/admin/audit/', '/api/audit/verify/']:
        check('ANON-'+path, lambda p=path: status(anon.get(p), 302))
    for method in ['get', 'post', 'put', 'patch', 'delete']:
        check('ANON-PROXY-'+method, lambda m=method: status(getattr(anon, m)('/api/data/communes'), 401))
    for path in ['/api/statistics/', '/api/bosquet-statistics/', '/api/data-validation/',
                 '/api/user-activity/', '/api/system-health/', '/api/members-by-region/', '/api/data-quality/']:
        check('ANON-'+path, lambda p=path: status(anon.get(p), 401))
    check('ANON-EXPORT', lambda: status(anon.post('/api/export/', {}, content_type='application/json'), 401))
    check('CSRF-LOGIN', lambda: status(anon.post('/accounts/login/', {'username': admin.email, 'password': password}), 403))
    check('LOGIN-PAGE', lambda: status(anon.get('/accounts/login/'), 200))
    for key in ['email', 'username', 'login', 'user']:
        check('LOGIN-ALIAS-'+key, lambda k=key: status(anon.post('/api/login/', {k: admin.email, 'password': password}, content_type='application/json'), 200))
    check('LOGIN-BAD-PASSWORD', lambda: status(anon.post('/api/login/', {'email': admin.email, 'password': 'incorrect'}, content_type='application/json'), 401))
    response = anon.post('/api/login/', {'email': admin.email, 'password': password}, content_type='application/json')
    admin_token = response.json()['access']
    response = anon.post('/api/login/', {'email': user.email, 'password': password}, content_type='application/json')
    user_token = response.json()['access']
    check('JWT-ADMIN-CLAIMS', lambda: (AccessToken(admin_token)['role'] == 'ADMIN', 'superuser fallback role must be ADMIN'))
    check('JWT-USER-CLAIMS', lambda: (AccessToken(user_token)['role'] == 'MRV_L1', 'SQL role assignment must be used'))
    auth = {'HTTP_AUTHORIZATION': 'Bearer '+admin_token}
    normal_auth = {'HTTP_AUTHORIZATION': 'Bearer '+user_token}
    session = Client(enforce_csrf_checks=True)
    session.force_login(admin)
    normal_session = Client(enforce_csrf_checks=True)
    normal_session.force_login(user)
    for path in ['/', '/accounts/profile/', '/admin/', '/admin/rbac/', '/admin/rbac/status/', '/admin/audit/']:
        check('ADMIN-PAGE-'+path, lambda p=path: status(session.get(p), 200))
    for path in ['/admin/rbac/', '/admin/rbac/status/', '/admin/audit/']:
        check('NONSTAFF-PAGE-'+path, lambda p=path: status(normal_session.get(p), 302))
    check('CSRF-RBAC-IMPORT', lambda: status(session.post('/admin/rbac/import/', {}), 403))
    check('SESSION-WRITE-WITHOUT-JWT', lambda: status(session.post('/api/data/communes', {}, content_type='application/json'), 401))
    check('JWT-MALFORMED', lambda: status(anon.get('/api/data/communes', HTTP_AUTHORIZATION='Bearer invalid'), 401))
    expired = AccessToken(admin_token)
    expired.set_exp(lifetime=timedelta(seconds=-5))
    check('JWT-EXPIRED', lambda: status(anon.get('/api/data/communes', HTTP_AUTHORIZATION='Bearer '+str(expired)), 401))
    parts = admin_token.split('.')
    parts[2] = ('A' if parts[2][0] != 'A' else 'B') + parts[2][1:]
    check('JWT-FORGED-SIGNATURE', lambda: status(anon.get('/api/data/communes', HTTP_AUTHORIZATION='Bearer '+'.'.join(parts)), 401))
    for path in ['/api/statistics/', '/api/bosquet-statistics/', '/api/data-validation/',
                 '/api/user-activity/', '/api/system-health/', '/api/members-by-region/', '/api/data-quality/']:
        check('ADMIN-API-'+path, lambda p=path: status(anon.get(p, **auth), 200))
        check('NONSTAFF-API-'+path, lambda p=path: status(anon.get(p, **normal_auth), 403))
    check('ADMIN-EXPORT', lambda: status(anon.post('/api/export/', {'format': 'json'}, content_type='application/json', **auth), 200))
    check('ADMIN-AUDIT-VERIFY', lambda: status(session.get('/api/audit/verify/'), 200))
    table = 'recette_probe_' + uuid4().hex[:12]
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        cursor.execute(f'CREATE TABLE public.{quote(table)} (id integer PRIMARY KEY, value text NOT NULL)')
        cursor.execute(f'GRANT SELECT,INSERT,UPDATE,DELETE ON public.{quote(table)} TO "ADMIN"')
        cursor.execute(f'GRANT SELECT ON public.{quote(table)} TO "MRV_L1"')
        cursor.execute('GRANT USAGE ON SCHEMA public TO "ADMIN", "MRV_L1"')
        cursor.execute(f'CREATE TRIGGER recette_audit AFTER INSERT OR UPDATE OR DELETE ON public.{quote(table)} FOR EACH ROW EXECUTE FUNCTION public.audit_log_trigger()')
        cursor.execute("NOTIFY pgrst, 'reload schema'")
    endpoint = '/api/data/'+table
    # Reload notifications are asynchronous. Wait for the actual fixture to
    # appear instead of attributing a cache race to an authorization failure.
    for _ in range(100):
        ready = requests.get(settings.POSTGREST_UPSTREAM+'/'+table+'?limit=0',
                             headers={'Authorization': 'Bearer '+admin_token}, timeout=5)
        if ready.status_code == 200:
            break
        time.sleep(.2)
    check('FIXTURE-SCHEMA-READY', lambda: status(ready, 200))
    check('CRUD-INSERT', lambda: status(anon.post(endpoint, {'id': 1, 'value': 'one'}, content_type='application/json', **auth), 201))
    check('CRUD-READ', lambda: status(anon.get(endpoint+'?id=eq.1', **normal_auth), 200))
    check('RBAC-FORBID-INSERT', lambda: status(anon.post(endpoint, {'id': 2, 'value': 'two'}, content_type='application/json', **normal_auth), 403))
    check('RBAC-FORBID-UPDATE', lambda: status(anon.patch(endpoint+'?id=eq.1', {'value': 'two'}, content_type='application/json', **normal_auth), 403))
    check('RBAC-FORBID-DELETE', lambda: status(anon.delete(endpoint+'?id=eq.1', **normal_auth), 403))
    check('CRUD-UPDATE', lambda: status(anon.patch(endpoint+'?id=eq.1', {'value': 'two'}, content_type='application/json', **auth), 204))
    check('CRUD-DELETE', lambda: status(anon.delete(endpoint+'?id=eq.1', **auth), 204))
    audit_response = session.get('/api/audit/verify/?table='+table)
    payload = audit_response.json()
    check('AUDIT-DML-CHAIN', lambda: (payload.get('chain_intact') is True and payload.get('entries_checked') == 3
                                    and payload.get('hash_unverifiable_count') == 0,
                                    {k: payload.get(k) for k in ['chain_intact','entries_checked','hash_invalid_count','hash_unverifiable_count']}))
    with connection.cursor() as cursor:
        cursor.execute('SELECT DISTINCT changed_by FROM public.audit_log WHERE table_name=%s', [table])
        actor_valid = cursor.fetchall() == [(str(admin.pk),)]
    check('AUDIT-JWT-ACTOR', lambda: (actor_valid, 'DML audit actor must match authenticated test user UUID'))
    with connection.cursor() as cursor:
        cursor.execute("UPDATE public.audit_log SET row_hash='recette_tamper' WHERE id=(SELECT min(id) FROM public.audit_log WHERE table_name=%s)", [table])
    tampered = session.get('/api/audit/verify/?table='+table).json()
    check('AUDIT-TAMPER-DETECTED', lambda: (tampered.get('chain_intact') is False, 'Intentionally corrupted test chain must be detected'))
    user.is_active = False
    user.save(update_fields=['is_active'])
    check('DISABLED-NEW-LOGIN', lambda: status(anon.post('/api/login/', {'email': user.email, 'password': password}, content_type='application/json'), 401))
    check('DISABLED-OLD-JWT', lambda: status(anon.get(endpoint, **normal_auth), 401))
    check('DISABLED-OLD-JWT-DIRECT', lambda: (
        requests.get(settings.POSTGREST_UPSTREAM+'/'+table,
                     headers={'Authorization': 'Bearer '+user_token}, timeout=5).status_code == 401,
        'Direct PostgREST also rejects an existing JWT after account disablement'))
    user.is_active = True
    user.save(update_fields=['is_active'])
    assignment = UserRole.objects.get(user=user)
    changed_role, _ = Role.objects.get_or_create(code='Expansion_L1', defaults={'description': 'Recette'})
    assignment.role = changed_role
    assignment.save()
    check('ROLE-CHANGE-OLD-JWT', lambda: status(anon.get(endpoint, **normal_auth), 401))
    check('ROLE-CHANGE-OLD-JWT-DIRECT', lambda: (
        requests.get(settings.POSTGREST_UPSTREAM+'/'+table,
                     headers={'Authorization': 'Bearer '+user_token}, timeout=5).status_code == 401,
        'Direct PostgREST also revalidates the current SQL role'))
    renewed = anon.post('/api/login/', {'email': user.email, 'password': password}, content_type='application/json')
    check('ROLE-CHANGE-NEW-LOGIN', lambda: status(renewed, 200))
    normal_auth = {'HTTP_AUTHORIZATION': 'Bearer '+renewed.json()['access']}
    check('ANON-POSTGREST-PASSWORD-COLUMN', lambda: (
        requests.get(settings.POSTGREST_UPSTREAM+'/users?select=mot_de_passe&limit=0', timeout=5).status_code in {401,403},
        'Anonymous direct PostgREST must not allow selecting password hashes; zero-row request only'))
    check('NONADMIN-PASSWORD-COLUMN', lambda: (
        anon.get('/api/data/users?select=mot_de_passe&limit=0', **normal_auth).status_code == 403,
        'Ordinary role must not be allowed to select password hashes; zero-row request only'))
    check('SESSION-PASSWORD-COLUMN', lambda: (
        normal_session.get('/api/data/users?select=mot_de_passe&limit=0').status_code == 403,
        'Ordinary authenticated web session must not select password hashes through proxy; zero-row request only'))
    check('CORS-UNTRUSTED-ORIGIN', lambda: (
        anon.get('/api/postgrest-info/', HTTP_ORIGIN='https://untrusted.example.invalid').get('Access-Control-Allow-Origin') is None,
        'Untrusted origin must not receive an allow-origin response header in production configuration'))
    check('PUBLIC-INTERNAL-INFO', lambda: status(anon.get('/api/postgrest-info/'), 403))
    check('PUBLIC-TEST-PAGE', lambda: status(anon.get('/test/'), 404))
    check('SESSION-LOGOUT-GET', lambda: status(session.get('/logout/'), 405))
    with override_settings(SECURE_SSL_REDIRECT=True, SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO','https'),
                           SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True,
                           CORS_ALLOW_ALL_ORIGINS=False, CORS_ALLOWED_ORIGINS=[]):
        https_client = Client(enforce_csrf_checks=True)
        check('HTTPS-REDIRECT', lambda: status(https_client.get('/accounts/login/'), 301))
        check('HTTPS-FORWARDED-REQUEST', lambda: status(https_client.get('/accounts/login/', HTTP_X_FORWARDED_PROTO='https'), 200))
        check('HTTPS-CORS-DENY', lambda: (
            https_client.get('/api/postgrest-info/', HTTP_X_FORWARDED_PROTO='https', HTTP_ORIGIN='https://untrusted.example.invalid').get('Access-Control-Allow-Origin') is None,
            'HTTPS settings must reject untrusted CORS origin'))
    print('TOTAL', len(RESULTS), 'FAILED', sum(r['status'] != 'PASS' for r in RESULTS))
    return 0 if all(r['status']=='PASS' for r in RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
