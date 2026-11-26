"""Vérifier la réponse du proxy sans serveur, authentification ou base de données."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import requests


class PostgrestProxyTimeoutTests(unittest.TestCase):
    def forward(self, error):
        source = Path(__file__).resolve().parents[1] / 'core' / 'views.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        proxy = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'PostgrestProxyView')
        method = next(node for node in proxy.body if isinstance(node, ast.FunctionDef) and node.name == 'forward_to_postgrest')
        namespace = {'requests': requests, 'JsonResponse': lambda payload, status: (status, payload)}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), namespace)
        view = Mock()
        view.upstream = 'http://127.0.0.1:3000'
        view.session.request.side_effect = error
        request = SimpleNamespace(method='GET', GET={}, body=b'')
        return namespace['forward_to_postgrest'](view, request, 'membre')

    def test_upstream_timeout_is_identifiable_as_504(self):
        status, payload = self.forward(requests.ReadTimeout('read timed out'))
        self.assertEqual(status, 504)
        self.assertEqual(payload['error'], 'read timed out')

    def test_unreachable_server_remains_502(self):
        status, _ = self.forward(requests.ConnectionError('connection refused'))
        self.assertEqual(status, 502)


if __name__ == '__main__':
    unittest.main()
