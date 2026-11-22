
"""
Throttling de Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Reglas:
- Maximo 100 solicitudes por minuto.
- Limite independiente por access token.
- Solo usuarios con rol corredor.
- Solo consultas y calculos de calificaciones.
- Redis gestiona los contadores.
- Incremento y expiracion atomicos mediante Lua.
"""

import hashlib
import logging

from redis.exceptions import RedisError

from rest_framework.exceptions import APIException
from rest_framework.throttling import BaseThrottle

from apps.core.conexiones import cliente_redis


logger = logging.getLogger(__name__)


class RedisNoDisponible(APIException):
    """
    Respuesta segura cuando falla Redis.
    """

    status_code = 503
    default_detail = "Servicio temporalmente no disponible."
    default_code = "redis_no_disponible"


class LimiteCorredorThrottle(BaseThrottle):
    """
    Limite fijo de 100 solicitudes en 60 segundos.

    Cada access token tiene su propio contador.
    """

    LIMITE = 100
    VENTANA = 60
    PREFIJO = "seguridad:throttle:corredor"

    # Redis ejecuta todo este script atomicamente.
    SCRIPT_CONTADOR = """
    local clave = KEYS[1]
    local ventana = tonumber(ARGV[1])

    local cantidad = redis.call('INCR', clave)

    if cantidad == 1 then
        redis.call('EXPIRE', clave, ventana)
    end

    local restantes = redis.call('TTL', clave)

    if restantes <= 0 then
        redis.call('EXPIRE', clave, ventana)
        restantes = ventana
    end

    return {cantidad, restantes}
    """

    def __init__(self):
        self.segundos_espera = None

    @staticmethod
    def ruta_protegida(request):
        """
        Determina si la operacion esta dentro
        del alcance del contrato.
        """

        ruta = request.path
        metodo = request.method.upper()

        if metodo == "GET":
            if ruta == "/api/calificaciones/":
                return True

            partes = ruta.strip("/").split("/")

            if (
                len(partes) == 3
                and partes[0] == "api"
                and partes[1] == "calificaciones"
                and partes[2].isascii()
                and partes[2].isdecimal()
            ):
                return True

        if (
            metodo == "POST"
            and ruta == "/api/calificaciones/calcular/"
        ):
            return True

        return False

    @staticmethod
    def es_corredor(request):
        """
        Verifica la autenticacion y el rol corredor.
        """

        usuario = getattr(request, "user", None)

        if not usuario or not usuario.is_authenticated:
            return False

        rol = getattr(usuario, "rol", None)

        return (
            rol is not None
            and rol.nombre == "corredor"
        )

    def obtener_clave(self, request):
        """
        Obtiene una clave Redis derivada del JTI.

        No se almacena el JWT completo.
        """

        token = getattr(request, "auth", None)

        try:
            identificador = token["jti"]
        except (TypeError, KeyError, AttributeError):
            logger.error(
                "Token autenticado sin identificador JTI."
            )
            raise RedisNoDisponible()

        if (
            not isinstance(identificador, str)
            or not identificador
        ):
            logger.error(
                "Identificador JTI invalido para throttling."
            )
            raise RedisNoDisponible()

        resumen = hashlib.sha256(
            identificador.encode("utf-8")
        ).hexdigest()

        return f"{self.PREFIJO}:{resumen}"

    def allow_request(self, request, view):
        """
        Ejecuta el contador atomico en Redis.

        Devuelve True si la solicitud esta permitida.

        Devuelve False cuando supera el limite.
        DRF se encarga de generar HTTP 429.
        """

        self.segundos_espera = None

        if not self.ruta_protegida(request):
            return True

        if not self.es_corredor(request):
            return True

        clave = self.obtener_clave(request)

        try:
            redis = cliente_redis()

            resultado = redis.eval(
                self.SCRIPT_CONTADOR,
                1,
                clave,
                self.VENTANA,
            )

            cantidad = int(resultado[0])
            restantes = int(resultado[1])

        except RedisError:
            logger.exception(
                "Error de Redis en limite de peticiones."
            )
            raise RedisNoDisponible()

        except (ValueError, TypeError, IndexError):
            logger.error(
                "Redis devolvio un contador invalido."
            )
            raise RedisNoDisponible()

        if cantidad <= self.LIMITE:
            return True

        self.segundos_espera = max(1, restantes)

        return False

    def wait(self):
        """
        Tiempo restante utilizado por DRF
        para generar la cabecera Retry-After.
        """

        return self.segundos_espera
