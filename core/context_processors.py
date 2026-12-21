from django.conf import settings


def portail(request):
    """Adresse du portail, où mène le logo TERAKA."""
    return {'GATEWAY_URL': settings.GATEWAY_URL}
