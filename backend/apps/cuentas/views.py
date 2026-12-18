
"""
Vistas del módulo Seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82
"""

import logging

from redis.exceptions import RedisError

from rest_framework import serializers, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from apps.cuentas.bloqueo_login import ControlBloqueoLogin
from apps.cuentas.models import Usuario
from apps.cuentas.permisos import EsAdministrador
from apps.cuentas.serializers import (
    CrearUsuarioSerializer,
    CambiarPasswordSerializer,
)
from apps.cuentas.validators import MAXIMO_LONGITUD_PASSWORD


logger = logging.getLogger(__name__)


class LoginTokenObtainPairSerializer(TokenObtainPairSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field] = serializers.CharField(
            max_length=254,
            write_only=True,
        )
        self.fields["password"] = serializers.CharField(
            max_length=MAXIMO_LONGITUD_PASSWORD,
            write_only=True,
            trim_whitespace=False,
            style={"input_type": "password"},
        )


class LoginProtegidoView(TokenObtainPairView):
    """
    Login JWT protegido contra fuerza bruta.
    """

    permission_classes = [AllowAny]
    serializer_class = LoginTokenObtainPairSerializer

    @staticmethod
    def respuesta_bloqueo(segundos):
        respuesta = Response(
            {"detail": "Demasiados intentos. Intente más tarde."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

        respuesta["Retry-After"] = str(max(1, segundos))

        return respuesta

    @staticmethod
    def respuesta_redis_no_disponible():
        """
        Si Redis falla, no se permite saltarse
        la protección de autenticación.
        """
        return Response(
            {"detail": "Servicio temporalmente no disponible."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    def post(self, request, *args, **kwargs):
        email = request.data.get("email", "")

        # Mantener la validación normal de SimpleJWT
        # cuando el correo no es un texto válido.
        if not isinstance(email, str):
            return super().post(request, *args, **kwargs)

        ip = request.META.get("REMOTE_ADDR", "")

        # Utilizamos REMOTE_ADDR y no confiamos directamente
        # en X-Forwarded-For enviado por el cliente.
        if not isinstance(ip, str):
            ip = ""

        try:
            control = ControlBloqueoLogin()

            segundos = control.segundos_restantes(
                email,
                ip,
            )

        except RedisError:
            logger.exception(
                "Error consultando el bloqueo de login en Redis"
            )
            return self.respuesta_redis_no_disponible()

        if segundos > 0:
            return self.respuesta_bloqueo(segundos)

        try:
            # Conserva la validación y emisión de JWT
            # proporcionada por SimpleJWT.
            respuesta = super().post(
                request,
                *args,
                **kwargs,
            )

        except AuthenticationFailed:
            # No distinguir entre correo inexistente
            # y contraseña incorrecta.
            try:
                segundos = control.registrar_fallo(
                    email,
                    ip,
                )
            except RedisError:
                logger.exception(
                    "Error registrando fallo de login en Redis"
                )
                return self.respuesta_redis_no_disponible()

            if segundos > 0:
                return self.respuesta_bloqueo(segundos)

            return Response(
                {"detail": "Credenciales inválidas."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if respuesta.status_code == 200:
            try:
                control.reiniciar_contador(
                    email,
                    ip,
                )
            except RedisError:
                logger.exception(
                    "Error reiniciando contador de login en Redis"
                )
                return self.respuesta_redis_no_disponible()

        return respuesta


class PerfilUsuarioView(APIView):
    """
    GET /api/auth/me/

    Devuelve información básica del usuario autenticado.

    No expone contraseñas, hashes ni tokens.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        usuario = request.user

        rol = getattr(
            usuario,
            "rol",
            None,
        )

        if rol is None:
            return Response(
                {
                    "detail": (
                        "El usuario no tiene un rol asignado."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(
            {
                "id": usuario.pk,
                "email": usuario.email,
                "nombre": usuario.nombre,
                "rol": rol.nombre,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    Cierra la sesión invalidando el refresh token.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")

        if not isinstance(refresh_token, str) or not refresh_token:
            return Response(
                {"detail": "Refresh token requerido."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(refresh_token)

            if str(token["user_id"]) != str(request.user.pk):
                return Response(
                    {"detail": "Token inválido."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            token.blacklist()

        except (TokenError, KeyError, ValueError):
            return Response(
                {"detail": "Token inválido."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"detail": "Sesión cerrada correctamente."},
            status=status.HTTP_200_OK,
        )


class CrearUsuarioView(APIView):
    """
    Permite crear y consultar usuarios
    únicamente a administradores autenticados.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        GET /api/auth/usuarios/

        Solo Administrador puede consultar usuarios.
        La respuesta contiene únicamente campos seguros.
        """

        if not EsAdministrador().has_permission(request, self):
            return Response(
                {"detail": "No tiene permisos para consultar usuarios."},
                status=status.HTTP_403_FORBIDDEN,
            )

        usuarios = Usuario.objects.select_related(
            "rol"
        ).order_by("id")

        # Lista blanca de campos que pueden exponerse.
        # Nunca devolver password, hashes ni campos internos.
        datos = [
            {
                "id": usuario.pk,
                "email": usuario.email,
                "rut": usuario.rut,
                "nombre": usuario.nombre,
                "rol": usuario.rol.nombre,
            }
            for usuario in usuarios
        ]

        return Response(
            datos,
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        rol = getattr(request.user, "rol", None)

        if rol is None or rol.nombre != "administrador":
            return Response(
                {"detail": "No tiene permisos para crear usuarios."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CrearUsuarioSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        usuario = serializer.save()

        return Response(
            {
                "id": usuario.pk,
                "email": usuario.email,
                "rut": usuario.rut,
                "nombre": usuario.nombre,
                "rol": usuario.rol.nombre,
            },
            status=status.HTTP_201_CREATED,
        )


class CambiarPasswordView(APIView):
    """
    Permite cambiar la contraseña del usuario autenticado.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CambiarPasswordSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        serializer.save()

        return Response(
            {"detail": "Contraseña actualizada correctamente."},
            status=status.HTTP_200_OK,
        )
