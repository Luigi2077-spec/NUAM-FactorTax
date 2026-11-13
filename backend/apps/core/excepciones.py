"""Manejador seguro de errores no controlados de la API."""
import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


logger = logging.getLogger(__name__)


def manejador_excepciones(exc, context):
    respuesta = exception_handler(exc, context)
    if respuesta is not None and respuesta.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
        return respuesta

    logger.error(
        "Excepción no controlada en la API",
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return Response(
        {"detail": "Error interno del servidor."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
