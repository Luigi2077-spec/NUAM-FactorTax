
"""
Serializadores de seguridad y acceso.

Proyecto: NUAM-FactorTax
Contrato: AB#82
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from apps.cuentas.models import Rol, Usuario


class CrearUsuarioSerializer(serializers.Serializer):
    """
    Valida los datos para crear un usuario nuevo.
    """

    email = serializers.EmailField()
    rut = serializers.CharField(max_length=12)
    nombre = serializers.CharField(max_length=150)

    rol = serializers.SlugRelatedField(
        slug_field="nombre",
        queryset=Rol.objects.all(),
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        allow_blank=False,
    )

    def to_internal_value(self, data):
        if isinstance(data, dict):
            extras = set(data) - set(self.fields)
            if extras:
                raise serializers.ValidationError(
                    {"detail": "Campos no permitidos: " + ", ".join(sorted(map(str, extras)))}
                )
        return super().to_internal_value(data)

    def validate_email(self, value):
        email = Usuario.objects.normalize_email(value)

        if Usuario.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "Ya existe un usuario con ese correo."
            )

        return email

    def validate_rut(self, value):
        if Usuario.objects.filter(rut=value).exists():
            raise serializers.ValidationError(
                "Ya existe un usuario con ese RUT."
            )

        return value

    def validate(self, attrs):
        """
        Aplica los validadores de Django utilizando
        los atributos del usuario que se creará.
        """

        usuario = Usuario(
            email=attrs["email"],
            rut=attrs["rut"],
            nombre=attrs["nombre"],
            rol=attrs["rol"],
        )

        try:
            validate_password(
                attrs["password"],
                user=usuario,
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": error.messages}
            ) from error

        return attrs

    def create(self, validated_data):
        """
        Crea el usuario después de validar
        su contraseña.
        """

        return Usuario.objects.create_user(
            **validated_data
        )


class CambiarPasswordSerializer(serializers.Serializer):
    """
    Valida el cambio de contraseña de
    un usuario autenticado.
    """

    password_actual = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    password_nueva = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        usuario = self.context["request"].user

        if not usuario.check_password(
            attrs["password_actual"]
        ):
            raise serializers.ValidationError(
                {
                    "password_actual":
                        "La contraseña actual es incorrecta."
                }
            )

        try:
            validate_password(
                attrs["password_nueva"],
                user=usuario,
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password_nueva": error.messages}
            ) from error

        return attrs

    def save(self):
        usuario = self.context["request"].user

        usuario.set_password(
            self.validated_data["password_nueva"]
        )

        usuario.save(update_fields=["password"])

        return usuario
