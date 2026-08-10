"""
Dashboard personnalisé pour l'admin Teraka
"""
import json

from django.contrib import admin
from django.db import connection
from django.db.models import Count, F
from django.shortcuts import render
from django.urls import path
from django.utils.decorators import method_decorator
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from core.models_rbac import UserRole


class TerakaAdminSite(admin.AdminSite):
    """Site admin personnalisé pour Teraka"""

    site_header = "Administration Teraka Platform"
    site_title = "Teraka Admin"
    index_title = "Tableau de bord Teraka"
    site_url = None  # Désactiver le lien vers le site

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('dashboard/', self.admin_view(self.dashboard_view), name='teraka_dashboard'),
        ]
        return custom_urls + urls

    @method_decorator(staff_member_required)
    def dashboard_view(self, request):
        """Vue du dashboard personnalisé"""

        # Statistiques utilisateurs et rôles
        User = get_user_model()
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        staff_users = User.objects.filter(is_staff=True).count()
        superuser_count = User.objects.filter(is_superuser=True).count()

        # Statistiques RBAC
        rbac_stats = (
            UserRole.objects
            .values(role_code=F('role__code'))
            .annotate(count=Count('role'))
            .order_by('role_code')
        )

        # Statistiques base de données (tables principales)
        with connection.cursor() as cursor:
            # Communes
            cursor.execute("SELECT COUNT(*) FROM communes")
            communes_count = cursor.fetchone()[0]

            # Bosquets
            cursor.execute("SELECT COUNT(*) FROM bosquet_suivi")
            bosquets_count = cursor.fetchone()[0]

            # Membres
            cursor.execute("SELECT COUNT(*) FROM membre")
            membres_count = cursor.fetchone()[0]

            # Arbres
            cursor.execute("SELECT COUNT(*) FROM arbre_suivi")
            arbres_count = cursor.fetchone()[0]

            map_data = {
                'communes': [],
                'pg_points': [],
                'bosquet_points': [],
            }

            try:
                cursor.execute("""
                    SELECT c_com, commune, region,
                           ST_AsGeoJSON(
                               ST_Transform(ST_SimplifyPreserveTopology(geom, 250), 4326),
                               5
                           )
                    FROM communes
                    WHERE geom IS NOT NULL
                    ORDER BY commune
                """)
                for c_com, commune, region, geometry in cursor.fetchall():
                    map_data['communes'].append({
                        'code': c_com,
                        'name': commune,
                        'region': region,
                        'geometry': json.loads(geometry),
                    })
            except Exception as exc:
                map_data['communes_error'] = str(exc)

            try:
                cursor.execute("""
                    SELECT uuid_pg_gps::text,
                           ST_AsGeoJSON(ST_Transform(geom, 4326), 6)
                    FROM pg_gps
                    WHERE geom IS NOT NULL
                    LIMIT 500
                """)
                for uuid_pg_gps, geometry in cursor.fetchall():
                    map_data['pg_points'].append({
                        'id': uuid_pg_gps,
                        'geometry': json.loads(geometry),
                    })
            except Exception as exc:
                map_data['pg_points_error'] = str(exc)

            try:
                cursor.execute("""
                    SELECT uuid_bosquet_gps::text,
                           area_ha,
                           ST_AsGeoJSON(ST_Transform(ST_PointOnSurface(geom), 4326), 6)
                    FROM bosquet_gps
                    WHERE geom IS NOT NULL
                    LIMIT 500
                """)
                for uuid_bosquet_gps, area_ha, geometry in cursor.fetchall():
                    map_data['bosquet_points'].append({
                        'id': uuid_bosquet_gps,
                        'area_ha': area_ha,
                        'geometry': json.loads(geometry),
                    })
            except Exception as exc:
                map_data['bosquet_points_error'] = str(exc)

        context = {
            'title': 'Tableau de bord Teraka',
            'total_users': total_users,
            'active_users': active_users,
            'staff_users': staff_users,
            'superuser_count': superuser_count,
            'rbac_stats': rbac_stats,
            'communes_count': communes_count,
            'bosquets_count': bosquets_count,
            'membres_count': membres_count,
            'arbres_count': arbres_count,
            'map_data': map_data,
            'map_communes_count': len(map_data['communes']),
            'map_pg_count': len(map_data['pg_points']),
            'map_bosquet_count': len(map_data['bosquet_points']),
        }

        return render(request, 'admin/teraka_dashboard.html', context)


# Instance du site admin personnalisé
teraka_admin = TerakaAdminSite(name='teraka_admin')
teraka_admin._registry.update(admin.site._registry)  # Copier les registrations existantes
