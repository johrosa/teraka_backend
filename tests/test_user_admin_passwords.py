from uuid import uuid4

from django.contrib import admin
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm, ReadOnlyPasswordHashField
from django.test import SimpleTestCase, override_settings

from core.forms import UsersAdminForm
from core.models import Users


class PasswordOnlyForm(UsersAdminForm):
    class Meta(UsersAdminForm.Meta):
        fields = ['password', 'new_password']


@override_settings(
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    AUTH_PASSWORD_VALIDATORS=[{
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    }],
)
class UserAdminPasswordTests(SimpleTestCase):
    def setUp(self):
        self.user = Users(uuid_user=uuid4(), email='admin@example.test')
        self.user.password = make_password('existing-password')
        self.user._state.adding = False

    def test_admin_uses_password_form(self):
        registered = admin.site._registry[Users]
        self.assertTrue(issubclass(registered.form, UserChangeForm))
        self.assertTrue(issubclass(registered.add_form, BaseUserCreationForm))
        self.assertIsInstance(registered.form.base_fields['password'], ReadOnlyPasswordHashField)

    def test_empty_new_password_preserves_existing_hash(self):
        original = self.user.password
        form = PasswordOnlyForm({'new_password': ''}, instance=self.user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(commit=False).password, original)

    def test_new_password_is_hashed_and_authenticates(self):
        form = PasswordOnlyForm({'new_password': 'replacement-password'}, instance=self.user)
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save(commit=False)
        self.assertNotEqual(user.password, 'replacement-password')
        self.assertTrue(check_password('replacement-password', user.password))
        self.assertFalse(check_password('existing-password', user.password))

    def test_posted_hash_cannot_overwrite_existing_password(self):
        original = self.user.password
        form = PasswordOnlyForm({'password': 'raw-password'}, instance=self.user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(commit=False).password, original)

    def test_new_user_requires_password(self):
        form = PasswordOnlyForm({'new_password': ''})
        self.assertFalse(form.is_valid())
        self.assertIn('new_password', form.errors)

    def test_new_user_receives_hashed_password(self):
        form = PasswordOnlyForm({'new_password': 'initial-password'})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertTrue(check_password('initial-password', form.save(commit=False).password))

    def test_weak_password_is_rejected(self):
        form = PasswordOnlyForm({'new_password': 'short'}, instance=self.user)
        self.assertFalse(form.is_valid())
        self.assertIn('new_password', form.errors)
