
"""
Pruebas de expiración del throttling Redis.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82

Comprueba el comportamiento del contador
y su expiración usando Redis Lua simulado.

No modifica servicios Redis compartidos.
"""

from types import SimpleNamespace
from unittest.mock import patch

from apps.core.throttling import LimiteCorredorThrottle


class RedisLuaSimulado:
    """
    Simula la ejecución del script Lua.

    Permite comprobar el incremento del contador
    y la conservación de su expiración.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        """
        Simula INCR, EXPIRE y TTL dentro
        de una única ejecución.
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
        """
        Devuelve la expiración simulada.

        -2 indica que no existe la clave.
        -1 indica que no tiene expiración.
        """

        if clave not in self.contadores:
            return -2

        return self.expiraciones.get(clave, -1)


def crear_solicitud():
    """Construye una solicitud autenticada de corredor."""

    return SimpleNamespace(
        path="/api/calificaciones/",
        method="GET",
        auth={"jti": "token-prueba-expiracion"},
        user=SimpleNamespace(
            is_authenticated=True,
            rol=SimpleNamespace(nombre="corredor"),
        ),
    )


def test_contador_se_crea_con_expiracion_atomica():
    """
    La primera solicitud debe crear el contador
    con expiración de 60 segundos.
    """

    redis_simulado = RedisLuaSimulado()

    solicitud = crear_solicitud()
    vista = SimpleNamespace()

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        throttle = LimiteCorredorThrottle()

        assert throttle.allow_request(
            solicitud,
            vista,
        )

    assert len(redis_simulado.contadores) == 1

    clave = next(iter(redis_simulado.contadores))

    assert redis_simulado.contadores[clave] == 1
    assert redis_simulado.ttl(clave) == 60

    assert len(redis_simulado.llamadas) == 1


def test_segunda_solicitud_conserva_expiracion():
    """
    La segunda solicitud incrementa el contador
    sin reiniciar la ventana existente.
    """

    redis_simulado = RedisLuaSimulado()

    solicitud = crear_solicitud()
    vista = SimpleNamespace()

    throttle = LimiteCorredorThrottle()
    clave = throttle.obtener_clave(solicitud)

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        # Primera solicitud: inicia la ventana.
        assert throttle.allow_request(
            solicitud,
            vista,
        )

        # Simulamos que quedan 25 segundos.
        redis_simulado.expiraciones[clave] = 25

        # Segunda solicitud: no debe reiniciar el TTL.
        segundo_throttle = LimiteCorredorThrottle()

        assert segundo_throttle.allow_request(
            solicitud,
            vista,
        )

    assert redis_simulado.contadores[clave] == 2
    assert redis_simulado.ttl(clave) == 25

    assert len(redis_simulado.llamadas) == 2


def test_contador_sin_expiracion_recupera_ttl():
    """
    Si existe una clave antigua sin expiración,
    el script debe recuperar su TTL.
    """

    redis_simulado = RedisLuaSimulado()

    solicitud = crear_solicitud()
    vista = SimpleNamespace()

    throttle = LimiteCorredorThrottle()
    clave = throttle.obtener_clave(solicitud)

    # Contador existente, pero sin expiración.
    redis_simulado.contadores[clave] = 10

    assert redis_simulado.ttl(clave) == -1

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        assert throttle.allow_request(
            solicitud,
            vista,
        )

    assert redis_simulado.contadores[clave] == 11
    assert redis_simulado.ttl(clave) == 60


def test_ventana_expirada_inicia_nuevo_contador():
    """
    Cuando la ventana termina y Redis elimina
    la clave, comienza un nuevo contador.
    """

    redis_simulado = RedisLuaSimulado()

    solicitud = crear_solicitud()
    vista = SimpleNamespace()

    throttle = LimiteCorredorThrottle()
    clave = throttle.obtener_clave(solicitud)

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        assert throttle.allow_request(
            solicitud,
            vista,
        )

        # Simulamos la expiración y eliminación
        # automática de la clave Redis.
        redis_simulado.contadores.pop(clave, None)
        redis_simulado.expiraciones.pop(clave, None)

        nuevo_throttle = LimiteCorredorThrottle()

        assert nuevo_throttle.allow_request(
            solicitud,
            vista,
        )

    assert redis_simulado.contadores[clave] == 1
    assert redis_simulado.ttl(clave) == 60
