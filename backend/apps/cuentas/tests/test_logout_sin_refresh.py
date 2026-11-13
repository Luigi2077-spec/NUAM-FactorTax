
"""
Prueba de logout sin refresh token.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_logout_sin_refresh_responde_400():
    """
    Un usuario autenticado debe recibir HTTP 400
    si intenta cerrar sesión sin enviar refresh.
    """

    # Crear rol de prueba.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear usuario activo.
    Usuario.objects.create_user(
        email="sinrefresh@ejemplo.cl",
        rut="44555666-7",
        nombre="Usuario sin refresh",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    # Iniciar sesión para obtener un access token válido.
    respuesta_login = cliente.post(
        "/api/auth/login/",
        {
            "email": "sinrefresh@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_login.status_code == 200

    # Autenticar la solicitud de logout.
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {respuesta_login.data['access']}"
    )

    # Intentar cerrar sesión sin enviar refresh.
    respuesta_logout = cliente.post(
        "/api/auth/logout/",
        {},
        format="json",
    )

    # Debe ser un error controlado.
    assert respuesta_logout.status_code == 400
    assert respuesta_logout.data["detail"] == "Refresh token requerido."
