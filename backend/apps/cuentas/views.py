
"""
Vistas del módulo Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError


class LogoutView(APIView):
    """
    Cierra la sesión invalidando el refresh token.

    Requiere autenticación mediante access token JWT.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Obtener el refresh token enviado por el usuario.
        refresh_token = request.data.get("refresh")

        # Comprobar que se haya enviado el token.
        if not isinstance(refresh_token, str) or not refresh_token:
            return Response(
                {"detail": "Refresh token requerido."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Interpretar y validar el refresh token.
            token = RefreshToken(refresh_token)

            # Comprobar que el refresh pertenece al usuario autenticado.
            if str(token["user_id"]) != str(request.user.pk):
                return Response(
                    {"detail": "Token inválido."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Incorporar el refresh token a la lista negra.
            token.blacklist()

        except (TokenError, KeyError, ValueError):
            return Response(
                {"detail": "Token inválido."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Confirmar que el cierre de sesión fue procesado.
        return Response(
            {"detail": "Sesión cerrada correctamente."},
            status=status.HTTP_200_OK,
        )
