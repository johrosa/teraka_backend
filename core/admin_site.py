"""
Configuration du site admin personnalisé pour Teraka
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

class TerakaAdminSite(admin.AdminSite):
    site_header = "Administration Teraka Platform"
    site_title = "Teraka Admin"
    index_title = "Administration Teraka"
    site_url = None


teraka_admin = TerakaAdminSite(name='teraka_admin')
teraka_admin._registry.update(admin.site._registry)

# Désenregistrer les modèles du site par défaut
from django.apps import apps
from django.contrib.gis import admin as gis_admin

# Enregistrer tous les modèles avec le bon admin
app_models = apps.get_app_config('core').get_models()

for model in app_models:
    if model.__name__.startswith('Auth'):
        continue

    try:
        # Utiliser GISModelAdmin pour les modèles géographiques
        if hasattr(model, 'geom') or hasattr(model, 'gps'):
            teraka_admin.register(model, gis_admin.GISModelAdmin)
        else:
            teraka_admin.register(model, admin.ModelAdmin)
    except admin.sites.AlreadyRegistered:
        pass

# Enregistrer les modèles d'auth
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

User = get_user_model()
class UserGroupInline(admin.TabularInline):
    model = User.groups.through
    extra = 1
    verbose_name = "Utilisateur"
    verbose_name_plural = "Utilisateurs"

class CustomGroupAdmin(GroupAdmin):
    inlines = [UserGroupInline]

teraka_admin.register(User)
try:
    teraka_admin.unregister(Group)
except admin.sites.NotRegistered:
    pass
teraka_admin.register(Group, CustomGroupAdmin)

# Enregistrer les autres apps si nécessaire
# teraka_admin.register(SomeOtherModel)

# Configuration des URLs pour le site admin personnalisé
teraka_admin_urls = [
    path('teraka/', teraka_admin.urls),
]

# Si vous voulez remplacer complètement l'admin par défaut
# admin.site = teraka_admin
