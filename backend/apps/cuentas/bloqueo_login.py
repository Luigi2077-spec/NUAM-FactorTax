
"""
Control de intentos fallidos de autenticación.

Proyecto: NUAM-FactorTax
Contrato: AB#82

- Tres fallos por correo e IP en 15 minutos.
- Contadores y bloqueos almacenados en Redis.
- Primer bloqueo de 60 segundos.
- Bloqueos posteriores progresivos hasta 30 minutos.
"""

import hashlib
import json

from apps.core.conexiones import cliente_redis


VENTANA_INTENTOS = 15 * 60
MAX_INTENTOS = 3
BLOQUEO_INICIAL = 60
BLOQUEO_MAXIMO = 30 * 60


# Script Lua: ejecuta el registro del fallo de forma atómica.
# Evita que solicitudes simultáneas pierdan incrementos.
SCRIPT_REGISTRAR_FALLO = """
local bloqueo = KEYS[1]
local contador = KEYS[2]
local nivel = KEYS[3]

local ventana = tonumber(ARGV[1])
local max_intentos = tonumber(ARGV[2])
local bloqueo_inicial = tonumber(ARGV[3])
local bloqueo_maximo = tonumber(ARGV[4])

local bloqueo_actual = redis.call("TTL", bloqueo)

if bloqueo_actual > 0 then
    return {1, bloqueo_actual}
end

local intentos = redis.call("INCR", contador)

if intentos == 1 then
    redis.call("EXPIRE", contador, ventana)
end

if intentos >= max_intentos then
    local numero_bloqueo = redis.call("INCR", nivel)

    if numero_bloqueo == 1 then
        redis.call("EXPIRE", nivel, 86400)
    end

    local duracion = bloqueo_inicial

    for i = 2, numero_bloqueo do
        duracion = math.min(duracion * 2, bloqueo_maximo)

        if duracion >= bloqueo_maximo then
            break
        end
    end

    redis.call("SET", bloqueo, "1", "EX", duracion)
    redis.call("DEL", contador)

    return {1, duracion}
end

return {0, 0}
"""


class ControlBloqueoLogin:
    """
    Gestiona intentos fallidos por combinación de correo e IP.
    """

    def __init__(self):
        self.redis = cliente_redis()

    def _claves(self, email, ip):
        """
        Genera identificadores sin guardar el correo
        ni la IP directamente en las claves Redis.
        """
        correo = email.strip().casefold()
        direccion = ip.strip()

        identidad = json.dumps(
            [correo, direccion],
            ensure_ascii=False,
            separators=(",", ":"),
        )

        identificador = hashlib.sha256(
            identidad.encode("utf-8")
        ).hexdigest()

        prefijo = f"seguridad:login:{identificador}"

        return (
            f"{prefijo}:bloqueo",
            f"{prefijo}:intentos",
            f"{prefijo}:nivel",
        )

    def segundos_restantes(self, email, ip):
        """
        Devuelve los segundos pendientes de bloqueo.
        Si no existe bloqueo, devuelve cero.
        """
        clave_bloqueo, _, _ = self._claves(email, ip)

        tiempo = self.redis.ttl(clave_bloqueo)

        return max(0, tiempo)

    def registrar_fallo(self, email, ip):
        """
        Registra el fallo atómicamente.

        Devuelve segundos de bloqueo:
        0 si todavía se permite intentar;
        un valor positivo si está bloqueado.
        """
        claves = self._claves(email, ip)

        resultado = self.redis.eval(
            SCRIPT_REGISTRAR_FALLO,
            3,
            *claves,
            VENTANA_INTENTOS,
            MAX_INTENTOS,
            BLOQUEO_INICIAL,
            BLOQUEO_MAXIMO,
        )

        bloqueado = int(resultado[0])
        segundos = int(resultado[1])

        if bloqueado:
            return max(1, segundos)

        return 0

    def reiniciar_contador(self, email, ip):
        """
        Elimina los fallos y el nivel progresivo
        cuando la autenticación es exitosa.
        """
        _, clave_intentos, clave_nivel = self._claves(
            email,
            ip,
        )

        self.redis.delete(
            clave_intentos,
            clave_nivel,
        )
