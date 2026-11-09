
"""
Pruebas de duración de los tokens JWT.

Módulo: Seguridad y acceso
Proyecto: NUAM-FactorTax
Contrato: AB#82
"""

from datetime import timedelta

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_login_genera_tokens_con_duracion_correcta():
    """
    Verifica que el login genere:
    - Access token válido durante 15 minutos.
    - Refresh token válido durante 8 horas.
    """

    # Crear un rol para el usuario de prueba.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear un usuario activo.
    Usuario.objects.create_user(
        email="duracion@ejemplo.cl",
        rut="11222333-4",
        nombre="Usuario de prueba JWT",
        password="ClaveSegura123!",
        rol=rol,
    )

    # Simular una petición al login.
    cliente = APIClient()

    respuesta = cliente.post(
        "/api/auth/login/",
        {
            "email": "duracion@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    # Comprobar que la autenticación fue exitosa.
    assert respuesta.status_code == 200

    # Interpretar los tokens generados por SimpleJWT.
    access = AccessToken(respuesta.data["access"])
    refresh = RefreshToken(respuesta.data["refresh"])

    # Calcular la duración real mediante iat y exp.
    duracion_access = access["exp"] - access["iat"]
    duracion_refresh = refresh["exp"] - refresh["iat"]

    # Comparar con los requisitos del contrato.
    assert duracion_access == int(timedelta(minutes=15).total_seconds())
    assert duracion_refresh == int(timedelta(hours=8).total_seconds())
