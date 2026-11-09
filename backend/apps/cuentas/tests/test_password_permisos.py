
"""
Pruebas de autorización para la creación de usuarios.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.fixture
def corredor(db):
    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    return Usuario.objects.create_user(
        email="corredorpermisos@ejemplo.cl",
        rut="44555666-7",
        nombre="Corredor Permisos",
        password="ClaveSegura123!",
        rol=rol,
    )


@pytest.mark.django_db
def test_corredor_no_puede_crear_usuarios(corredor):
    """
    Un corredor autenticado no puede crear usuarios.
    """

    cliente = APIClient()
    cliente.force_authenticate(user=corredor)

    respuesta = cliente.post(
        "/api/auth/usuarios/",
        {
            "email": "nuevo@ejemplo.cl",
            "rut": "55666777-8",
            "nombre": "Nuevo Usuario",
            "rol": "corredor",
            "password": "NuevaClaveSegura123!",
        },
        format="json",
    )

    assert respuesta.status_code == 403

    assert not Usuario.objects.filter(
        email="nuevo@ejemplo.cl"
    ).exists()


@pytest.mark.django_db
def test_anonimo_no_puede_crear_usuarios():
    """
    Un usuario no autenticado no puede crear cuentas.
    """

    cliente = APIClient()

    respuesta = cliente.post(
        "/api/auth/usuarios/",
        {
            "email": "nuevo@ejemplo.cl",
            "rut": "55666777-8",
            "nombre": "Nuevo Usuario",
            "rol": "corredor",
            "password": "NuevaClaveSegura123!",
        },
        format="json",
    )

    assert respuesta.status_code == 401

    assert not Usuario.objects.filter(
        email="nuevo@ejemplo.cl"
    ).exists()
