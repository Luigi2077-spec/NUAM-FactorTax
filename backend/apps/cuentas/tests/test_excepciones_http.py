
"""
Pruebas HTTP del manejador global de excepciones.

Proyecto: NUAM-FactorTax
Contrato: CP-SEC-10

Las pruebas utilizan rutas temporales y no
escriben en PostgreSQL, Redis ni MongoDB.
"""

from django.test import override_settings
from django.urls import path

from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.test import APIClient
from rest_framework.views import APIView


class VistaErrorInesperado(APIView):
    """Simula una excepción interna con datos sensibles."""

    permission_classes = [AllowAny]

    def get(self, request):
        raise RuntimeError(
            "Error en tabla usuarios_secretos "
            "ubicada en C:/servidor/base_datos/"
        )


class VistaErrorControlado(APIView):
    """Simula un error esperado de validación."""

    permission_classes = [AllowAny]

    def get(self, request):
        raise ValidationError(
            {"detail": "Solicitud inválida."}
        )


urlpatterns = [
    path(
        "api/prueba-error-500/",
        VistaErrorInesperado.as_view(),
    ),
    path(
        "api/prueba-error-400/",
        VistaErrorControlado.as_view(),
    ),
]


@override_settings(ROOT_URLCONF=__name__)
def test_cp_sec_10_http_500_no_expone_datos_internos():
    """
    Comprueba que un error inesperado devuelve
    HTTP 500 sin información técnica.
    """

    cliente = APIClient(raise_request_exception=False)

    respuesta = cliente.get("/api/prueba-error-500/")

    assert respuesta.status_code == 500

    datos = respuesta.json()

    assert datos == {
        "detail": "Error interno del servidor."
    }

    mensaje = str(datos).lower()

    assert "usuarios_secretos" not in mensaje
    assert "c:/servidor" not in mensaje
    assert "runtimeerror" not in mensaje
    assert "traceback" not in mensaje


@override_settings(ROOT_URLCONF=__name__)
def test_cp_sec_10_conserva_error_400_de_drf():
    """
    Comprueba que el manejador global conserva
    los errores esperados de DRF.
    """

    cliente = APIClient()

    respuesta = cliente.get("/api/prueba-error-400/")

    assert respuesta.status_code == 400

    assert str(
        respuesta.data["detail"]
    ) == "Solicitud inválida."
