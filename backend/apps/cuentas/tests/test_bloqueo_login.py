
"""
Pruebas de protección contra fuerza bruta.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82

Requisitos:
- Tres fallos del mismo correo e IP en 15 minutos.
- Bloqueo temporal mediante Redis.
- Respuesta HTTP 429 y Retry-After.
- Reiniciar contador después de un login correcto.
- Mensajes genéricos de autenticación.
"""

from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


@pytest.fixture
def usuario_login(db):
    """
    Crea un usuario diferente para cada prueba,
    evitando reutilizar contadores de Redis.
    """

    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={"descripcion": "Corredor de prueba"},
    )

    password = "ClaveSegura123!"

    usuario = Usuario.objects.create_user(
        email=f"prueba-{identificador}@ejemplo.cl",
        rut=f"{identificador[:10]}",
        nombre="Usuario de prueba",
        password=password,
        rol=rol,
    )

    return usuario, password


def iniciar_sesion(cliente, email, password, ip="192.0.2.10"):
    """
    Envía una solicitud real al endpoint JWT.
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
def test_tercer_intento_fallido_activa_bloqueo(usuario_login):
    usuario, _ = usuario_login
    cliente = APIClient()

    for _ in range(2):
        respuesta = iniciar_sesion(
            cliente,
            usuario.email,
            "PasswordIncorrecta123!",
        )

        assert respuesta.status_code == 401

    respuesta = iniciar_sesion(
        cliente,
        usuario.email,
        "PasswordIncorrecta123!",
    )

    assert respuesta.status_code == 429
    assert "Retry-After" in respuesta
    assert int(respuesta["Retry-After"]) > 0


@pytest.mark.django_db
def test_bloqueo_impide_login_con_password_correcta(usuario_login):
    usuario, password = usuario_login
    cliente = APIClient()

    for _ in range(3):
        iniciar_sesion(
            cliente,
            usuario.email,
            "PasswordIncorrecta123!",
        )

    respuesta = iniciar_sesion(
        cliente,
        usuario.email,
        password,
    )

    assert respuesta.status_code == 429
    assert "access" not in respuesta.data
    assert "refresh" not in respuesta.data


@pytest.mark.django_db
def test_login_exitoso_reinicia_contador(usuario_login):
    usuario, password = usuario_login
    cliente = APIClient()

    for _ in range(2):
        respuesta = iniciar_sesion(
            cliente,
            usuario.email,
            "PasswordIncorrecta123!",
        )
        assert respuesta.status_code == 401

    respuesta_correcta = iniciar_sesion(
        cliente,
        usuario.email,
        password,
    )

    assert respuesta_correcta.status_code == 200
    assert "access" in respuesta_correcta.data

    # Después del login correcto, el contador vuelve a cero.
    for _ in range(2):
        respuesta = iniciar_sesion(
            cliente,
            usuario.email,
            "PasswordIncorrecta123!",
        )
        assert respuesta.status_code == 401

    respuesta_final = iniciar_sesion(
        cliente,
        usuario.email,
        "PasswordIncorrecta123!",
    )

    assert respuesta_final.status_code == 429


@pytest.mark.django_db
def test_bloqueo_es_independiente_por_ip(usuario_login):
    usuario, password = usuario_login
    cliente = APIClient()

    ip_bloqueada = "192.0.2.20"
    ip_diferente = "192.0.2.21"

    for _ in range(3):
        iniciar_sesion(
            cliente,
            usuario.email,
            "PasswordIncorrecta123!",
            ip=ip_bloqueada,
        )

    respuesta = iniciar_sesion(
        cliente,
        usuario.email,
        password,
        ip=ip_diferente,
    )

    assert respuesta.status_code == 200
    assert "access" in respuesta.data


@pytest.mark.django_db
def test_login_no_revela_si_correo_existe(usuario_login):
    usuario, _ = usuario_login
    cliente = APIClient()

    respuesta_existente = iniciar_sesion(
        cliente,
        usuario.email,
        "PasswordIncorrecta123!",
        ip="192.0.2.30",
    )

    respuesta_inexistente = iniciar_sesion(
        cliente,
        f"inexistente-{uuid4().hex[:12]}@ejemplo.cl",
        "PasswordIncorrecta123!",
        ip="192.0.2.30",
    )

    assert respuesta_existente.status_code == 401
    assert respuesta_inexistente.status_code == 401
    assert respuesta_existente.data == respuesta_inexistente.data
