"""Serializers de Calificaciones. Lista explícita de campos permitidos (CP-SEC-12)."""
from rest_framework import serializers

from .models import CalificacionTributaria

# Se aceptan en el cuerpo, pero no son campos del modelo: los procesa la vista.
ENTRADAS_DE_FACTORES = {"montos", "factores"}


def a_texto(decimal):
    """Decimal -> texto sin notación científica (Decimal('0E-8') se mostraría como '0E-8')."""
    return format(decimal, "f")


class CalificacionSerializer(serializers.ModelSerializer):
    mercado = serializers.IntegerField(source="instrumento.mercado.codigo", read_only=True)
    instrumento_nemo = serializers.CharField(source="instrumento.nemo", read_only=True)

    class Meta:
        model = CalificacionTributaria
        fields = [
            "id", "mercado", "instrumento", "instrumento_nemo", "ejercicio", "secuencia_evento", "fecha_pago",
            "descripcion", "dividendo", "valor_historico", "factor_actualizacion",
            "acogido_isfut", "pendiente", "origen", "fuente_ingreso",
            "fecha_creacion", "fecha_ult_modificacion",
        ]
        # corredor, usuario_ult_mod y fuente_ingreso los pone el servidor, nunca el cliente
        read_only_fields = ["id", "mercado", "instrumento_nemo", "fuente_ingreso", "fecha_creacion", "fecha_ult_modificacion"]

    def validate(self, attrs):
        # Rechaza campos desconocidos: corredor, id_corredor, rol, etc. (CP-SEC-12)
        extras = set(self.initial_data) - set(self.fields) - ENTRADAS_DE_FACTORES
        if extras:
            raise serializers.ValidationError(
                {"detail": "Campos no permitidos: " + ", ".join(sorted(map(str, extras)))}
            )
        # HU02: la secuencia del evento debe ser superior a 10.000 (la ingresa el corredor)
        secuencia = attrs.get("secuencia_evento")
        if secuencia is not None and secuencia <= 10000:
            raise serializers.ValidationError(
                {"detail": "La secuencia del evento debe ser superior a 10.000"}
            )
        # Clave única: ejercicio + instrumento + secuencia + corredor
        corredor = self.context["request"].user.corredor
        base = self.instance

        def valor(campo):
            return attrs[campo] if campo in attrs else getattr(base, campo, None)

        repetida = CalificacionTributaria.objects.filter(
            corredor=corredor,
            instrumento=valor("instrumento"),
            ejercicio=valor("ejercicio"),
            secuencia_evento=valor("secuencia_evento"),
        )
        if base is not None:
            repetida = repetida.exclude(pk=base.pk)
        if repetida.exists():
            raise serializers.ValidationError(
                {"detail": "Ya existe una calificación con ese ejercicio, instrumento y secuencia"}
            )
        return attrs


class CalificacionDetalleSerializer(CalificacionSerializer):
    factores = serializers.SerializerMethodField()
    montos = serializers.SerializerMethodField()

    class Meta(CalificacionSerializer.Meta):
        fields = CalificacionSerializer.Meta.fields + ["factores", "montos"]

    def get_factores(self, obj):
        filas = sorted(obj.factores.all(), key=lambda f: f.factor.numero)
        return {str(f.factor.numero): a_texto(f.valor) for f in filas}

    def get_montos(self, obj):
        filas = sorted(obj.montos.all(), key=lambda m: m.factor.numero)
        return {str(m.factor.numero): a_texto(m.monto) for m in filas}