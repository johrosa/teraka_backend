"""Check deployment settings without loading Django apps or connecting to a database."""

import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


SETTINGS_PATH = Path(__file__).resolve().parents[1] / 'config' / 'settings.py'


def load_settings(environment=None):
    with patch.dict(os.environ, environment or {}, clear=True):
        return runpy.run_path(str(SETTINGS_PATH))


class SettingsConfigurationTests(unittest.TestCase):
    def test_local_defaults(self):
        settings = load_settings()
        self.assertEqual(settings['DJANGO_PORT'], 8051)
        self.assertEqual(settings['POSTGREST_PORT'], 3050)
        self.assertEqual(settings['POSTGREST_UPSTREAM'], 'http://127.0.0.1:3050')

    def test_docker_database_port_is_independent_of_published_port(self):
        settings = load_settings({
            'DATABASE_URL': 'postgres://app:test-password@postgresql:5432/teraka',
            'POSTGRES_PORT': '5433',
        })
        database = settings['DATABASES']['default']
        self.assertEqual(database['HOST'], 'postgresql')
        self.assertEqual(database['PORT'], '5432')
        self.assertEqual(settings['PORT_CONFIG']['postgres'], 5433)

    def test_database_url_port_is_used_when_no_published_port_is_set(self):
        settings = load_settings({
            'DATABASE_URL': 'postgres://app:test-password@localhost:5544/teraka',
        })
        self.assertEqual(settings['DATABASES']['default']['PORT'], '5544')
        self.assertEqual(settings['POSTGRES_PORT'], 5544)

    def test_custom_server_ports(self):
        settings = load_settings({'DJANGO_PORT': '9000', 'POSTGREST_PORT': '9001'})
        self.assertEqual(settings['DJANGO_PORT'], 9000)
        self.assertEqual(settings['POSTGREST_UPSTREAM'], 'http://127.0.0.1:9001')
        self.assertIn('http://localhost:9000', settings['CORS_ALLOWED_ORIGINS'])

    def test_explicit_upstream_takes_precedence_over_legacy_url(self):
        settings = load_settings({
            'POSTGREST_UPSTREAM': 'http://postgrest:3050',
            'POSTGREST_URL': 'http://legacy:3000',
        })
        self.assertEqual(settings['POSTGREST_UPSTREAM'], 'http://postgrest:3050')

    def test_legacy_postgrest_url_is_supported(self):
        settings = load_settings({'POSTGREST_URL': 'http://postgrest:3000'})
        self.assertEqual(settings['POSTGREST_UPSTREAM'], 'http://postgrest:3000')

    def test_cors_origins_from_environment(self):
        settings = load_settings({
            'CORS_ALLOWED_ORIGINS': 'https://teraka.example, , http://localhost:8050 ',
        })
        self.assertEqual(settings['CORS_ALLOWED_ORIGINS'], [
            'https://teraka.example', 'http://localhost:8050',
        ])

    def test_production_rejects_missing_or_template_secret(self):
        from django.core.exceptions import ImproperlyConfigured
        for secret in ['', 'short', 'your-super-secret-key-change-me-in-production']:
            with self.subTest(secret_type='missing' if not secret else 'weak'):
                with self.assertRaises(ImproperlyConfigured):
                    load_settings({'ENV': 'production', 'DJANGO_SECRET_KEY': secret})

    def test_unmanaged_baseline_column_variants_are_explicit(self):
        self.assertEqual(load_settings()['BASELINE_UUID_SCHEMA'], 'legacy')
        self.assertEqual(load_settings({'BASELINE_UUID_SCHEMA': 'campaign'})['BASELINE_UUID_SCHEMA'], 'campaign')
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            load_settings({'BASELINE_UUID_SCHEMA': 'unknown'})

    def test_production_disables_debug_and_open_cors_even_if_requested(self):
        settings = load_settings({'ENV': 'production', 'DEBUG': 'True',
                                  'CORS_ALLOW_ALL_ORIGINS': 'True',
                                  'DJANGO_SECRET_KEY': 'test-only-strong-secret-abcdefghijklmnopqrstuvwxyz-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ'})
        self.assertFalse(settings['DEBUG'])
        self.assertFalse(settings['CORS_ALLOW_ALL_ORIGINS'])


if __name__ == '__main__':
    unittest.main()
