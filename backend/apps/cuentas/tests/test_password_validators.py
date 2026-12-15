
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
from rest_framework.exceptions import ValidationError as SerializerValidationError

from apps.cuentas.serializers import (
    CambiarPasswordSerializer,
    CrearUsuarioSerializer,
)
from apps.cuentas.validators import ComplejidadPasswordValidator


def test_serializadores_aplican_limites_de_longitud():
    crear = CrearUsuarioSerializer()
    cambiar = CambiarPasswordSerializer()

    assert crear.fields["email"].max_length == 254
    assert crear.fields["password"].max_length == 128
    assert cambiar.fields["password_actual"].max_length == 128
    assert cambiar.fields["password_nueva"].max_length == 128

    with pytest.raises(SerializerValidationError):
        crear.fields["password"].run_validation("x" * 129)
    with pytest.raises(SerializerValidationError):
        cambiar.fields["password_nueva"].run_validation("x" * 129)


def test_longitud_minima_es_16_caracteres():
    validador = ComplejidadPasswordValidator()

    with pytest.raises(ValidationError):
        validador.validate("Aa1!" + "x" * 11)

    assert validador.validate("Aa1!" + "x" * 12) is None


def test_longitud_maxima_es_128_caracteres():
    validador = ComplejidadPasswordValidator()

    assert validador.validate("Aa1!" + "x" * 124) is None

    with pytest.raises(ValidationError):
        validador.validate("Aa1!" + "x" * 125)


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

    assert validador.validate("ClaveSegura123!Ab") is None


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
