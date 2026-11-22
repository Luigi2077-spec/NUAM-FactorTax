
"""
Manejador global de excepciones de la API.

Proyecto: NUAM-FactorTax
Modulo: Seguridad y acceso
Contrato: CP-SEC-10

Objetivo:
Evitar que los errores internos expongan informacion
sensible del servidor a los usuarios.
"""

import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


logger = logging.getLogger(__name__)


def manejador_excepciones(exc, context):
    """
    Gestiona las excepciones producidas en las vistas DRF.

    - Conserva los errores esperados de DRF.
    - Convierte los errores inesperados en HTTP 500.
    - Registra los detalles tecnicos en el servidor.
    - No expone trazas, rutas ni nombres de tablas.
    """

    # Primero utilizamos el comportamiento normal de DRF.
    respuesta = exception_handler(exc, context)

    # Mantener los errores controlados, como:
    # 400, 401, 403, 404 y 429.
    if respuesta is not None:
        return respuesta

    # Registrar el error inesperado en el servidor.
    # Los detalles NO se incluyen en la respuesta HTTP.
    logger.error(
        "Error interno no controlado en la API.",
        exc_info=(
            type(exc),
            exc,
            exc.__traceback__,
        ),
    )

    # Devolver solamente informacion segura al cliente.
    return Response(
        {
            "detail": "Error interno del servidor."
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
