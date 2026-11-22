
"""
Pruebas del contrato de Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: docs/contratos/01_seguridad_jorge.md
Actividad: AB#82

Las pruebas de throttling usan Redis simulado.
"""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone

from rest_framework.settings import api_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.cuentas.bloqueo_login import ControlBloqueoLogin
from apps.cuentas.models import Rol, Usuario


@pytest.fixture
def usuario_seguridad(db):
    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={"descripcion": "Corredor de prueba"},
    )

    return Usuario.objects.create_user(
        email=f"seguridad-{identificador}@ejemplo.cl",
        rut=identificador[:10],
        nombre="Usuario de seguridad",
        password="ClaveSegura123!",
        rol=rol,
    )


@pytest.fixture
def administrador_seguridad(db):
    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="administrador",
        defaults={"descripcion": "Administrador de prueba"},
    )

    return Usuario.objects.create_user(
        email=f"admin-{identificador}@ejemplo.cl",
        rut=identificador[:10],
        nombre="Administrador de seguridad",
        password="ClaveAdminSegura123!",
        rol=rol,
    )


@pytest.fixture
def auditor_seguridad(db):
    identificador = uuid4().hex[:12]

    rol, _ = Rol.objects.get_or_create(
        nombre="auditor",
        defaults={"descripcion": "Auditor de prueba"},
    )

    return Usuario.objects.create_user(
        email=f"auditor-{identificador}@ejemplo.cl",
        rut=identificador[:10],
        nombre="Auditor de seguridad",
        password="ClaveAuditorSegura123!",
        rol=rol,
    )


def login(cliente, email, password, ip="192.0.2.80"):
    return cliente.post(
        "/api/auth/login/",
        {"email": email, "password": password},
        format="json",
        REMOTE_ADDR=ip,
    )


class RedisLuaContratoSimulado:
    """
    Simula la ejecución del script Lua de throttling.

    Mantiene un contador y una expiración
    independientes para cada clave JWT.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        assert numero_claves == 1
        assert ventana == 60

        assert "redis.call('INCR'" in script
        assert "redis.call('EXPIRE'" in script
        assert "redis.call('TTL'" in script

        self.llamadas.append(clave)

        cantidad = self.contadores.get(clave, 0) + 1
        self.contadores[clave] = cantidad

        if cantidad == 1:
            self.expiraciones[clave] = ventana

        restantes = self.expiraciones.get(clave, -1)

        if restantes <= 0:
            self.expiraciones[clave] = ventana
            restantes = ventana

        return [cantidad, restantes]


@pytest.mark.django_db
def test_cp_sec_01_bloqueo_tras_3_intentos_fallidos(
    usuario_seguridad,
):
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

        control.redis.delete(clave_bloqueo)


@pytest.mark.django_db
def test_login_exitoso_reinicia_contador(
    usuario_seguridad,
):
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
    cliente = APIClient()

    respuesta = cliente.get("/api/auth/usuarios/")

    assert respuesta.status_code == 401


@pytest.mark.django_db
def test_cp_sec_03_token_expirado_responde_401(
    administrador_seguridad,
):
    token = AccessToken.for_user(administrador_seguridad)

    token.set_exp(
        from_time=timezone.now() - timedelta(minutes=2),
        lifetime=timedelta(seconds=1),
    )

    cliente = APIClient()
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {str(token)}"
    )

    respuesta = cliente.get("/api/auth/usuarios/")

    assert respuesta.status_code == 401


@pytest.mark.django_db
def test_refresh_rota_y_no_se_puede_reutilizar(
    usuario_seguridad,
):
    cliente = APIClient()

    refresh_original = str(
        RefreshToken.for_user(usuario_seguridad)
    )

    primera = cliente.post(
        "/api/auth/refresh/",
        {"refresh": refresh_original},
        format="json",
    )

    assert primera.status_code == 200
    assert "access" in primera.data
    assert "refresh" in primera.data

    refresh_nuevo = primera.data["refresh"]

    assert refresh_nuevo != refresh_original

    segunda = cliente.post(
        "/api/auth/refresh/",
        {"refresh": refresh_original},
        format="json",
    )
    assert segunda.status_code == 401

    tercera = cliente.post(
        "/api/auth/refresh/",
        {"refresh": refresh_nuevo},
        format="json",
    )
    assert tercera.status_code == 200
    assert "access" in tercera.data


@pytest.mark.django_db
def test_logout_invalida_el_refresh_token(
    usuario_seguridad,
):
    refresh = RefreshToken.for_user(usuario_seguridad)
    access = refresh.access_token

    cliente = APIClient()
    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {str(access)}"
    )

    respuesta_logout = cliente.post(
        "/api/auth/logout/",
        {"refresh": str(refresh)},
        format="json",
    )
    assert respuesta_logout.status_code == 200

    cliente.credentials()

    respuesta_refresh = cliente.post(
        "/api/auth/refresh/",
        {"refresh": str(refresh)},
        format="json",
    )
    assert respuesta_refresh.status_code == 401


@pytest.mark.django_db
def test_cp_sec_04_auditor_no_puede_hacer_post_ni_delete(
    auditor_seguridad,
):
    cliente = APIClient()
    cliente.force_authenticate(user=auditor_seguridad)

    lectura = cliente.get("/api/calificaciones/")
    assert lectura.status_code == 200

    crear = cliente.post(
        "/api/calificaciones/",
        {},
        format="json",
    )
    assert crear.status_code == 403

    modificar = cliente.patch(
        "/api/calificaciones/999999/",
        {"descripcion": "Intento no autorizado"},
        format="json",
    )
    assert modificar.status_code == 403

    eliminar = cliente.delete(
        "/api/calificaciones/999999/"
    )
    assert eliminar.status_code == 403

    calcular = cliente.post(
        "/api/calificaciones/calcular/",
        {},
        format="json",
    )
    assert calcular.status_code == 403


@pytest.mark.django_db
def test_administrador_no_puede_ver_factores_de_corredoras(
    administrador_seguridad,
):
    cliente = APIClient()
    cliente.force_authenticate(user=administrador_seguridad)

    usuarios = cliente.get("/api/auth/usuarios/")
    assert usuarios.status_code == 200

    listado = cliente.get("/api/calificaciones/")
    assert listado.status_code == 403

    detalle = cliente.get("/api/calificaciones/999999/")
    assert detalle.status_code == 403

    calcular = cliente.post(
        "/api/calificaciones/calcular/",
        {},
        format="json",
    )
    assert calcular.status_code == 403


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
def test_politica_de_contrasenas_rechaza_claves_debiles(
    clave,
):
    with pytest.raises(ValidationError):
        validate_password(clave)


def test_contrasena_parecida_al_correo_o_rut_es_rechazada():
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
    error = RuntimeError(
        "Error en tabla usuarios_secretos "
        "ubicada en C:/servidor/base_datos/"
    )

    manejador = api_settings.EXCEPTION_HANDLER

    respuesta = manejador(
        error,
        {"view": None, "request": None},
    )

    assert respuesta is not None
    assert respuesta.status_code == 500

    mensaje = str(respuesta.data).lower()

    assert "usuarios_secretos" not in mensaje
    assert "c:/servidor" not in mensaje
    assert "runtimeerror" not in mensaje


@pytest.mark.django_db
def test_cp_sec_12_creacion_de_usuario_ignora_campos_no_permitidos(
    administrador_seguridad,
    usuario_seguridad,
):
    """
    Verifica protección contra asignación masiva
    de privilegios durante la creación de usuarios.
    """

    identificador = uuid4().hex[:10]

    cliente = APIClient()
    cliente.force_authenticate(user=administrador_seguridad)

    datos = {
        "email": f"nuevo-{identificador}@ejemplo.cl",
        "rut": identificador,
        "nombre": "Nuevo Corredor",
        "rol": "corredor",
        "password": "NuevaClaveSegura123!",
        "is_superuser": True,
        "is_staff": True,
        "activo": False,
        "corredor": 999999,
        "password_hash": "hash-falso",
    }

    respuesta = cliente.post(
        "/api/auth/usuarios/",
        datos,
        format="json",
    )

    assert respuesta.status_code == 201, respuesta.data

    usuario_creado = Usuario.objects.get(
        email=datos["email"]
    )

    assert usuario_creado.rol.nombre == "corredor"
    assert usuario_creado.is_superuser is False
    assert usuario_creado.is_staff is False
    assert usuario_creado.activo is True
    assert usuario_creado.corredor_id is None

    assert usuario_creado.check_password(datos["password"])
    assert usuario_creado.password != datos["password"]
    assert usuario_creado.password != datos["password_hash"]

    assert set(respuesta.data.keys()) == {
        "id",
        "email",
        "rut",
        "nombre",
        "rol",
    }

    assert "password" not in respuesta.data
    assert "is_superuser" not in respuesta.data
    assert "corredor" not in respuesta.data


# ---------------------------------------------------------
# Límite de 100 solicitudes por minuto por access token
# ---------------------------------------------------------

@pytest.mark.django_db
def test_limite_100_peticiones_por_minuto_por_token(
    usuario_seguridad,
):
    """
    Verifica con JWT reales y Redis simulado:

    - Primeras 100 solicitudes: HTTP 200.
    - Solicitud 101: HTTP 429.
    - Retry-After entre 1 y 60 segundos.
    - Otro token tiene un contador independiente.
    """

    redis_simulado = RedisLuaContratoSimulado()

    token_primero = AccessToken.for_user(
        usuario_seguridad
    )

    token_segundo = AccessToken.for_user(
        usuario_seguridad
    )

    assert token_primero["jti"] != token_segundo["jti"]

    cliente = APIClient()

    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {str(token_primero)}"
    )

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        for numero in range(100):
            respuesta = cliente.get(
                "/api/calificaciones/"
            )

            assert respuesta.status_code == 200, (
                f"Solicitud {numero + 1}: "
                f"HTTP {respuesta.status_code}"
            )

        respuesta_101 = cliente.get(
            "/api/calificaciones/"
        )

        assert respuesta_101.status_code == 429
        assert "Retry-After" in respuesta_101

        segundos = int(respuesta_101["Retry-After"])
        assert 1 <= segundos <= 60

        # Cambiar a otro access token válido.
        cliente.credentials(
            HTTP_AUTHORIZATION=f"Bearer {str(token_segundo)}"
        )

        respuesta_token_nuevo = cliente.get(
            "/api/calificaciones/"
        )

        assert respuesta_token_nuevo.status_code == 200

    # Se generaron exactamente dos claves independientes.
    assert len(redis_simulado.contadores) == 2

    cantidades = sorted(
        redis_simulado.contadores.values()
    )

    assert cantidades == [1, 101]

    assert len(redis_simulado.llamadas) == 102

    for segundos_ttl in redis_simulado.expiraciones.values():
        assert segundos_ttl == 60


# ---------------------------------------------------------
# GET /api/auth/usuarios/
# ---------------------------------------------------------

@pytest.mark.django_db
def test_administrador_puede_listar_usuarios(
    administrador_seguridad,
    usuario_seguridad,
):
    cliente = APIClient()
    cliente.force_authenticate(
        user=administrador_seguridad
    )

    respuesta = cliente.get("/api/auth/usuarios/")

    assert respuesta.status_code == 200
    assert isinstance(respuesta.data, list)

    correos = [
        usuario["email"]
        for usuario in respuesta.data
    ]

    assert administrador_seguridad.email in correos
    assert usuario_seguridad.email in correos

    campos_permitidos = {
        "id",
        "email",
        "rut",
        "nombre",
        "rol",
    }

    for usuario in respuesta.data:
        assert set(usuario.keys()) == campos_permitidos
        assert "password" not in usuario
        assert "password_hash" not in usuario
        assert "is_superuser" not in usuario


@pytest.mark.django_db
def test_corredor_no_puede_listar_usuarios(
    usuario_seguridad,
):
    cliente = APIClient()
    cliente.force_authenticate(user=usuario_seguridad)

    respuesta = cliente.get("/api/auth/usuarios/")
    assert respuesta.status_code == 403


@pytest.mark.django_db
def test_anonimo_no_puede_listar_usuarios():
    cliente = APIClient()

    respuesta = cliente.get("/api/auth/usuarios/")

    assert respuesta.status_code == 401
