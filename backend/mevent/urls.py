"""
URL configuration for mevent project.
"""

from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import path, include


def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status': 'ok'})
    except Exception as exc:
        return JsonResponse({'status': 'error', 'detail': str(exc)}, status=503)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', health_check, name='health-check'),
    path('api/settings/', include('system_settings.urls')),
    path('api/', include('accounts.urls')),
]

if getattr(settings, 'ENABLE_IIKO_MODULE', False):
    urlpatterns.append(path('api/iiko/', include('iiko_integration.urls')))
