
"""
Pruebas de autenticación JWT.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso

Cada prueba utiliza correos únicos para evitar
colisiones con los contadores persistentes de Redis.

No elimina claves ni modifica la configuración
de seguridad del sistema.
"""

from uuid import uuid4

import pytest
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario
from apps.cuentas.views import LoginTokenObtainPairSerializer


@pytest.fixture
def usuario_login(db):
    """
    Crea un usuario independiente por prueba.

    El correo y el RUT son únicos para evitar
    interferencias entre ejecuciones.
    """

    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={
            "descripcion": "Corredor de prueba",
        },
    )

    email = f"login-{identificador}@ejemplo.cl"
    password = "ClaveSegura123!"

    usuario = Usuario.objects.create_user(
        email=email,
        rut=identificador[:10],
        nombre="Usuario de prueba",
        password=password,
        rol=rol,
    )

    return usuario, password


def solicitar_login(
    cliente,
    email,
    password,
    ip="192.0.2.90",
):
    """
    Envía una petición al endpoint real de login.
    """

    return cliente.post(
        "/api/auth/login/",
        {
            "email": email,
            "password": password,
        },
        format="json",
        REMOTE_ADDR=ip,
    )


@pytest.mark.django_db
def test_login_correcto_devuelve_tokens_jwt(
    usuario_login,
):
    """
    Un usuario activo con credenciales válidas
    debe recibir access y refresh token.
    """

    usuario, password = usuario_login

    cliente = APIClient()

    respuesta = solicitar_login(
        cliente,
        usuario.email,
        password,
    )

    assert respuesta.status_code == 200

    assert "access" in respuesta.data
    assert "refresh" in respuesta.data

    assert isinstance(respuesta.data["access"], str)
    assert isinstance(respuesta.data["refresh"], str)

    assert respuesta.data["access"]
    assert respuesta.data["refresh"]


@pytest.mark.django_db
def test_login_credenciales_invalidas_mensaje_generico(
    usuario_login,
):
    """
    Un correo inexistente y una contraseña incorrecta
    deben producir el mismo mensaje de error.

    Ambos correos son únicos para evitar contadores
    persistentes de ejecuciones anteriores.
    """

    usuario, _ = usuario_login

    cliente = APIClient()

    respuesta_clave_incorrecta = solicitar_login(
        cliente,
        usuario.email,
        "ClaveIncorrecta123!",
        ip="192.0.2.91",
    )

    correo_inexistente = (
        f"noexiste-{uuid4().hex[:12]}@ejemplo.cl"
    )

    respuesta_correo_inexistente = solicitar_login(
        cliente,
        correo_inexistente,
        "ClaveIncorrecta123!",
        ip="192.0.2.91",
    )

    assert respuesta_clave_incorrecta.status_code == 401
    assert respuesta_correo_inexistente.status_code == 401

    assert (
        respuesta_clave_incorrecta.data
        == respuesta_correo_inexistente.data
    )

    assert "access" not in respuesta_clave_incorrecta.data
    assert "refresh" not in respuesta_clave_incorrecta.data


@pytest.mark.django_db
def test_usuario_inactivo_no_puede_iniciar_sesion(
    usuario_login,
):
    """
    Un usuario inactivo no debe obtener tokens JWT,
    aunque sus credenciales sean correctas.
    """

    usuario, password = usuario_login

    usuario.activo = False
    usuario.save(update_fields=["activo"])

    cliente = APIClient()

    respuesta = solicitar_login(
        cliente,
        usuario.email,
        password,
        ip="192.0.2.92",
    )

    assert respuesta.status_code == 401

    assert "access" not in respuesta.data
    assert "refresh" not in respuesta.data


def test_campos_login_limitan_correo_y_password():
    serializer = LoginTokenObtainPairSerializer()

    assert serializer.fields["email"].max_length == 254
    assert serializer.fields["email"].run_validation("a" * 254)
    with pytest.raises(ValidationError):
        serializer.fields["email"].run_validation("a" * 255)

    assert serializer.fields["password"].max_length == 128
    assert len(serializer.fields["password"].run_validation("x" * 128)) == 128
    with pytest.raises(ValidationError):
        serializer.fields["password"].run_validation("x" * 129)
