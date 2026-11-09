"""
Rutas bajo /api/cargas/.
"""

from django.urls import path

from .views import (
    ConfirmarCargaView,
    PrevisualizarCargaView,
)


app_name = "cargas"


urlpatterns = [
    path(
        "previsualizar/",
        PrevisualizarCargaView.as_view(),
        name="previsualizar",
    ),
    path(
        "confirmar/",
        ConfirmarCargaView.as_view(),
        name="confirmar",
    ),
]