
"""
Pruebas del límite de peticiones de Seguridad.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Comprueba el límite de 100 solicitudes por minuto
y la separación de contadores por token.

Redis se simula para no afectar servicios compartidos.
"""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from apps.core.throttling import LimiteCorredorThrottle


class RedisLuaSimulado:
    """
    Simula la ejecución del script Lua del throttling.

    La operación eval() representa el incremento
    y la asignación de expiración de forma conjunta.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        """
        Simula el resultado de Redis EVAL.
        """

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


def crear_request(
    token="token-prueba-1",
    rol="corredor",
    ruta="/api/calificaciones/",
    metodo="GET",
):
    """
    Construye una solicitud simulada.
    """

    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre=rol),
    )

    return SimpleNamespace(
        user=usuario,
        auth={"jti": token},
        path=ruta,
        method=metodo,
    )


def test_corredor_tiene_limite_de_100_peticiones():
    """
    Las primeras 100 solicitudes se permiten.

    La solicitud número 101 debe rechazarse.
    """

    redis_simulado = RedisLuaSimulado()
    solicitud = crear_request()
    vista = SimpleNamespace()

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        for _ in range(100):
            throttle = LimiteCorredorThrottle()

            assert throttle.allow_request(
                solicitud,
                vista,
            )

        throttle = LimiteCorredorThrottle()

        assert not throttle.allow_request(
            solicitud,
            vista,
        )

        assert throttle.wait() > 0

    assert len(redis_simulado.contadores) == 1

    clave = next(iter(redis_simulado.contadores))

    assert redis_simulado.contadores[clave] == 101
    assert redis_simulado.ttl(clave) == 60
    assert len(redis_simulado.llamadas) == 101


@pytest.mark.parametrize(
    "ruta,metodo",
    [
        ("/api/auth/login/", "POST"),
        ("/api/auth/usuarios/", "GET"),
        ("/api/cargas/previsualizar/", "POST"),
        ("/api/auditoria/", "GET"),
        ("/api/calificaciones/", "POST"),
    ],
)
def test_no_limita_endpoints_fuera_de_alcance(
    ruta,
    metodo,
):
    """
    Los endpoints excluidos no consumen el contador.
    """

    redis_simulado = RedisLuaSimulado()

    solicitud = crear_request(
        ruta=ruta,
        metodo=metodo,
    )

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        throttle = LimiteCorredorThrottle()

        assert throttle.allow_request(
            solicitud,
            SimpleNamespace(),
        )

    assert redis_simulado.contadores == {}
    assert redis_simulado.llamadas == []


def test_tokens_distintos_tienen_contadores_independientes():
    """
    Cada access token debe mantener
    su propio contador.
    """

    redis_simulado = RedisLuaSimulado()
    vista = SimpleNamespace()

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        for _ in range(100):
            throttle = LimiteCorredorThrottle()

            assert throttle.allow_request(
                crear_request(token="token-A"),
                vista,
            )

        throttle = LimiteCorredorThrottle()

        assert not throttle.allow_request(
            crear_request(token="token-A"),
            vista,
        )

        throttle = LimiteCorredorThrottle()

        assert throttle.allow_request(
            crear_request(token="token-B"),
            vista,
        )

    assert len(redis_simulado.contadores) == 2

    assert sorted(
        redis_simulado.contadores.values()
    ) == [1, 101]


def test_auditor_no_consume_limite_de_corredor():
    """
    El auditor no debe consumir el límite
    específico de corredores.
    """

    redis_simulado = RedisLuaSimulado()

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        throttle = LimiteCorredorThrottle()

        assert throttle.allow_request(
            crear_request(rol="auditor"),
            SimpleNamespace(),
        )

    assert redis_simulado.contadores == {}
    assert redis_simulado.llamadas == []
