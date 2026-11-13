"""Límite Redis de 100 peticiones por minuto para cada token autenticado."""
import hashlib

from redis.exceptions import RedisError
from rest_framework.exceptions import APIException
from rest_framework.throttling import BaseThrottle

from apps.core.conexiones import cliente_redis


class RedisNoDisponible(APIException):
    status_code = 503
    default_detail = "El control de peticiones no está disponible temporalmente."
    default_code = "redis_unavailable"


class CorredorPorTokenThrottle(BaseThrottle):
    limite = 100
    ventana_segundos = 60
    incremento_atomico = """
        local total = redis.call('INCR', KEYS[1])
        if total == 1 then
            redis.call('EXPIRE', KEYS[1], ARGV[1])
        end
        return total
    """

    def __init__(self):
        self._espera = None

    def allow_request(self, request, view):
        token = request.auth
        if token is None:
            return True

        huella = hashlib.sha256(str(token).encode("utf-8")).hexdigest()
        clave = f"api:throttle:token:{huella}"
        redis = cliente_redis()

        try:
            total = int(redis.eval(self.incremento_atomico, 1, clave, self.ventana_segundos))
            if total <= self.limite:
                return True
            self._espera = max(1, int(redis.ttl(clave)))
            return False
        except RedisError as error:
            raise RedisNoDisponible() from error

    def wait(self):
        return self._espera
