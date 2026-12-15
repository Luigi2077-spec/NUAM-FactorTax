
"""
Validadores de contraseñas del módulo Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82

Política:
- Entre 16 y 128 caracteres.
- Al menos una mayúscula.
- Al menos una minúscula.
- Al menos un número.
- Al menos un símbolo.
- Rechazo de patrones de contraseña predecibles.
"""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

MINIMO_LONGITUD_PASSWORD = 16
MAXIMO_LONGITUD_PASSWORD = 128


class ComplejidadPasswordValidator:
    """
    Valida la complejidad de las contraseñas.

    Complementa los validadores estándar de Django.
    """

    def validate(self, password, user=None):

        if (
            not isinstance(password, str)
            or len(password) < MINIMO_LONGITUD_PASSWORD
        ):
            raise ValidationError(
                _("La contraseña debe tener al menos 16 caracteres."),
                code="password_too_short",
            )

        if len(password) > MAXIMO_LONGITUD_PASSWORD:
            raise ValidationError(
                _("La contraseña no puede superar los 128 caracteres."),
                code="password_too_long",
            )

        if not re.search(r"[A-Z]", password):
            raise ValidationError(
                _("La contraseña debe contener una letra mayúscula."),
                code="password_no_uppercase",
            )

        if not re.search(r"[a-z]", password):
            raise ValidationError(
                _("La contraseña debe contener una letra minúscula."),
                code="password_no_lowercase",
            )

        if not re.search(r"\d", password):
            raise ValidationError(
                _("La contraseña debe contener al menos un número."),
                code="password_no_digit",
            )

        if not re.search(r"[^A-Za-z0-9\s]", password):
            raise ValidationError(
                _("La contraseña debe contener al menos un símbolo."),
                code="password_no_symbol",
            )

        # Evitar estructuras previsibles como:
        # Password12345!
        # Password2026@
        # PASSWORD123456#
        #
        # Este control complementa CommonPasswordValidator,
        # que utiliza una lista de contraseñas conocidas.

        if re.fullmatch(
            r"password[\d\W_]*",
            password,
            flags=re.IGNORECASE,
        ):
            raise ValidationError(
                _(
                    "La contraseña utiliza un patrón común "
                    "y demasiado predecible."
                ),
                code="password_common_pattern",
            )

    def get_help_text(self):
        return _(
            "La contraseña debe tener entre 16 y 128 caracteres, "
            "incluyendo mayúsculas, minúsculas, números y símbolos. "
            "No debe utilizar patrones comunes o predecibles."
        )
