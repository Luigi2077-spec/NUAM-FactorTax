
"""
Pruebas de renovación de tokens JWT.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_refresh_rota_e_invalida_token_anterior():
    """
    Comprueba que:
    1. El login entregue un refresh token.
    2. El refresh genere nuevos tokens.
    3. El refresh original no pueda reutilizarse.
    """

    # Crear un rol de prueba.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear un usuario activo.
    Usuario.objects.create_user(
        email="refresh@ejemplo.cl",
        rut="22333444-5",
        nombre="Usuario de prueba Refresh",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    # Paso 1: iniciar sesión.
    respuesta_login = cliente.post(
        "/api/auth/login/",
        {
            "email": "refresh@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_login.status_code == 200

    refresh_original = respuesta_login.data["refresh"]

    # Paso 2: utilizar el refresh token original.
    respuesta_refresh = cliente.post(
        "/api/auth/refresh/",
        {
            "refresh": refresh_original,
        },
        format="json",
    )

    # Debe entregar nuevos tokens.
    assert respuesta_refresh.status_code == 200
    assert "access" in respuesta_refresh.data
    assert "refresh" in respuesta_refresh.data

    refresh_nuevo = respuesta_refresh.data["refresh"]

    # Comprobar que se generó un refresh diferente.
    assert refresh_nuevo != refresh_original

    # Paso 3: intentar reutilizar el refresh original.
    respuesta_reutilizacion = cliente.post(
        "/api/auth/refresh/",
        {
            "refresh": refresh_original,
        },
        format="json",
    )

    # El token original debe haber sido invalidado.
    assert respuesta_reutilizacion.status_code == 401
