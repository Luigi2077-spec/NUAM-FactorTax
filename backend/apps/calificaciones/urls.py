"""Rutas bajo /api/calificaciones/."""
from django.urls import path

from .views import CalificacionViewSet

lista = CalificacionViewSet.as_view({"get": "list", "post": "create"})
calcular = CalificacionViewSet.as_view({"post": "calcular"})
detalle = CalificacionViewSet.as_view(
    {"get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy"}
)

urlpatterns = [
    path("", lista, name="calificacion-list"),
    path("calcular/", calcular, name="calificacion-calcular"),
    path("<int:pk>/", detalle, name="calificacion-detail"),
]