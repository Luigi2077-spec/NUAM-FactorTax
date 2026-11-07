"""Calificaciones tributarias (DER de PI). Cambios en este archivo: solo el Scrum Master."""
from django.conf import settings
from django.db import models


class Mercado(models.Model):
    codigo = models.PositiveSmallIntegerField(unique=True)
    nombre = models.CharField(max_length=50)

    class Meta:
        db_table = "mercado"

    def __str__(self):
        return self.nombre


class Instrumento(models.Model):
    mercado = models.ForeignKey(Mercado, on_delete=models.PROTECT, related_name="instrumentos")
    nemo = models.CharField(max_length=20)
    descripcion = models.CharField(max_length=200, blank=True)
    inscrito = models.BooleanField(default=True)

    class Meta:
        db_table = "instrumento"
        constraints = [
            models.UniqueConstraint(fields=["mercado", "nemo"], name="uq_instrumento_mercado_nemo"),
        ]

    def __str__(self):
        return self.nemo


class CatalogoFactor(models.Model):
    numero = models.PositiveSmallIntegerField(unique=True)
    nombre = models.CharField(max_length=100)

    class Meta:
        db_table = "catalogo_factor"
        ordering = ["numero"]

    def __str__(self):
        return f"{self.numero} - {self.nombre}"


class CalificacionTributaria(models.Model):
    class Origen(models.TextChoices):
        CORREDOR = "CORREDOR", "Corredor"
        BOLSA = "BOLSA", "Bolsa"

    class FuenteIngreso(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        MASIVA = "MASIVA", "Carga masiva"
        SISTEMA = "SISTEMA", "Sistema"

    instrumento = models.ForeignKey(Instrumento, on_delete=models.PROTECT, related_name="calificaciones")
    corredor = models.ForeignKey("cuentas.Corredor", on_delete=models.PROTECT, related_name="calificaciones")
    carga = models.ForeignKey(
        "cargas.CargaArchivo", null=True, blank=True, on_delete=models.SET_NULL, related_name="calificaciones"
    )
    usuario_ult_mod = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="calificaciones_modificadas"
    )

    ejercicio = models.PositiveSmallIntegerField()
    secuencia_evento = models.PositiveIntegerField()
    fecha_pago = models.DateField()
    descripcion = models.CharField(max_length=200, blank=True)
    dividendo = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    valor_historico = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    factor_actualizacion = models.DecimalField(max_digits=10, decimal_places=8, default=0)
    acogido_isfut = models.BooleanField(default=False)
    pendiente = models.BooleanField(default=False)
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.CORREDOR)
    fuente_ingreso = models.CharField(max_length=10, choices=FuenteIngreso.choices, default=FuenteIngreso.MANUAL)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_ult_modificacion = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "calificacion_tributaria"
        constraints = [
            # Clave de Upsert (texto de PI): ejercicio + instrumento + secuencia + corredor.
            # El mercado queda implícito en el instrumento. Ver docs/DECISIONES.md
            models.UniqueConstraint(
                fields=["ejercicio", "instrumento", "secuencia_evento", "corredor"],
                name="uq_calificacion_clave",
            ),
        ]

    def __str__(self):
        return f"{self.instrumento} {self.ejercicio}/{self.secuencia_evento}"


class CalificacionFactor(models.Model):
    """Valor de un factor (8 decimales) de una calificación."""

    calificacion = models.ForeignKey(CalificacionTributaria, on_delete=models.CASCADE, related_name="factores")
    factor = models.ForeignKey(CatalogoFactor, on_delete=models.PROTECT)
    valor = models.DecimalField(max_digits=10, decimal_places=8)

    class Meta:
        db_table = "calificacion_factor"
        constraints = [
            models.UniqueConstraint(fields=["calificacion", "factor"], name="uq_califfactor_calif_factor"),
        ]


class CalificacionMonto(models.Model):
    """Monto ingresado para un factor de una calificación."""

    calificacion = models.ForeignKey(CalificacionTributaria, on_delete=models.CASCADE, related_name="montos")
    factor = models.ForeignKey(CatalogoFactor, on_delete=models.PROTECT)
    monto = models.DecimalField(max_digits=18, decimal_places=4)

    class Meta:
        db_table = "calificacion_monto"
        constraints = [
            models.UniqueConstraint(fields=["calificacion", "factor"], name="uq_califmonto_calif_factor"),
        ]
