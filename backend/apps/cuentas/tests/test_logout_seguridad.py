
"""
Pruebas de seguridad del logout JWT.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_usuario_no_puede_invalidar_refresh_de_otro_usuario():
    """
    Un usuario autenticado no puede invalidar
    el refresh token perteneciente a otro usuario.
    """

    # Crear el rol necesario para ambos usuarios.
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    # Crear usuario A.
    Usuario.objects.create_user(
        email="usuarioa@ejemplo.cl",
        rut="11111111-1",
        nombre="Usuario A",
        password="ClaveSegura123!",
        rol=rol,
    )

    # Crear usuario B.
    Usuario.objects.create_user(
        email="usuariob@ejemplo.cl",
        rut="22222222-2",
        nombre="Usuario B",
        password="ClaveSegura456!",
        rol=rol,
    )

    cliente = APIClient()

    # Login del usuario A.
    respuesta_a = cliente.post(
        "/api/auth/login/",
        {
            "email": "usuarioa@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta_a.status_code == 200

    # Login del usuario B.
    respuesta_b = cliente.post(
        "/api/auth/login/",
        {
            "email": "usuariob@ejemplo.cl",
            "password": "ClaveSegura456!",
        },
        format="json",
    )

    assert respuesta_b.status_code == 200

    # Autenticarse como A.
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {respuesta_a.data['access']}"
    )

    # A intenta invalidar el refresh de B.
    respuesta_logout = cliente.post(
        "/api/auth/logout/",
        {
            "refresh": respuesta_b.data["refresh"],
        },
        format="json",
    )

    # La operación debe ser rechazada.
    assert respuesta_logout.status_code == 400

    # Comprobar que el refresh de B sigue siendo válido.
    respuesta_refresh_b = cliente.post(
        "/api/auth/refresh/",
        {
            "refresh": respuesta_b.data["refresh"],
        },
        format="json",
    )

    assert respuesta_refresh_b.status_code == 200
