"""Registro de cargas masivas CSV (DER de PI). Cambios en este archivo: solo el Scrum Master."""
from django.conf import settings
from django.db import models


class CargaArchivo(models.Model):
    class Tipo(models.TextChoices):
        FACTOR = "FACTOR", "Factores"
        MONTO = "MONTO", "Montos"

    class Estado(models.TextChoices):
        CONFIRMADA = "CONFIRMADA", "Confirmada"
        CON_ERRORES = "CON_ERRORES", "Confirmada con errores"
        RECHAZADA = "RECHAZADA", "Rechazada"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cargas")
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    nombre_archivo = models.CharField(max_length=255)
    fecha_hora = models.DateTimeField(auto_now_add=True)
    total = models.PositiveIntegerField(default=0)
    ok = models.PositiveIntegerField(default=0)
    con_error = models.PositiveIntegerField(default=0)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.CONFIRMADA)

    class Meta:
        db_table = "carga_archivo"

    def __str__(self):
        return f"{self.nombre_archivo} ({self.tipo})"
