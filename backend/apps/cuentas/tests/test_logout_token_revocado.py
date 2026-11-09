
"""
Pruebas de logout con refresh token revocado.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_logout_rechaza_refresh_ya_revocado():
    """
    Un refresh token invalidado durante el logout
    no debe permitir repetir la operación.
    """

    # Crear el rol requerido.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear un usuario activo.
    Usuario.objects.create_user(
        email="revocado@ejemplo.cl",
        rut="66777888-9",
        nombre="Usuario de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    # Obtener los tokens mediante login.
    respuesta_login = cliente.post(
        "/api/auth/login/",
        {
            "email": "revocado@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_login.status_code == 200

    access_token = respuesta_login.data["access"]
    refresh_token = respuesta_login.data["refresh"]

    # Autenticar las solicitudes.
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {access_token}"
    )

    # Primer logout: debe funcionar.
    primer_logout = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": refresh_token,
        },
        format="json",
    )

    assert primer_logout.status_code == 200

    # Segundo logout con el mismo refresh.
    segundo_logout = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": refresh_token,
        },
        format="json",
    )

    # El token ya revocado debe rechazarse.
    assert segundo_logout.status_code == 400
    assert segundo_logout.data["detail"] == "Token inválido."

    # Tampoco debe servir para renovar tokens.
    respuesta_refresh = cliente.post(
        "/api/auth/refresh/",
        {
            "refresh": refresh_token,
        },
        format="json",
    )

    assert respuesta_refresh.status_code == 401
