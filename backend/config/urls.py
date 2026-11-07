"""Rutas principales. Cada módulo define sus propias rutas en su archivo urls.py."""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.core.views import salud

urlpatterns = [
    path("api/salud/", salud, name="salud"),
    path("api/auth/", include("apps.cuentas.urls")),
    path("api/calificaciones/", include("apps.calificaciones.urls")),
    path("api/cargas/", include("apps.cargas.urls")),
    path("api/auditoria/", include("apps.auditoria.urls")),
]

# El panel /admin queda disponible solo en modo desarrollo (OWASP: no exponer paneles de administración).
if settings.DEBUG:
    urlpatterns.append(path("admin/", admin.site.urls))
