"""Motor de cálculo de factores. Python puro (sin Django) para poder probarlo fácil.

IMPORTANTE: la fórmula de conversión monto -> factor es PROVISORIA (proporción de cada monto sobre el total,
igual que la demostración del prototipo). Las fórmulas reales de homologación tributaria (DJ 1948) deben
confirmarse con la contraparte (PI, sección de pruebas unitarias). Cuando se confirmen, solo cambia
`calcular_factores`; el resto del sistema no se toca.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

OCHO_DECIMALES = Decimal("0.00000001")
FACTORES_SUMA = range(8, 17)  # factores 8 al 16, ambos incluidos
LIMITE_SUMA = Decimal("1")
CANTIDAD_FACTORES = 29


class ErrorDeCalculo(ValueError):
    """Error de datos de entrada o de regla de negocio. El mensaje es seguro para mostrar al usuario."""


def a_decimal(valor):
    """Convierte a Decimal exacto. Rechaza textos no numéricos y valores no finitos."""
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ErrorDeCalculo("El valor no es un número válido")
    if not numero.is_finite():
        raise ErrorDeCalculo("El valor no es un número válido")
    return numero


def redondear8(valor):
    """Redondeo simétrico (ROUND_HALF_UP) a 8 decimales. 0.123456785 -> 0.12345679"""
    return a_decimal(valor).quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)


def calcular_factores(montos):
    """montos: dict {numero_factor: monto}. Devuelve dict {numero_factor: factor con 8 decimales}."""
    if len(montos) != CANTIDAD_FACTORES:
        raise ErrorDeCalculo(f"Se requieren {CANTIDAD_FACTORES} montos")
    valores = {}
    for numero, monto in montos.items():
        valor = a_decimal(monto)
        if valor < 0:
            raise ErrorDeCalculo("Los montos no pueden ser negativos")
        valores[numero] = valor
    total = sum(valores.values())
    if total == 0:
        raise ErrorDeCalculo("El total de los montos es cero: no se pueden calcular factores")
    return {numero: redondear8(valor / total) for numero, valor in valores.items()}


def validar_suma(factores):
    """Regla de negocio: la suma de los factores 8 al 16 no puede superar 1."""
    suma = sum(redondear8(factores[n]) for n in FACTORES_SUMA)
    if suma > LIMITE_SUMA:
        raise ErrorDeCalculo("La suma de los factores 8 al 16 no puede superar 1")
    return suma
