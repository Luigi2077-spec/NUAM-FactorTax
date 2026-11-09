
"""
Prueba de logout con refresh token inválido.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_logout_con_refresh_invalido_responde_400():
    """
    Un usuario autenticado no puede cerrar sesión
    utilizando un refresh token inválido.
    """

    # Crear rol de prueba.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear usuario activo.
    Usuario.objects.create_user(
        email="tokeninvalido@ejemplo.cl",
        rut="55666777-8",
        nombre="Usuario token inválido",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    # Obtener un access token mediante login.
    respuesta_login = cliente.post(
        "/api/auth/login/",
        {
            "email": "tokeninvalido@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_login.status_code == 200

    # Autenticarse con un access token válido.
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {respuesta_login.data['access']}"
    )

    # Enviar un refresh token inventado.
    respuesta_logout = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": "token_invalido_de_prueba",
        },
        format="json",
    )

    # El servidor debe rechazarlo de forma controlada.
    assert respuesta_logout.status_code == 400
    assert respuesta_logout.data["detail"] == "Token inválido."
