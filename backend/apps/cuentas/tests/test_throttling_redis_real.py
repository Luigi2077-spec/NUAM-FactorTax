
"""
Pruebas de integración con Redis real y aislado.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Para ejecutar estas pruebas:
1. Iniciar un Redis de pruebas en 127.0.0.1:6381.
2. Definir FACTORTAX_TEST_REDIS_REAL=1.
3. Ejecutar pytest.

Las pruebas se omiten por defecto para no depender
de un servicio externo en la ejecución habitual.

Nunca se conecta al Redis principal de FactorTax.
"""

import os

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
import redis

from apps.core.throttling import LimiteCorredorThrottle


HOST_PRUEBAS = "127.0.0.1"
PUERTO_PRUEBAS = 6381

VARIABLE_INTEGRACION = "FACTORTAX_TEST_REDIS_REAL"


@pytest.fixture
def redis_aislado():
    """
    Conecta exclusivamente con Redis de pruebas.

    Si la integración no fue habilitada, omite
    la prueba sin conectarse a ningún servicio.
    """

    if os.environ.get(VARIABLE_INTEGRACION) != "1":
        pytest.skip(
            "Redis real requiere "
            "FACTORTAX_TEST_REDIS_REAL=1 "
            "y un contenedor aislado en el puerto 6381."
        )

    cliente = redis.Redis(
        host=HOST_PRUEBAS,
        port=PUERTO_PRUEBAS,
        db=0,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )

    try:
        # Si se solicitó la integración, un fallo de
        # conexión debe hacer fallar la prueba.
        assert cliente.ping() is True

        yield cliente

    finally:
        cliente.close()


def crear_solicitud(jti):
    """Construye una solicitud autenticada de corredor."""

    return SimpleNamespace(
        path="/api/calificaciones/",
        method="GET",
        auth={"jti": jti},
        user=SimpleNamespace(
            is_authenticated=True,
            rol=SimpleNamespace(nombre="corredor"),
        ),
    )


def test_redis_real_limite_100_y_expiracion(redis_aislado):
    """
    Verifica el script Lua en Redis real.

    Las primeras 100 solicitudes son permitidas
    y la solicitud 101 supera el límite.
    """

    solicitud = crear_solicitud(uuid4().hex)

    clave = LimiteCorredorThrottle().obtener_clave(
        solicitud
    )

    try:
        with patch(
            "apps.core.throttling.cliente_redis",
            return_value=redis_aislado,
        ):
            for numero in range(100):
                throttle = LimiteCorredorThrottle()

                assert throttle.allow_request(
                    solicitud,
                    SimpleNamespace(),
                ), f"Falló la solicitud {numero + 1}"

            throttle = LimiteCorredorThrottle()

            assert not throttle.allow_request(
                solicitud,
                SimpleNamespace(),
            )

            assert 1 <= throttle.wait() <= 60

        assert int(redis_aislado.get(clave)) == 101
        assert 0 < redis_aislado.ttl(clave) <= 60

    finally:
        # Eliminar únicamente la clave de esta prueba.
        redis_aislado.delete(clave)


def test_redis_real_solicitudes_simultaneas(redis_aislado):
    """
    Envía 120 solicitudes concurrentes.

    Deben permitirse 100 y rechazarse 20.
    """

    solicitud = crear_solicitud(uuid4().hex)

    clave = LimiteCorredorThrottle().obtener_clave(
        solicitud
    )

    def enviar_solicitud(_):
        throttle = LimiteCorredorThrottle()

        return throttle.allow_request(
            solicitud,
            SimpleNamespace(),
        )

    try:
        with patch(
            "apps.core.throttling.cliente_redis",
            return_value=redis_aislado,
        ):
            with ThreadPoolExecutor(
                max_workers=12
            ) as executor:
                resultados = list(
                    executor.map(
                        enviar_solicitud,
                        range(120),
                    )
                )

        assert resultados.count(True) == 100
        assert resultados.count(False) == 20

        assert int(redis_aislado.get(clave)) == 120
        assert 0 < redis_aislado.ttl(clave) <= 60

    finally:
        # Nunca borrar otras claves del servidor.
        redis_aislado.delete(clave)
