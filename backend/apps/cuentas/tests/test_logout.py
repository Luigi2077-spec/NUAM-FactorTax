
"""
Pruebas de cierre de sesión JWT.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_logout_invalida_refresh_token():
    """
    Comprueba que un usuario autenticado puede cerrar
    sesión y que su refresh token deja de funcionar.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    Usuario.objects.create_user(
        email="logout@ejemplo.cl",
        rut="33444555-6",
        nombre="Usuario de prueba Logout",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    # Iniciar sesión.
    respuesta_login = cliente.post(
        "/api/auth/login/",
        {
            "email": "logout@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_login.status_code == 200

    access_token = respuesta_login.data["access"]
    refresh_token = respuesta_login.data["refresh"]

    # Autenticar la petición de logout.
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {access_token}"
    )

    # Cerrar sesión.
    respuesta_logout = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": refresh_token,
        },
        format="json",
    )

    assert respuesta_logout.status_code == 200

    # Comprobar que el refresh quedó invalidado.
    respuesta_refresh = cliente.post(
        "/api/auth/refresh/",
        {
            "refresh": refresh_token,
        },
        format="json",
    )

    assert respuesta_refresh.status_code == 401


def test_logout_sin_autenticacion_responde_401():
    """
    Un usuario sin access token no puede
    utilizar el endpoint de logout.
    """

    cliente = APIClient()

    # No enviamos cabecera Authorization.
    respuesta = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": "token_de_prueba",
        },
        format="json",
    )

    # El endpoint debe exigir autenticación.
    assert respuesta.status_code == 401
