
"""
Pruebas HTTP del throttling de Seguridad.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Comprueba la integración entre Django REST Framework
y el límite de 100 solicitudes por minuto.

Redis se simula mediante eval() para no alterar
servicios compartidos.
"""

from unittest.mock import patch
from uuid import uuid4

import pytest

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.cuentas.models import Rol, Usuario


class RedisLuaSimulado:
    """
    Simula la ejecución del script Lua.

    Guarda los contadores y sus expiraciones
    para comprobar el límite de solicitudes.
    """

    def __init__(self):
        self.contadores = {}
        self.expiraciones = {}
        self.llamadas = []

    def eval(self, script, numero_claves, clave, ventana):
        """Simula una operación Redis EVAL."""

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


@pytest.fixture
def corredor_prueba(db):
    """Crea un usuario corredor para cada prueba."""

    identificador = uuid4().hex[:10]

    rol, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={
            "descripcion": "Corredor de prueba"
        },
    )

    return Usuario.objects.create_user(
        email=f"throttle-http-{identificador}@ejemplo.cl",
        rut=identificador,
        nombre="Corredor Throttling",
        password="ClaveSegura123!",
        rol=rol,
    )


@pytest.mark.django_db
def test_http_solicitud_101_responde_429(corredor_prueba):
    """
    Las primeras 100 consultas se permiten.

    La solicitud 101 recibe HTTP 429
    y la cabecera Retry-After.
    """

    redis_simulado = RedisLuaSimulado()
    cliente = APIClient()

    token = AccessToken.for_user(corredor_prueba)

    cliente.force_authenticate(
        user=corredor_prueba,
        token=token,
    )

    ruta = "/api/calificaciones/"

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        for numero in range(100):
            respuesta = cliente.get(ruta)

            assert respuesta.status_code == 200, (
                f"Falló la solicitud {numero + 1}: "
                f"HTTP {respuesta.status_code}"
            )

        respuesta = cliente.get(ruta)

    assert respuesta.status_code == 429
    assert "Retry-After" in respuesta

    segundos = int(respuesta["Retry-After"])
    assert 1 <= segundos <= 60

    assert len(redis_simulado.contadores) == 1

    clave = next(iter(redis_simulado.contadores))

    assert redis_simulado.contadores[clave] == 101
    assert redis_simulado.ttl(clave) == 60
    assert len(redis_simulado.llamadas) == 101


@pytest.mark.django_db
def test_http_usuarios_no_consume_limite(corredor_prueba):
    """
    GET /api/auth/usuarios/ no consume contador.

    El corredor recibe 403 por falta de permisos.
    """

    redis_simulado = RedisLuaSimulado()
    cliente = APIClient()

    token = AccessToken.for_user(corredor_prueba)

    cliente.force_authenticate(
        user=corredor_prueba,
        token=token,
    )

    with patch(
        "apps.core.throttling.cliente_redis",
        return_value=redis_simulado,
    ):
        respuesta = cliente.get(
            "/api/auth/usuarios/"
        )

    assert respuesta.status_code == 403

    assert redis_simulado.contadores == {}
    assert redis_simulado.llamadas == []
