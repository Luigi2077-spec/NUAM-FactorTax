"""Pruebas unitarias del motor (PI, sección de pruebas unitarias: 8 decimales). No necesitan base de datos."""
from decimal import Decimal

import pytest

from apps.calificaciones.motor import ErrorDeCalculo, calcular_factores, redondear8, validar_suma


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("0.123456785", "0.12345679"),  # el noveno decimal es 5: sube
        ("0.123456784", "0.12345678"),  # el noveno decimal es 4: baja
        ("0.5", "0.50000000"),
    ],
)
def test_redondeo_a_8_decimales(entrada, esperado):
    assert str(redondear8(entrada)) == esperado


def test_suma_exacta_de_decimales():
    assert str(redondear8(Decimal("0.1") + Decimal("0.2"))) == "0.30000000"


def _factores(valor, cantidad=9):
    base = {n: Decimal("0") for n in range(8, 37)}
    for n in range(8, 8 + cantidad):
        base[n] = Decimal(valor)
    return base


def test_suma_exactamente_uno_se_acepta():
    f = {n: Decimal("0") for n in range(8, 37)}
    f[8] = Decimal("1.00000000")
    assert validar_suma(f) == Decimal("1.00000000")


def test_suma_uno_mas_un_cienmillonesimo_se_rechaza():
    f = {n: Decimal("0") for n in range(8, 37)}
    f[8] = Decimal("1.00000001")
    with pytest.raises(ErrorDeCalculo):
        validar_suma(f)


def test_nueve_factores_de_011111111_se_aceptan():
    assert validar_suma(_factores("0.11111111")) == Decimal("0.99999999")


def test_nueve_factores_de_011111112_se_rechazan():
    with pytest.raises(ErrorDeCalculo):
        validar_suma(_factores("0.11111112"))


def _montos(valor=1):
    return {n: valor for n in range(8, 37)}


def test_calculo_es_determinista():
    assert calcular_factores(_montos(5)) == calcular_factores(_montos(5))


def test_total_cero_avisa_sin_caerse():
    with pytest.raises(ErrorDeCalculo):
        calcular_factores(_montos(0))


def test_monto_negativo_se_rechaza():
    montos = _montos(1)
    montos[8] = -5
    with pytest.raises(ErrorDeCalculo):
        calcular_factores(montos)


def test_texto_en_lugar_de_numero_se_rechaza():
    montos = _montos(1)
    montos[8] = "abc"
    with pytest.raises(ErrorDeCalculo):
        calcular_factores(montos)


def test_se_requieren_29_montos():
    with pytest.raises(ErrorDeCalculo):
        calcular_factores({8: 1})
