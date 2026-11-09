
"""
Rutas del módulo Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Todas las rutas se encuentran bajo /api/auth/.
"""

from django.urls import path

from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from apps.cuentas.views import LogoutView


urlpatterns = [
    # Autenticación mediante correo y contraseña.
    path(
        "login/",
        TokenObtainPairView.as_view(),
        name="auth-login",
    ),

    # Renovación y rotación de tokens JWT.
    path(
        "refresh/",
        TokenRefreshView.as_view(),
        name="auth-refresh",
    ),

    # Cierre de sesión e invalidación del refresh token.
    path(
        "logout/",
        LogoutView.as_view(),
        name="auth-logout",
    ),
]
