from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.contrib.auth.password_validation import validate_password

from .models import Users


class UsersAdminForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(
        label='Mot de passe enregistré', disabled=True, required=False,
        help_text='Utilisez le champ Nouveau mot de passe pour le modifier.',
    )
    new_password = forms.CharField(
        label='Nouveau mot de passe', required=False, strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        help_text='Obligatoire à la création. Laissez vide pour conserver le mot de passe actuel.',
    )

    class Meta:
        model = Users
        fields = '__all__'

    def clean_new_password(self):
        password = self.cleaned_data.get('new_password')
        if not password and self.instance._state.adding:
            raise forms.ValidationError('Un mot de passe est requis pour créer un utilisateur.')
        if password:
            validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get('new_password'):
            user.set_password(self.cleaned_data['new_password'])
        if commit:
            user.save()
            self.save_m2m()
        return user
