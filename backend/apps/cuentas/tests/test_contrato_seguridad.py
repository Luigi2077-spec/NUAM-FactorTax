
"""
Pruebas del contrato de Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: docs/contratos/01_seguridad_jorge.md
Actividad: AB#82

Los controles del contrato se ejecutan junto con sus pruebas específicas.
"""

from datetime import timedelta
from uuid import uuid4

import pytest

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from apps.core.throttling import CorredorPorTokenThrottle, RedisNoDisponible
from apps.cuentas.bloqueo_login import ControlBloqueoLogin
from apps.cuentas.models import Rol, Usuario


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


def test_cp_sec_02_endpoint_protegido_sin_token_responde_401():
    respuesta = APIClient().get("/api/calificaciones/")
    assert respuesta.status_code == 401


@pytest.mark.django_db
def test_cp_sec_03_token_expirado_responde_401(usuario_seguridad):
    token = AccessToken.for_user(usuario_seguridad)
    token.set_exp(lifetime=timedelta(seconds=-60))
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION="Bearer " + str(token))

    respuesta = cliente.get("/api/calificaciones/")
    assert respuesta.status_code == 401


@pytest.mark.django_db
def test_cp_sec_04_auditor_no_puede_hacer_post_ni_delete():
    rol, _ = Rol.objects.get_or_create(
        nombre="auditor",
        defaults={"descripcion": "Auditor de prueba"},
    )
    usuario = Usuario.objects.create_user(
        email=f"auditor-{uuid4().hex}@ejemplo.cl",
        rut=uuid4().hex[:10],
        nombre="Auditor de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )
    cliente = APIClient()
    cliente.force_authenticate(user=usuario)

    assert cliente.post("/api/calificaciones/", {}, format="json").status_code == 403
    assert cliente.delete("/api/calificaciones/1/").status_code == 403


@pytest.mark.django_db
def test_administrador_no_puede_ver_factores_de_corredoras():
    rol, _ = Rol.objects.get_or_create(
        nombre="administrador",
        defaults={"descripcion": "Administrador de prueba"},
    )
    usuario = Usuario.objects.create_user(
        email=f"admin-{uuid4().hex}@ejemplo.cl",
        rut=uuid4().hex[:10],
        nombre="Administrador de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )
    cliente = APIClient()
    cliente.force_authenticate(user=usuario)

    assert cliente.get("/api/calificaciones/").status_code == 403
    assert cliente.get("/api/calificaciones/1/").status_code == 403
    assert cliente.post("/api/calificaciones/calcular/", {}, format="json").status_code == 403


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


def test_cp_sec_10_error_500_no_filtra_informacion():
    secreto = "password-secreto tabla_usuario /ruta/interna"

    class ErrorInterno(APIException):
        status_code = 500

    class VistaFalla(APIView):
        authentication_classes = []
        permission_classes = [AllowAny]

        def get(self, request):
            raise ErrorInterno(secreto)

    respuesta = VistaFalla.as_view()(APIRequestFactory().get("/api/prueba-error/"))
    assert respuesta.status_code == 500
    assert respuesta.data == {"detail": "Error interno del servidor."}
    assert secreto not in str(respuesta.data)


@pytest.mark.django_db
def test_cp_sec_12_creacion_de_usuario_rechaza_campos_no_permitidos():
    rol, _ = Rol.objects.get_or_create(
        nombre="administrador",
        defaults={"descripcion": "Administrador de prueba"},
    )
    admin = Usuario.objects.create_user(
        email=f"admin-{uuid4().hex}@ejemplo.cl",
        rut=uuid4().hex[:10],
        nombre="Administrador de prueba",
        password="ClaveSegura123!",
        rol=rol,
    )
    cliente = APIClient()
    cliente.force_authenticate(user=admin)

    for campo in ("corredor", "id_corredor", "is_staff"):
        respuesta = cliente.post(
            "/api/auth/usuarios/",
            {
                "email": f"nuevo-{campo}-{uuid4().hex}@ejemplo.cl",
                "rut": uuid4().hex[:10],
                "nombre": "Usuario nuevo",
                "rol": "corredor",
                "password": "ClaveSegura123!",
                campo: 1,
            },
            format="json",
        )
        assert respuesta.status_code == 400
        assert "Campos no permitidos" in str(respuesta.data)


def test_limite_100_peticiones_por_minuto_por_token(monkeypatch):
    class RedisEnMemoria:
        def __init__(self):
            self.total = 0

        def eval(self, script, num_keys, clave, ventana):
            self.total += 1
            return self.total

        def ttl(self, clave):
            return 60

    redis = RedisEnMemoria()
    monkeypatch.setattr("apps.core.throttling.cliente_redis", lambda: redis)
    throttle = CorredorPorTokenThrottle()
    request = type("Request", (), {"auth": "token-prueba"})()

    assert all(throttle.allow_request(request, None) for _ in range(100))
    assert throttle.allow_request(request, None) is False
    assert throttle.wait() == 60


def test_limite_falla_cerrado_si_redis_no_esta_disponible(monkeypatch):
    class RedisCaido:
        def eval(self, *args):
            raise RedisConnectionError("sin conexión")

    monkeypatch.setattr("apps.core.throttling.cliente_redis", lambda: RedisCaido())
    throttle = CorredorPorTokenThrottle()
    request = type("Request", (), {"auth": "token-prueba"})()

    with pytest.raises(RedisNoDisponible):
        throttle.allow_request(request, None)
