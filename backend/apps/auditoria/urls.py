"""
Rutas bajo /api/auditoria/.
"""

from django.urls import path

from .views import ConsultarBitacoraView


app_name = "auditoria"


urlpatterns = [
    path(
        "",
        ConsultarBitacoraView.as_view(),
        name="consultar",
    ),
]