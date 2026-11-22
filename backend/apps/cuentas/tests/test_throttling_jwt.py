
"""
Pruebas de integración JWT y fallos de Redis.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso

Redis se simula mediante eval() para no modificar
contadores reales ni servicios compartidos.
"""

from unittest.mock import patch
from uuid import uuid4

import pytest
from redis.exceptions import RedisError

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.cuentas.models import Rol, Usuario


class RedisLuaSimulado:
    """
    Simula la ejecución del script Lua en Redis.

    Mantiene contadores independientes por token
    y asigna una expiración de 60 segundos.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        """Simula la operación Redis EVAL."""

        assert numero_claves == 1
        assert ventana == 60

        assert "redis.call('INCR'" in script
        assert "redis.call('EXPIRE'" in script
        assert "redis.call('TTL'" in script

        self.llamadas.append(
            (numero_claves, clave, ventana)
        )

        cantidad = self.contadores.get(clave, 0) + 1
        self.contadores[clave] = cantidad

        if cantidad == 1:
            self.expiraciones[clave] = ventana

        restantes = self.expiraciones.get(clave, -1)

        if restantes <= 0:
            self.expiraciones[clave] = ventana
            restantes = ventana

        return [cantidad, restantes]

    def ttl(self, clave):
        return self.expiraciones.get(clave, -2)


class RedisConFallo:
    """
    Simula una caída de Redis al ejecutar Lua.
    """

    def eval(self, script, numero_claves, clave, ventana):
        raise RedisError("Redis no disponible")


@pytest.fixture
def corredor_jwt(db):
    """Crea un corredor independiente para cada prueba."""

    identificador = uuid4().hex[:10]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={
            "descripcion": "Corredor de prueba"
        },
    )

    return Usuario.objects.create_user(
        email=f"jwt-{identificador}@ejemplo.cl",
        rut=identificador,
        nombre="Corredor JWT",
        password="ClaveSegura123!",
        rol=rol,
    )


def cliente_con_jwt(usuario):
    """
    Crea un cliente HTTP con JWT real.

    El token se envía mediante:
    Authorization: Bearer <token>
    """

    token = AccessToken.for_user(usuario)

    cliente = APIClient()

    cliente.credentials(
        HTTP_AUTHORIZATION=f"Bearer {str(token)}"
    )

    return cliente


@pytest.mark.django_db
def test_jwt_real_solicitud_101_responde_429(corredor_jwt):
    """
    Las primeras 100 solicitudes están permitidas.

    La solicitud 101 debe recibir HTTP 429
    y la cabecera Retry-After.
    """

    redis_simulado = RedisLuaSimulado()

    cliente = cliente_con_jwt(corredor_jwt)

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

        respuesta = cliente.get(
            "/api/calificaciones/"
        )

    assert respuesta.status_code == 429
    assert "Retry-After" in respuesta
    assert int(respuesta["Retry-After"]) > 0

    assert len(redis_simulado.contadores) == 1

    clave = next(iter(redis_simulado.contadores))

    assert redis_simulado.contadores[clave] == 101
    assert redis_simulado.ttl(clave) == 60
    assert len(redis_simulado.llamadas) == 101


@pytest.mark.django_db
def test_fallo_redis_responde_503_sin_exponer_detalles(
    corredor_jwt,
):
    """
    Cuando falla Redis:
    - No se permite omitir el límite.
    - El servidor responde HTTP 503.
    - No se revelan detalles técnicos.
    """

    cliente = cliente_con_jwt(corredor_jwt)

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=RedisConFallo(),
    ):
        respuesta = cliente.get(
            "/api/calificaciones/"
        )

    assert respuesta.status_code == 503

    mensaje = str(respuesta.data).lower()

    assert "redis no disponible" not in mensaje
    assert "traceback" not in mensaje
    assert "rediserror" not in mensaje

    assert respuesta.data["detail"] == (
        "Servicio temporalmente no disponible."
    )
