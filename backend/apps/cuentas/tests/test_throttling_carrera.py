
"""
Pruebas de atomicidad del contador Redis.

Proyecto: NUAM-FactorTax
Modulo: Seguridad y acceso

Simulamos la ejecucion atomica de Lua.
No modificamos Redis real ni servicios compartidos.
"""

from types import SimpleNamespace
from unittest.mock import patch

from apps.core.throttling import LimiteCorredorThrottle


class RedisLuaSimulado:
    """
    Simula el resultado del script Lua.

    Permite representar una clave que ya expiro
    antes de comenzar la siguiente operacion.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        """
        Simula INCR, EXPIRE y TTL como
        una unica operacion indivisible.
        """

        self.llamadas.append(
            (script, numero_claves, clave, ventana)
        )

        assert numero_claves == 1

        assert "redis.call('INCR'" in script
        assert "redis.call('EXPIRE'" in script
        assert "redis.call('TTL'" in script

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


def crear_solicitud():
    """Construye una solicitud de corredor."""

    return SimpleNamespace(
        path="/api/calificaciones/",
        method="GET",
        auth={"jti": "token-condicion-carrera"},
        user=SimpleNamespace(
            is_authenticated=True,
            rol=SimpleNamespace(nombre="corredor"),
        ),
    )


def test_expiracion_durante_incremento_no_deja_clave_permanente():
    """
    Si la ventana anterior ya vencio,
    la siguiente solicitud inicia otra ventana.
    """

    solicitud = crear_solicitud()
    throttle = LimiteCorredorThrottle()

    clave = throttle.obtener_clave(solicitud)

    redis_simulado = RedisLuaSimulado()

    # Simulamos que la clave anterior ya expiro.
    redis_simulado.contadores.pop(clave, None)
    redis_simulado.expiraciones.pop(clave, None)

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        permitido = throttle.allow_request(
            solicitud,
            SimpleNamespace(),
        )

    assert permitido is True

    assert redis_simulado.contadores[clave] == 1

    assert 0 < redis_simulado.ttl(clave) <= 60

    assert len(redis_simulado.llamadas) == 1


def test_contador_existente_conserva_expiracion():
    """
    Una solicitud nueva incrementa el contador,
    sin reiniciar la ventana existente.
    """

    solicitud = crear_solicitud()
    throttle = LimiteCorredorThrottle()

    clave = throttle.obtener_clave(solicitud)

    redis_simulado = RedisLuaSimulado()

    redis_simulado.contadores[clave] = 25
    redis_simulado.expiraciones[clave] = 15

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        permitido = throttle.allow_request(
            solicitud,
            SimpleNamespace(),
        )

    assert permitido is True
    assert redis_simulado.contadores[clave] == 26
    assert redis_simulado.ttl(clave) == 15


def test_contador_sin_ttl_recupera_expiracion():
    """
    Una clave existente sin expiracion
    debe recibir una nueva fecha de caducidad.
    """

    solicitud = crear_solicitud()
    throttle = LimiteCorredorThrottle()

    clave = throttle.obtener_clave(solicitud)

    redis_simulado = RedisLuaSimulado()

    redis_simulado.contadores[clave] = 50

    # No asignamos TTL para simular
    # un contador heredado sin expiracion.

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        permitido = throttle.allow_request(
            solicitud,
            SimpleNamespace(),
        )

    assert permitido is True
    assert redis_simulado.contadores[clave] == 51
    assert redis_simulado.ttl(clave) == 60
