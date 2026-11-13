
"""
Pruebas de complejidad de contraseñas.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest

from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import (
    get_default_password_validators,
    validate_password,
)

from apps.cuentas.validators import ComplejidadPasswordValidator


@pytest.mark.parametrize(
    "password",
    [
        "Corta1!",
        "sinmayusculas123!",
        "SINMINUSCULAS123!",
        "SinNumeros!!!!!!",
        "SinSimbolos1234A",
    ],
)
def test_rechaza_contrasenas_sin_complejidad(password):
    """
    Rechaza contraseñas que no cumplen las reglas:
    longitud, mayúscula, minúscula, número y símbolo.
    """

    validador = ComplejidadPasswordValidator()

    with pytest.raises(ValidationError):
        validador.validate(password)


def test_acepta_contrasena_compleja():
    """
    Acepta una contraseña que cumple
    todos los requisitos de complejidad.
    """

    validador = ComplejidadPasswordValidator()

    assert validador.validate("ClaveSegura123!") is None


def test_validador_complejidad_integrado_en_django():
    """
    Comprueba que Django tenga registrado
    el validador propio del módulo Seguridad.
    """

    validadores = get_default_password_validators()

    assert any(
        isinstance(validador, ComplejidadPasswordValidator)
        for validador in validadores
    )

    # La validación general de Django debe rechazar
    # una contraseña sin mayúsculas.
    with pytest.raises(ValidationError):
        validate_password("sinmayusculas123!")
