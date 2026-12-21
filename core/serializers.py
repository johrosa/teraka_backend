from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


def get_postgrest_role(user):
    """Resolve the current SQL role; database errors must fail closed."""
    from core.models_rbac import UserRole
    try:
        return UserRole.objects.select_related('role').get(user=user).role.code
    except UserRole.DoesNotExist:
        return 'ADMIN' if user.is_superuser else 'Expansion_L1'


class PostgrestTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        role = get_postgrest_role(user)
        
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
