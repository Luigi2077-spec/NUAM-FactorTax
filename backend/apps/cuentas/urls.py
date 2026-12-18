
"""
Rutas del módulo Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Todas las rutas se encuentran bajo /api/auth/.
"""

from django.urls import path

from rest_framework_simplejwt.views import TokenRefreshView

from apps.cuentas.views import (
    LoginProtegidoView,
    LogoutView,
    CrearUsuarioView,
    CambiarPasswordView,
    PerfilUsuarioView,
)


urlpatterns = [
    path(
        "me/",
        PerfilUsuarioView.as_view(),
        name="auth-perfil",
    ),
    path(
        "login/",
        LoginProtegidoView.as_view(),
        name="auth-login",
    ),

    path(
        "refresh/",
        TokenRefreshView.as_view(),
        name="auth-refresh",
    ),

    path(
        "logout/",
        LogoutView.as_view(),
        name="auth-logout",
    ),

    path(
        "usuarios/",
        CrearUsuarioView.as_view(),
        name="auth-crear-usuario",
    ),

    path(
        "cambiar-password/",
        CambiarPasswordView.as_view(),
        name="auth-cambiar-password",
    ),
]
