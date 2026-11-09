
import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.mark.django_db
def test_login_correcto_devuelve_tokens_jwt():
    """
    Un usuario activo con credenciales válidas
    debe recibir access token y refresh token.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    Usuario.objects.create_user(
        email="prueba@ejemplo.cl",
        rut="12345678-9",
        nombre="Usuario de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    respuesta = cliente.post(
        "/api/auth/login/",
        {
            "email": "prueba@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta.status_code == 200
    assert "access" in respuesta.data
    assert "refresh" in respuesta.data
    assert isinstance(respuesta.data["access"], str)
    assert isinstance(respuesta.data["refresh"], str)
    assert respuesta.data["access"]
    assert respuesta.data["refresh"]


@pytest.mark.django_db
def test_login_credenciales_invalidas_mensaje_generico():
    """
    Un correo inexistente y una contraseña incorrecta
    deben producir el mismo mensaje de error.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    Usuario.objects.create_user(
        email="prueba@ejemplo.cl",
        rut="12345678-9",
        nombre="Usuario de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )

    cliente = APIClient()

    respuesta_clave_incorrecta = cliente.post(
        "/api/auth/login/",
        {
            "email": "prueba@ejemplo.cl",
            "password": "ClaveIncorrecta123!",
        },
        format="json",
    )

    respuesta_correo_inexistente = cliente.post(
        "/api/auth/login/",
        {
            "email": "noexiste@ejemplo.cl",
            "password": "ClaveIncorrecta123!",
        },
        format="json",
    )

    assert respuesta_clave_incorrecta.status_code == 401
    assert respuesta_correo_inexistente.status_code == 401

    assert (
        respuesta_clave_incorrecta.data
        == respuesta_correo_inexistente.data
    )


@pytest.mark.django_db
def test_usuario_inactivo_no_puede_iniciar_sesion():
    """
    Un usuario inactivo no debe obtener tokens JWT,
    aunque sus credenciales sean correctas.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de prueba",
    )

    usuario = Usuario.objects.create_user(
        email="inactivo@ejemplo.cl",
        rut="98765432-1",
        nombre="Usuario inactivo",
        password="ClaveSegura123!",
        rol=rol,
    )

    # Desactivar la cuenta.
    usuario.activo = False
    usuario.save(update_fields=["activo"])

    cliente = APIClient()

    respuesta = cliente.post(
        "/api/auth/login/",
        {
            "email": "inactivo@ejemplo.cl",
            "password": "ClaveSegura123!",
        },
        format="json",
    )

    assert respuesta.status_code == 401
    assert "access" not in respuesta.data
    assert "refresh" not in respuesta.data
