"""
Servicios del módulo de cargas masivas.

Responsabilidades:
- Guardar y recuperar previsualizaciones en Redis.
- Crear o actualizar calificaciones tributarias.
- Guardar factores y montos.
- Mantener el aislamiento por corredora.
"""

import json
import uuid
from decimal import Decimal

from django.db import transaction

from apps.calificaciones.models import (
    CalificacionFactor,
    CalificacionMonto,
    CalificacionTributaria,
    CatalogoFactor,
    Instrumento,
)
from apps.calificaciones.motor import calcular_factores
from apps.core.conexiones import cliente_redis

from .validacion import (
    ErrorDeFila,
    neutralizar_formula,
    validar_suma_factores,
)


TTL_PREVISUALIZACION = 30 * 60
PREFIJO_REDIS = "cargas:previsualizacion:"


class ErrorDeCarga(ValueError):
    """Error seguro que puede mostrarse al usuario."""


def guardar_previsualizacion(filas, tipo, usuario_id, nombre_archivo):
    """
    Guarda temporalmente en Redis las filas validadas.

    La información vence después de 30 minutos.
    No crea registros en PostgreSQL.
    """

    token = str(uuid.uuid4())

    payload = {
        "usuario_id": usuario_id,
        "tipo": tipo,
        "nombre_archivo": nombre_archivo,
        "filas": filas,
    }

    clave = f"{PREFIJO_REDIS}{token}"

    cliente_redis().setex(
        clave,
        TTL_PREVISUALIZACION,
        json.dumps(payload, default=str),
    )

    return token


def obtener_previsualizacion(token):
    """
    Recupera una previsualización desde Redis.

    Devuelve None cuando el token no existe o ya venció.
    """

    clave = f"{PREFIJO_REDIS}{token}"
    contenido = cliente_redis().get(clave)

    if contenido is None:
        return None

    return json.loads(contenido)


def eliminar_previsualizacion(token):
    """Elimina el token después de confirmar la carga."""

    clave = f"{PREFIJO_REDIS}{token}"
    cliente_redis().delete(clave)


def resumen_previsualizacion(filas):
    """Cuenta filas válidas y filas con error."""

    total_ok = sum(
        1
        for fila in filas
        if fila.get("valida") is True
    )

    return {
        "total": len(filas),
        "ok": total_ok,
        "con_error": len(filas) - total_ok,
    }


def _obtener_instrumento(fila):
    """
    Busca el instrumento por mercado e instrumento.

    La comparación del nombre del mercado ignora mayúsculas.
    """

    try:
        return Instrumento.objects.select_related("mercado").get(
            mercado__nombre__iexact=str(fila["mercado"]).strip(),
            nemo=str(fila["instrumento"]).strip(),
            inscrito=True,
        )
    except Instrumento.DoesNotExist as error:
        raise ErrorDeFila(
            "El instrumento indicado no existe o no está inscrito"
        ) from error


def _obtener_factores_de_fila(fila):
    """Extrae factor_8 hasta factor_36 como números Decimal."""

    factores = {}

    for numero in range(8, 37):
        nombre_columna = f"factor_{numero}"

        try:
            factores[numero] = Decimal(
                str(fila[nombre_columna]).strip()
            )
        except (KeyError, TypeError, ValueError):
            raise ErrorDeFila(
                f"El valor de {nombre_columna} no es válido"
            )

        if factores[numero] < 0 or factores[numero] > 1:
            raise ErrorDeFila(
                f"{nombre_columna} debe estar entre 0 y 1"
            )

    validar_suma_factores(factores)

    return factores


def _obtener_montos_de_fila(fila):
    """Extrae monto_8 hasta monto_36 como números Decimal."""

    montos = {}

    for numero in range(8, 37):
        nombre_columna = f"monto_{numero}"

        try:
            montos[numero] = Decimal(
                str(fila[nombre_columna]).strip()
            )
        except (KeyError, TypeError, ValueError):
            raise ErrorDeFila(
                f"El valor de {nombre_columna} no es válido"
            )

        if montos[numero] < 0:
            raise ErrorDeFila(
                f"{nombre_columna} no puede ser negativo"
            )

    return montos


def _guardar_factores(calificacion, factores):
    """Crea o actualiza los 29 factores de una calificación."""

    for numero, valor in factores.items():
        try:
            catalogo = CatalogoFactor.objects.get(numero=numero)
        except CatalogoFactor.DoesNotExist as error:
            raise ErrorDeCarga(
                f"No existe el factor {numero} en el catálogo"
            ) from error

        CalificacionFactor.objects.update_or_create(
            calificacion=calificacion,
            factor=catalogo,
            defaults={
                "valor": valor,
            },
        )


def _guardar_montos(calificacion, montos):
    """Crea o actualiza los 29 montos de una calificación."""

    for numero, monto in montos.items():
        try:
            catalogo = CatalogoFactor.objects.get(numero=numero)
        except CatalogoFactor.DoesNotExist as error:
            raise ErrorDeCarga(
                f"No existe el factor {numero} en el catálogo"
            ) from error

        CalificacionMonto.objects.update_or_create(
            calificacion=calificacion,
            factor=catalogo,
            defaults={
                "monto": monto,
            },
        )


@transaction.atomic
def guardar_fila(fila, tipo, usuario, carga):
    """
    Inserta o actualiza una calificación.

    Clave del Upsert:
    ejercicio + instrumento + secuencia + corredor.

    La corredora proviene siempre del usuario autenticado.
    Nunca se obtiene desde el archivo CSV.
    """

    corredor = getattr(usuario, "corredor", None)

    if corredor is None:
        raise ErrorDeCarga(
            "El usuario no pertenece a una corredora"
        )

    instrumento = _obtener_instrumento(fila)

    descripcion = neutralizar_formula(
        str(fila.get("descripcion", "")).strip()
    )

    valores_actualizables = {
        "fecha_pago": fila["fecha_pago"],
        "descripcion": descripcion,
        "dividendo": Decimal(
            str(fila.get("dividendo", 0))
        ),
        "usuario_ult_mod": usuario,
        "carga": carga,
        "origen": CalificacionTributaria.Origen.CORREDOR,
        "fuente_ingreso": (
            CalificacionTributaria.FuenteIngreso.MASIVA
        ),
    }

    calificacion, creada = (
        CalificacionTributaria.objects.update_or_create(
            ejercicio=int(fila["ejercicio"]),
            instrumento=instrumento,
            secuencia_evento=int(fila["secuencia"]),
            corredor=corredor,
            defaults=valores_actualizables,
        )
    )

    if tipo == "FACTOR":
        factores = _obtener_factores_de_fila(fila)
        _guardar_factores(calificacion, factores)

    elif tipo == "MONTO":
        montos = _obtener_montos_de_fila(fila)
        factores = calcular_factores(montos)

        _guardar_montos(calificacion, montos)
        _guardar_factores(calificacion, factores)

    else:
        raise ErrorDeCarga(
            "El tipo debe ser FACTOR o MONTO"
        )

    return {
        "calificacion": calificacion,
        "creada": creada,
        "accion": "INSERTAR" if creada else "ACTUALIZAR",
    }