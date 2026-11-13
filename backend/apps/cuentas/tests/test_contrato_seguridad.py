
"""
Pruebas del contrato de Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: docs/contratos/01_seguridad_jorge.md
Actividad: AB#82

Los casos implementados se ejecutan normalmente.
Los demás permanecen pendientes según el contrato.
"""

from uuid import uuid4

import pytest

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.cuentas.bloqueo_login import ControlBloqueoLogin
from apps.cuentas.models import Rol, Usuario


PENDIENTE = "Pendiente de implementar (ver contrato)"


@pytest.fixture
def usuario_seguridad(db):
    """Crea un usuario independiente para cada prueba."""

    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={"descripcion": "Corredor de prueba"},
    )

    usuario = Usuario.objects.create_user(
        email=f"seguridad-{identificador}@ejemplo.cl",
        rut=identificador[:10],
        nombre="Usuario de seguridad",
        password="ClaveSegura123!",
        rol=rol,
    )

    return usuario


def login(cliente, email, password, ip="192.0.2.80"):
    """Realiza una solicitud real de autenticación."""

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
def test_cp_sec_01_bloqueo_tras_3_intentos_fallidos(
    usuario_seguridad,
):
    """El tercer intento fallido activa HTTP 429."""

    cliente = APIClient()

    for _ in range(2):
        respuesta = login(
            cliente,
            usuario_seguridad.email,
            "ClaveIncorrecta123!",
        )

        assert respuesta.status_code == 401

    respuesta = login(
        cliente,
        usuario_seguridad.email,
        "ClaveIncorrecta123!",
    )

    assert respuesta.status_code == 429
    assert "Retry-After" in respuesta
    assert int(respuesta["Retry-After"]) > 0


@pytest.mark.django_db
def test_bloqueo_se_duplica_en_bloqueos_consecutivos(
    usuario_seguridad,
):
    """
    Comprueba bloqueos de 60, 120 y 240 segundos.

    Se simula la expiración eliminando únicamente
    la clave de bloqueo de este usuario de prueba.
    """

    cliente = APIClient()
    control = ControlBloqueoLogin()

    email = usuario_seguridad.email
    ip = "192.0.2.81"

    clave_bloqueo, _, _ = control._claves(email, ip)

    for duracion_esperada in (60, 120, 240):
        for intento in range(3):
            respuesta = login(
                cliente,
                email,
                "ClaveIncorrecta123!",
                ip=ip,
            )

            if intento < 2:
                assert respuesta.status_code == 401

        assert respuesta.status_code == 429

        tiempo = int(respuesta["Retry-After"])

        assert 1 <= tiempo <= duracion_esperada

        tiempo_redis = control.redis.ttl(clave_bloqueo)

        assert 1 <= tiempo_redis <= duracion_esperada

        # Simular que el bloqueo expiró.
        # No usar FLUSHDB ni borrar claves de otros módulos.
        control.redis.delete(clave_bloqueo)


@pytest.mark.django_db
def test_login_exitoso_reinicia_contador(
    usuario_seguridad,
):
    """El login correcto reinicia el contador de fallos."""

    cliente = APIClient()

    email = usuario_seguridad.email
    ip = "192.0.2.82"

    for _ in range(2):
        respuesta = login(
            cliente,
            email,
            "ClaveIncorrecta123!",
            ip,
        )

        assert respuesta.status_code == 401

    respuesta_correcta = login(
        cliente,
        email,
        "ClaveSegura123!",
        ip,
    )

    assert respuesta_correcta.status_code == 200

    for _ in range(2):
        respuesta = login(
            cliente,
            email,
            "ClaveIncorrecta123!",
            ip,
        )

        assert respuesta.status_code == 401

    respuesta_final = login(
        cliente,
        email,
        "ClaveIncorrecta123!",
        ip,
    )

    assert respuesta_final.status_code == 429


@pytest.mark.django_db
def test_mensaje_de_login_es_generico(
    usuario_seguridad,
):
    """No revelar si el correo existe."""

    cliente = APIClient()

    respuesta_existente = login(
        cliente,
        usuario_seguridad.email,
        "ClaveIncorrecta123!",
        ip="192.0.2.83",
    )

    respuesta_inexistente = login(
        cliente,
        f"inexistente-{uuid4().hex}@ejemplo.cl",
        "ClaveIncorrecta123!",
        ip="192.0.2.83",
    )

    assert respuesta_existente.status_code == 401
    assert respuesta_inexistente.status_code == 401

    assert respuesta_existente.data == respuesta_inexistente.data


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_02_endpoint_protegido_sin_token_responde_401():
    """Petición sin cabecera Bearer -> 401."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_03_token_expirado_responde_401():
    """Access token expirado -> 401."""


@pytest.mark.skip(reason=PENDIENTE)
def test_refresh_rota_y_no_se_puede_reutilizar():
    """Un refresh token no debe reutilizarse."""


@pytest.mark.skip(reason=PENDIENTE)
def test_logout_invalida_el_refresh_token():
    """Después del logout, el refresh no sirve."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_04_auditor_no_puede_hacer_post_ni_delete():
    """Auditor no puede modificar información."""


@pytest.mark.skip(reason=PENDIENTE)
def test_administrador_no_puede_ver_factores_de_corredoras():
    """Restricciones entre administradores y corredoras."""


@pytest.mark.parametrize(
    "clave",
    [
        "corta1A!",
        "sinmayusculas123!",
        "SINMINUSCULAS123!",
        "SinNumeros!!!!!!",
        "SinSimbolos1234A",
        "Password12345!",
    ],
)
def test_politica_de_contrasenas_rechaza_claves_debiles(clave):
    """Validación de la política completa de Django."""

    with pytest.raises(ValidationError):
        validate_password(clave)


def test_contrasena_parecida_al_correo_o_rut_es_rechazada():
    """Rechazar contraseñas similares a los datos del usuario."""

    usuario = Usuario(
        email="mipasswordmuyseguro@ejemplo.cl",
        rut="12345678-5",
        nombre="Usuario de prueba",
    )

    with pytest.raises(ValidationError):
        validate_password(
            "MiPasswordMuySeguro123!",
            user=usuario,
        )


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_10_error_500_no_filtra_informacion():
    """No exponer trazas ni información interna."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_12_creacion_de_usuario_ignora_campos_no_permitidos():
    """Impedir la asignación indebida de campos."""


@pytest.mark.skip(reason=PENDIENTE)
def test_limite_100_peticiones_por_minuto_por_token():
    """La petición 101 en un minuto responde 429."""
