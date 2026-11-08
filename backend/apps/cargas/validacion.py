import re


class ErrorDeFormato(Exception):
    pass


class ErrorDeFila(Exception):
    pass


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


def validar_archivo(nombre_archivo, contenido):

    if not nombre_archivo.lower().endswith(".csv"):
        raise ErrorDeFormato(
            "Solo se permiten archivos CSV"
        )

    if contenido.startswith(b"PK\x03\x04"):
        raise ErrorDeFormato(
            "No se permiten archivos ZIP"
        )

    try:
        contenido.decode("utf-8")
    except UnicodeDecodeError:
        raise ErrorDeFormato(
            "El archivo debe estar codificado en UTF-8"
        )

    if len(contenido) > 10 * 1024 * 1024:
        raise ErrorDeFormato(
            "Archivo demasiado grande"
        )

    return True


def validar_columnas(columnas, tipo):

    esperadas = COLUMNAS_BASE.copy()

    if tipo == "FACTOR":
        esperadas.extend(
            [f"factor_{i}" for i in range(8, 37)]
        )

    elif tipo == "MONTO":
        esperadas.extend(
            [f"monto_{i}" for i in range(8, 37)]
        )

    faltantes = [
        columna
        for columna in esperadas
        if columna not in columnas
    ]

    if faltantes:
        raise ErrorDeFormato(
            f"Faltan columnas: {', '.join(faltantes)}"
        )

    return True


def neutralizar_formula(valor):

    if not isinstance(valor, str):
        return valor

    peligrosos = (
        "=",
        "+",
        "-",
        "@",
        "\t",
        "\r",
    )

    if valor.startswith(peligrosos):
        return "'" + valor

    return valor


def validar_nemo(nemo):

    if not NEMO_REGEX.match(nemo):
        raise ErrorDeFila(
            "Nemo inválido"
        )

    return True


def validar_suma_factores(factores):

    suma = sum(
        float(factores.get(i, 0))
        for i in range(8, 17)
    )

    if suma > 1:
        raise ErrorDeFila(
            "La suma de factores 8 a 16 supera 1"
        )

    return True