"""Prueba del servicio base de bitácora. Requiere Docker levantado."""
from decimal import Decimal

import pytest

from apps.auditoria import servicio
from apps.core.conexiones import bd_mongo


def test_registrar_inserta_documento_y_conserva_decimales():
    id_doc = servicio.registrar(
        usuario_id=1,
        accion="INGRESO",
        id_calificacion=999999,
        valor_nuevo={"factor_8": Decimal("0.12345678")},
    )
    doc = bd_mongo()[servicio.COLECCION].find_one({"_id": id_doc})
    assert doc["accion"] == "INGRESO"
    assert doc["valor_nuevo"]["factor_8"] == "0.12345678"


def test_accion_invalida_se_rechaza():
    with pytest.raises(ValueError):
        servicio.registrar(usuario_id=1, accion="HACKEAR")
