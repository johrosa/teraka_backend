from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError
from django.test import SimpleTestCase

from core.models_rbac import UserRole
from core.serializers import PostgrestTokenSerializer


class JwtRoleClaimsTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(
            pk=uuid4(), role='MRV', username='test@example.com',
            is_superuser=False, is_active=True,
        )
        self.user.uuid_user = self.user.pk

    @patch('core.models_rbac.UserRole.objects.select_related')
    def test_business_role_and_postgres_role_in_both_tokens(self, query):
        query.return_value.get.return_value = SimpleNamespace(
            role=SimpleNamespace(code='MRV_L3'),
        )
        refresh = PostgrestTokenSerializer.get_token(self.user)
        for token in (refresh, refresh.access_token):
            self.assertEqual(token['role'], 'MRV_L3')
            self.assertEqual(token['role_teraka'], 'MRV')
            self.assertTrue(token['is_validator'])

    @patch('core.models_rbac.UserRole.objects.select_related')
    def test_missing_assignment_keeps_business_role(self, query):
        query.return_value.get.side_effect = UserRole.DoesNotExist
        token = PostgrestTokenSerializer.get_token(self.user)
        self.assertEqual(token['role'], 'Expansion_L1')
        self.assertEqual(token['role_teraka'], 'MRV')
        self.assertFalse(token['is_validator'])

    @patch('core.models_rbac.UserRole.objects.select_related')
    def test_superuser_without_assignment_uses_application_admin_role(self, query):
        query.return_value.get.side_effect = UserRole.DoesNotExist
        self.user.is_superuser = True
        token = PostgrestTokenSerializer.get_token(self.user)
        for candidate in (token, token.access_token):
            self.assertEqual(candidate['role'], 'ADMIN')
            self.assertTrue(candidate['is_validator'])

    @patch('core.models_rbac.UserRole.objects.select_related')
    def test_database_error_does_not_issue_privileged_token(self, query):
        query.return_value.get.side_effect = DatabaseError('Role lookup failed')
        with self.assertRaises(DatabaseError):
            PostgrestTokenSerializer.get_token(self.user)
