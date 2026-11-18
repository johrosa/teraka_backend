from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class PostgrestTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # On récupère le rôle PostgreSQL associé à l'utilisateur
        try:
            from core.models_rbac import UserRole
            user_role = UserRole.objects.select_related('role').get(user=user)
            role = user_role.role.code
        except UserRole.DoesNotExist:
            # Use an application role rather than the database owner's login role.
            role = 'ADMIN' if user.is_superuser else 'Expansion_L1'
        
        # On définit les "claims" pour PostgREST
        token['role'] = role
        token['role_teraka'] = user.role
        token['user_id'] = str(user.pk)
        token['username'] = user.username
        try:
            from core.models_rbac import VALIDATOR_ROLES
            is_validator = role in VALIDATOR_ROLES or role == 'postgres'
        except Exception:
            is_validator = user.is_staff

        token['is_validator'] = is_validator

        return token
