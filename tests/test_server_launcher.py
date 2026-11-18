"""Local launcher regressions; no servers or database writes."""

import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.test import override_settings
from run_servers import ServerManager


class ServerLauncherTests(unittest.TestCase):
    def test_busy_port_is_rejected_before_starting_services(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            listener.listen()
            busy_port = listener.getsockname()[1]
            manager = ServerManager(django_port=busy_port, postgrest_port=0)
            with patch.object(manager, 'check_postgresql') as database_check:
                self.assertFalse(manager.validate_environment())
                database_check.assert_not_called()

    @override_settings(DATABASES={'default': {
        'HOST': 'database.example', 'PORT': '5544', 'USER': 'app-user',
        'PASSWORD': 'test-password', 'NAME': 'app-db',
    }})
    @patch('psycopg2.connect')
    def test_database_probe_uses_django_configuration(self, connect):
        self.assertTrue(ServerManager().check_postgresql())
        connect.assert_called_once_with(
            host='database.example', port='5544', user='app-user',
            password='test-password', database='app-db', connect_timeout=5,
        )
        connect.return_value.close.assert_called_once()

    @override_settings(SIMPLE_JWT={'SIGNING_KEY': 'local-signing-key-for-test-only-12345'})
    @patch('threading.Thread')
    @patch('run_servers.subprocess.Popen')
    def test_config_without_template_uses_current_django_signing_key(self, popen, thread):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            api = project / 'api'
            api.mkdir()
            config = api / 'postgrest.conf'
            config.write_text('jwt-secret = "obsolete-key"\nserver-port = 3000\n', encoding='utf-8')
            with patch('run_servers.DJANGO_DIR', project):
                manager = ServerManager()
                manager.start_postgrest()
            rendered = (api / 'postgrest.generated.3050.conf').read_text(encoding='utf-8')
            self.assertIn('jwt-secret = "local-signing-key-for-test-only-12345"', rendered)
            self.assertNotIn('obsolete-key', rendered)
            popen.assert_called_once()


if __name__ == '__main__':
    unittest.main()
