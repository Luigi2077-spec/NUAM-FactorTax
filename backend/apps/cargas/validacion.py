"""
Validaciones seguras para las cargas masivas CSV.

Este módulo distingue entre:

- ErrorDeFormato:
  invalida el archivo completo antes de guardar información.

- ErrorDeFila:
  invalida solamente la fila que incumple una regla de negocio.
"""

import re
from decimal import Decimal, InvalidOperation

from apps.calificaciones.motor import (
    ErrorDeCalculo,
    validar_suma,
)


MAXIMO_BYTES = 10 * 1024 * 1024
MAXIMO_FILAS = 50000


COLUMNAS_BASE = [
    "ejercicio",
    "mercado",
    "instrumento",
    "secuencia",
    "fecha_pago",
    "descripcion",
    "dividendo",
]


NEMO_REGEX = re.compile(
    r"^[A-Z0-9-]{1,20}$"
)


PREFIJOS_FORMULA = (
    "=",
    "+",
    "-",
    "@",
    "\t",
    "\r",
)


class ErrorDeFormato(ValueError):
    """
    Error estructural que invalida todo el archivo.

    Ejemplos:
    - archivo sin extensión CSV
    - archivo ZIP
    - contenido no UTF-8
    - columnas obligatorias faltantes
    - tamaño máximo superado
    """


class ErrorDeFila(ValueError):
    """
    Error de negocio que invalida solamente una fila.

    Ejemplos:
    - nemo inválido
    - monto negativo
    - factor fuera de rango
    - suma de factores superior a uno
    """


def validar_archivo(nombre_archivo, contenido):
    """
    Valida las reglas globales del archivo.

    Si alguna validación falla, se rechaza el archivo completo.
    """

    if not isinstance(nombre_archivo, str):
        raise ErrorDeFormato(
            "El nombre del archivo no es válido"
        )

    if not nombre_archivo.lower().endswith(".csv"):
        raise ErrorDeFormato(
            "Solo se permiten archivos con extensión .csv"
        )

    if not isinstance(contenido, bytes):
        raise ErrorDeFormato(
            "El contenido del archivo no es válido"
        )

    # Firma local de los archivos ZIP.
    if contenido.startswith(b"PK\x03\x04"):
        raise ErrorDeFormato(
            "No se permiten archivos ZIP"
        )

    if len(contenido) > MAXIMO_BYTES:
        raise ErrorDeFormato(
            "El archivo supera el tamaño máximo de 10 MB"
        )

    try:
        contenido.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ErrorDeFormato(
            "El archivo debe estar codificado en UTF-8"
        ) from error

    return True


def columnas_esperadas(tipo):
    """
    Devuelve las columnas obligatorias según el tipo de carga.
    """

    tipo_normalizado = str(tipo).upper().strip()

    columnas = COLUMNAS_BASE.copy()

    if tipo_normalizado == "FACTOR":
        columnas.extend(
            [
                f"factor_{numero}"
                for numero in range(8, 37)
            ]
        )

    elif tipo_normalizado == "MONTO":
        columnas.extend(
            [
                f"monto_{numero}"
                for numero in range(8, 37)
            ]
        )

    else:
        raise ErrorDeFormato(
            "El tipo debe ser FACTOR o MONTO"
        )

    return columnas


def validar_columnas(columnas, tipo):
    """
    Comprueba que estén todas las columnas obligatorias.

    Una columna faltante constituye un error de formato,
    por lo que se rechaza el archivo completo.
    """

    if columnas is None:
        raise ErrorDeFormato(
            "El archivo no contiene encabezado"
        )

    encabezado = [
        str(columna).strip()
        for columna in columnas
        if columna is not None
    ]

    esperadas = columnas_esperadas(tipo)

    faltantes = [
        columna
        for columna in esperadas
        if columna not in encabezado
    ]

    if faltantes:
        raise ErrorDeFormato(
            "Faltan columnas obligatorias: "
            + ", ".join(faltantes)
        )

    return True


def neutralizar_formula(valor):
    """
    Previene CSV Injection o Formula Injection.

    Si un campo de texto comienza con un carácter interpretado
    como fórmula por una hoja de cálculo, se antepone un apóstrofe.
    """

    if not isinstance(valor, str):
        return valor

    if valor.startswith(PREFIJOS_FORMULA):
        return "'" + valor

    return valor


def validar_nemo(nemo):
    """
    Valida el formato del nemo mediante una expresión regular
    simple y de tiempo lineal.
    """

    if not isinstance(nemo, str):
        raise ErrorDeFila(
            "El nemo del instrumento no es válido"
        )

    nemo_normalizado = nemo.strip()

    if not NEMO_REGEX.fullmatch(nemo_normalizado):
        raise ErrorDeFila(
            "El nemo debe contener entre 1 y 20 caracteres "
            "en mayúsculas, números o guiones"
        )

    return True


def convertir_decimal(valor, nombre_campo):
    """
    Convierte un valor a Decimal exacto.

    Rechaza textos inválidos y valores no finitos.
    """

    try:
        numero = Decimal(
            str(valor).strip()
        )
    except (
        InvalidOperation,
        TypeError,
        ValueError,
        AttributeError,
    ) as error:
        raise ErrorDeFila(
            f"{nombre_campo} no es un número válido"
        ) from error

    if not numero.is_finite():
        raise ErrorDeFila(
            f"{nombre_campo} no es un número válido"
        )

    return numero


def validar_suma_factores(factores):
    """
    Valida la suma de los factores 8 al 16.

    La regla se delega al motor de cálculo para utilizar Decimal
    y mantener una sola implementación de la regla de negocio.

    Esta función se conserva como adaptador para no romper el código
    existente que ya importa validar_suma_factores.
    """

    factores_decimal = {}

    for numero in range(8, 37):
        valor = factores.get(
            numero,
            Decimal("0"),
        )

        factores_decimal[numero] = convertir_decimal(
            valor,
            f"factor_{numero}",
        )

    try:
        return validar_suma(
            factores_decimal
        )
    except ErrorDeCalculo as error:
        raise ErrorDeFila(
            str(error)
        ) from error