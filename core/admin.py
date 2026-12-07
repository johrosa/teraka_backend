from django import forms
from django.apps import apps
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm
from django.contrib.gis import admin
from django.db import connection, models, transaction

app_models = apps.get_app_config('core').get_models()

# Exclure les modèles enregistrés manuellement
from core.models_rbac import (
    ADMIN_ALL_ACCESS_ROLES,
    DEFAULT_POSTGRES_ROLE_CODES,
    USER_ROLE_PERMISSION_ALIASES,
    Role,
    UserRole,
    FieldMapping,
)
from core.models import Communes, NamedReferenceLabel, ReferenceLabel, Users

excluded_models = {UserRole, FieldMapping, Users}
excluded_model_names = {
    # Ces modeles introspectes ne correspondent pas au schema courant ou ont
    # une interface dediee plus fiable.
    'AuditLog',
    'PgSuivi',
    'PgPhoto',
    'PgSuiviAdmin',
    'PhotoAutorisationBosquet',
    'PhotoAutorisationBosquetSuivi',
    'PhotoDocFoncierBosquet',
    'PhotoDocFoncierBosquetSuivi',
}


def get_rbac_postgres_roles_from_db():
    roles = list(DEFAULT_POSTGRES_ROLE_CODES)
    for code in Role.objects.values_list('code', flat=True):
        if code not in roles:
            roles.append(code)

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT enumlabel
                FROM pg_type t
                JOIN pg_enum e ON e.enumtypid = t.oid
                JOIN pg_namespace n ON n.oid = t.typnamespace
                WHERE n.nspname = 'public' AND t.typname = 'Role'
                ORDER BY e.enumsortorder
            """)
            for (enum_role,) in cursor.fetchall():
                if enum_role not in roles:
                    roles.append(enum_role)
    except Exception as e:
        print(f"[AVERTISSEMENT] Impossible de lire l'enum public.Role: {e}")

    return roles

class CommuneCodeChoiceField(forms.ModelChoiceField):
    def clean(self, value):
        commune = super().clean(value)
        return commune.c_com if commune is not None else None


class RelatedSelectionAdminMixin:
    def get_autocomplete_fields(self, request):
        fields = (
            field.name
            for field in self.model._meta.fields
            if field.is_relation
            and (
                field.related_model is Users
                or (
                    issubclass(field.related_model, ReferenceLabel)
                    and not issubclass(field.related_model, NamedReferenceLabel)
                    and self.admin_site.is_registered(field.related_model)
                )
            )
        )
        return (*super().get_autocomplete_fields(request), *fields)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == 'c_com' and db_field.model is not Communes:
            communes = Communes.objects.using(kwargs.get('using')).only(
                'c_com', 'commune', 'district'
            ).order_by('commune', 'district', 'c_com')
            if isinstance(db_field, models.IntegerField):
                return CommuneCodeChoiceField(
                    queryset=communes,
                    to_field_name='c_com',
                    label='Commune',
                    required=not db_field.blank,
                    help_text=db_field.help_text,
                )
            kwargs.update(queryset=communes, label='Commune')
        return super().formfield_for_dbfield(db_field, request, **kwargs)


for model in app_models:
    if model in excluded_models:
        continue
    if model.__name__.startswith(('Auth', 'Django')):
        continue
    if model.__name__ in excluded_model_names:
        continue
    
    try:
        # On crée une classe qui hérite de GISModelAdmin
        @admin.register(model)
        class DynamicGeoAdmin(RelatedSelectionAdminMixin, admin.GISModelAdmin):
            list_display = [field.name for field in model._meta.fields]
            list_select_related = False
            search_fields = getattr(model, 'reference_fields', ())

            # Paramètres pour forcer l'affichage de la carte
            gis_widget_kwargs = {
                'attrs': {
                    'default_zoom': 11,
                    'scrollable': True,
                    'map_width': 700,
                    'map_height': 400,
                }
            }
    except (admin.sites.AlreadyRegistered, TypeError):
        pass






def choix_roles():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT unnest(enum_range((NULL::public.users).role))::text
        """)
        return [("", "---------")] + [
            (role, role) for (role,) in cursor.fetchall()
        ]








class UsersCreationForm(BaseUserCreationForm):
    class Meta:
        model = Users
        fields = ('email',)


class UsersChangeForm(UserChangeForm):
    class Meta:
        model = Users
        fields = '__all__'


@admin.register(Users)
class UsersAdmin(RelatedSelectionAdminMixin, UserAdmin):
    add_form = UsersCreationForm
    form = UsersChangeForm
    filter_horizontal = ()
    list_display = [
        'email',
        'nom',
        'prenom',
        'role',
        'operateur_id',
        'c_com',
        'is_active',
        'is_staff',
        'is_superuser',
    ]
    list_filter = ['role', 'is_active', 'is_staff', 'is_superuser', 'genre']
    search_fields = ['email', 'nom', 'prenom', 'operateur_id', 'num_tel']
    ordering = ['email']
    readonly_fields = ['uuid_user', 'last_login']
    exclude = ['groups', 'user_permissions']

    identity_fields = (
        'nom', 'prenom', 'num_tel', 'genre', 'annee_naissance', 'adresse', 'photo',
    )
    account_fieldsets = (
        ('Affectation', {
            'fields': ('operateur_id', 'c_com', 'role')
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser')
        }),
        ('Dates', {
            'fields': ('date_joined', 'last_login'),
            'classes': ('collapse',),
        }),
    )
    fieldsets = (
        ('Identite', {
            'fields': ('uuid_user', 'email', 'password', *identity_fields)
        }),
        *account_fieldsets,
    )
    add_fieldsets = (
        ('Identite', {
            'fields': ('email', 'password1', 'password2', *identity_fields)
        }),
        *account_fieldsets,
    )

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "role":
            return forms.ChoiceField(label="Rôle", choices=choix_roles)

        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(FieldMapping)
class FieldMappingAdmin(admin.ModelAdmin):
    list_display = ['model_name', 'field_name', 'source_field_name', 'enabled', 'updated_at']
    list_filter = ['model_name', 'enabled']
    search_fields = ['model_name', 'field_name', 'source_field_name', 'comment']
    ordering = ['model_name', 'field_name']
    readonly_fields = ['created_at', 'updated_at']

    fieldsets = (
        (None, {
            'fields': ('model_name', 'field_name', 'source_field_name', 'enabled', 'comment')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


import pandas as pd
from io import BytesIO, TextIOWrapper
from django.contrib import admin, messages
import os
from django.shortcuts import render, redirect
from django.urls import path
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.views import View
from django.contrib.admin.views.decorators import staff_member_required


class CsvImportForm(forms.Form):
    csv_file = forms.FileField(label="Fichier RBAC (CSV)")


class RBACImportView(View):
    """Vue pour importer la matrice RBAC"""

    @method_decorator(csrf_protect)
    @method_decorator(staff_member_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        """Afficher le formulaire d'import"""
        form = CsvImportForm()
        return render(request, "admin/csv_form.html", {"form": form})

    def post(self, request):
        """Traiter l'upload du fichier"""
        csv_file = request.FILES.get("csv_file")
        if not csv_file:
            messages.error(request, "Aucun fichier sélectionné")
            return render(request, "admin/csv_form.html", {"form": CsvImportForm()})

        try:
            csv_file.seek(0)
            file_content = csv_file.read()

            encodages = ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
            separateurs = [None, ';', ',', '\t']
            df = None
            erreurs = []

            if not file_content:
                raise ValueError("Le fichier est vide.")

            is_excel = csv_file.name.lower().endswith(('.xls', '.xlsx')) or file_content[:2] == b'PK'

            if is_excel:
                try:
                    df = pd.read_excel(
                        BytesIO(file_content),
                        skiprows=8,
                    )
                    print(f"[OK] Fichier Excel lu avec read_excel, colonnes={df.columns.tolist()}")
                except Exception as e:
                    erreurs.append(f"excel: {type(e).__name__}: {e}")
            else:
                for encodage in encodages:
                    for sep in separateurs:
                        try:
                            stream = TextIOWrapper(
                                BytesIO(file_content),
                                encoding=encodage,
                                newline='',
                            )
                            df = pd.read_csv(
                                stream,
                                skiprows=8,
                                sep=sep,
                                engine='python',
                                quotechar='"',
                                escapechar='\\',
                                keep_default_na=False,
                            )
                            print(f"[OK] Fichier lu avec {encodage}, separateur={sep or 'auto'}")
                            break
                        except UnicodeDecodeError as e:
                            erreurs.append(f"{encodage}: {e}")
                        except Exception as e:
                            erreurs.append(f"{encodage} sep={sep or 'auto'}: {type(e).__name__}: {e}")
                        finally:
                            try:
                                stream.close()
                            except Exception:
                                pass

                    if df is not None:
                        break

            if df is None:
                raise ValueError(
                    "Impossible de lire le fichier. Encodages/format(s) essayes : "
                    + " ; ".join(erreurs)
                )

            print(f"[OK] DataFrame charge: {len(df)} lignes, colonnes: {df.columns.tolist()}")

            roles = get_rbac_postgres_roles_from_db()
            matrix_roles = [role for role in roles if role in df.columns]

            with transaction.atomic(), connection.cursor() as cursor:
                quote = connection.ops.quote_name
                # The current Compose stack uses the same login for Django and PostgREST.
                login_role = os.environ.get('POSTGREST_AUTHENTICATOR_ROLE', '') or connection.settings_dict['USER']
                cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [login_role])
                if not cursor.fetchone():
                    raise ValueError(f"Compte PostgreSQL PostgREST absent : {login_role}")
                # Validate every table before resetting any permissions.
                tables = {}
                for value in df['Table']:
                    table = str(value).strip()
                    if not table or table == 'nan':
                        continue
                    name = table.removeprefix('public.')
                    cursor.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname=%s AND c.relkind IN ('r','p','v','m','f')", [name])
                    row = cursor.fetchone()
                    if not row:
                        raise ValueError(f"Table public inconnue : {table}")
                    tables[table] = 'public.' + quote(row[0])
                # ÉTAPE 0 : CRÉATION AUTOMATIQUE DES RÔLES
                # Les imports RBAC concurrents partagent le même verrou jusqu'au commit.
                cursor.execute("SELECT pg_advisory_xact_lock(72442, 1)")
                for role in roles:
                    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role])
                    exists = cursor.fetchone()

                    if not exists:
                        cursor.execute(f'CREATE ROLE {quote(role)} NOLOGIN;')

                    if role != login_role:
                        cursor.execute(f'GRANT {quote(role)} TO {quote(login_role)};')
                    cursor.execute(f'GRANT USAGE ON SCHEMA public TO {quote(role)};')

                for enum_role, source_role in USER_ROLE_PERMISSION_ALIASES.items():
                    if enum_role in roles and source_role in roles:
                        cursor.execute(f'GRANT {quote(source_role)} TO {quote(enum_role)};')

                # ÉTAPE 1 : NETTOYAGE
                for role in roles:
                    cursor.execute(f'REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM {quote(role)};')
                    cursor.execute(f'REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM {quote(role)};')

                # ÉTAPE 2 : APPLICATION DE LA MATRICE
                for _, row in df.iterrows():
                    table_name = str(row['Table']).strip()
                    if not table_name or table_name == 'nan':
                        continue

                    table_name = tables[table_name]

                    for role in matrix_roles:
                        perms = str(row[role]).strip()
                        if perms == '-' or perms == 'nan':
                            continue

                        actions = []
                        if 'C' in perms:
                            actions.append("INSERT")
                        if 'R' in perms:
                            actions.append("SELECT")
                        if 'U' in perms:
                            actions.append("UPDATE")
                        if 'D' in perms:
                            actions.append("DELETE")

                        if actions:
                            cursor.execute(f'GRANT {", ".join(actions)} ON TABLE {table_name} TO {quote(role)};')
                            if 'C' in perms:
                                cursor.execute(
                                    f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quote(role)};')

                        if 'V' in perms:
                            # Vérifier si la colonne "status_validation" existe
                            cursor.execute("""
                                SELECT 1 FROM information_schema.columns 
                                WHERE table_schema = 'public' AND table_name = %s AND column_name = 'status_validation'
                            """, [str(row['Table']).strip().removeprefix('public.')])

                            if cursor.fetchone():
                                cursor.execute(f'GRANT UPDATE (status_validation) ON TABLE {table_name} TO {quote(role)};')
                            else:
                                print(f"[AVERTISSEMENT] Colonne 'status_validation' non trouvée dans la table '{table_name}' - permission V ignorée pour le rôle '{role}'")

                for role in ADMIN_ALL_ACCESS_ROLES:
                    if role in roles:
                        cursor.execute(f'GRANT USAGE ON SCHEMA public TO {quote(role)};')
                        cursor.execute(f'GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO {quote(role)};')
                        cursor.execute(f'GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO {quote(role)};')

            messages.success(request, "✅ Roles créés/vérifiés et matrice appliquée.")
            return redirect('/admin/')

        except Exception as e:
            print(f"[ERREUR] {e}")
            import traceback
            traceback.print_exc()
            messages.error(request, f"❌ Erreur lors de l'import : {e}")
            return render(request, "admin/csv_form.html", {"form": CsvImportForm()})


class RBACStatusView(View):
    """Vue pour afficher le statut actuel des permissions RBAC"""

    @method_decorator(staff_member_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        """Afficher le statut RBAC"""
        expected_roles = get_rbac_postgres_roles_from_db()

        with connection.cursor() as cursor:
            # Rôles existants
            cursor.execute(
                "SELECT rolname FROM pg_roles WHERE rolname = ANY(%s) ORDER BY rolname",
                [expected_roles]
            )
            roles = [row[0] for row in cursor.fetchall()]

            # Permissions par rôle et table
            permissions_data = []
            for role in roles:
                cursor.execute("""
                    SELECT table_name, privilege_type
                    FROM information_schema.role_table_grants
                    WHERE grantee = %s AND table_schema = 'public'
                    ORDER BY table_name, privilege_type
                """, [role])

                role_permissions = {}
                for row in cursor.fetchall():
                    table, privilege = row
                    if table not in role_permissions:
                        role_permissions[table] = []
                    role_permissions[table].append(privilege)

                permissions_data.append({
                    'role': role,
                    'permissions': role_permissions
                })

        context = {
            'permissions_data': permissions_data,
            'roles': roles,
        }

        return render(request, "admin/rbac_status.html", context)


# Admin pour les associations Utilisateur-Rôle
# (UserRole est importé au-dessus pour être exclu de la boucle dynamique)


@admin.register(UserRole)
class UserRoleAdmin(RelatedSelectionAdminMixin, admin.ModelAdmin):
    list_display = ['user', 'role', 'get_role_description', 'created_at', 'updated_at', 'is_active_user']
    list_filter = ['role', 'created_at', 'updated_at', 'user__is_active']
    search_fields = ['user__email', 'user__nom', 'user__prenom']
    ordering = ['user__email']
    list_per_page = 25

    fieldsets = (
        ('Utilisateur', {
            'fields': ('user',),
            'description': 'Sélectionnez l\'utilisateur Django à associer à un rôle.'
        }),
        ('Rôle PostgreSQL', {
            'fields': ('role',),
            'description': 'Sélectionnez le rôle PostgreSQL qui sera utilisé pour les permissions PostgREST.'
        }),
        ('Informations système', {
            'fields': ('created_at', 'updated_at', 'is_active_user'),
            'classes': ('collapse',),
        }),
    )

    readonly_fields = ['created_at', 'updated_at', 'is_active_user']

    def get_queryset(self, request):
        """Optimiser les requêtes avec select_related"""
        return super().get_queryset(request).select_related('user')

    def get_role_description(self, obj):
        """Afficher la description du rôle"""
        if obj.role:
            return obj.role.description
        return None
    get_role_description.short_description = 'Description du rôle'
    get_role_description.admin_order_field = 'role__code'

    def is_active_user(self, obj):
        """Indiquer si l'utilisateur est actif"""
        return obj.user.is_active
    is_active_user.boolean = True
    is_active_user.short_description = 'Utilisateur actif'

    def save_model(self, request, obj, form, change):
        """
        Override pour ajouter des validations et messages
        """
        from django.contrib import messages
        
        # Vérifier qu'un utilisateur n'a qu'un seul rôle
        if not change:  # Nouvelle création
            existing = UserRole.objects.filter(user=obj.user).exclude(pk=obj.pk)
            if existing.exists():
                messages.error(
                    request,
                    f"L'utilisateur '{obj.user.username}' a déjà un rôle assigné. "
                    f"Modifiez l'existant au lieu d'en créer un nouveau."
                )
                return

        super().save_model(request, obj, form, change)

        if not change:  # Nouvelle création
            self.message_user(
                request,
                f"✅ L'utilisateur '{obj.user.username}' a été associé au rôle '{obj.role}'.",
                level=messages.SUCCESS
            )
        else:
            self.message_user(
                request,
                f"✅ Le rôle de '{obj.user.username}' a été mis à jour en '{obj.role}'.",
                level=messages.SUCCESS
            )

    def has_delete_permission(self, request, obj=None):
        """Permettre la suppression seulement aux superusers"""
        if request.user.is_superuser:
            return True
        return False

    class Media:
        css = {
            'all': ('admin/css/userrole_admin.css',)
        }

