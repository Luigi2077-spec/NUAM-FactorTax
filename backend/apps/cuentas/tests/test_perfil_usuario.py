"""
Pruebas del endpoint de perfil autenticado.

GET /api/auth/me/
"""

import pytest

from rest_framework.test import APIClient

from apps.cuentas.models import (
    Rol,
    Usuario,
)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "nombre_rol",
    [
        "corredor",
        "auditor",
    ],
)
def test_perfil_devuelve_rol_autenticado(nombre_rol):
    rol, _ = Rol.objects.get_or_create(
        nombre=nombre_rol,
        defaults={
            "descripcion": f"Rol {nombre_rol}",
        },
    )

    usuario = Usuario.objects.create_user(
        email=f"{nombre_rol}@prueba.local",
        rut=(
            "11111111-1"
            if nombre_rol == "corredor"
            else "22222222-2"
        ),
        nombre=f"Usuario {nombre_rol}",
        password="ClavePruebaTemporal123!",
        rol=rol,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario,
    )

    respuesta = cliente.get(
        "/api/auth/me/",
    )

    assert respuesta.status_code == 200

    assert respuesta.data["id"] == usuario.pk
    assert respuesta.data["email"] == usuario.email
    assert respuesta.data["nombre"] == usuario.nombre
    assert respuesta.data["rol"] == nombre_rol

    assert "password" not in respuesta.data
    assert "access" not in respuesta.data
    assert "refresh" not in respuesta.data


@pytest.mark.django_db
def test_perfil_rechaza_usuario_sin_autenticacion():
    cliente = APIClient()

    respuesta = cliente.get(
        "/api/auth/me/",
    )

    assert respuesta.status_code in (401, 403)