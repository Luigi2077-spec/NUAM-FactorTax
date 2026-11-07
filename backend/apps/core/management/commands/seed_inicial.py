"""Carga datos iniciales de demostración. Se puede ejecutar varias veces sin duplicar nada.

Uso:  python manage.py seed_inicial
"""
from django.core.management.base import BaseCommand

from apps.calificaciones.models import CatalogoFactor, Instrumento, Mercado
from apps.cuentas.models import Corredor, Rol

ROLES = [
    ("administrador", "Administrador Nuam: configura parámetros y gestiona usuarios"),
    ("corredor", "Corredor Operador: gestiona las calificaciones de su corredora"),
    ("auditor", "Auditor / Oficial de Cumplimiento: solo lectura y bitácora"),
]
# Códigos de mercado provisorios (confirmar con Nuam).
MERCADOS = [(1, "Acciones"), (2, "CFI"), (3, "Fondos mutuos")]
# Instrumentos de la pantalla de ejemplo del prototipo.
INSTRUMENTOS = [
    ("ABC-A", 1, "Acción ABC serie A"),
    ("GHI-B", 1, "Acción GHI serie B"),
    ("XYZ-F", 3, "Fondo mutuo XYZ"),
    ("DEF-C", 2, "CFI DEF"),
    ("JKL-D", 2, "CFI JKL"),
]


class Command(BaseCommand):
    help = "Carga roles, mercados, instrumentos, catálogo de 29 factores (8 al 36) y una corredora de demo."

    def handle(self, *args, **options):
        for nombre, descripcion in ROLES:
            Rol.objects.get_or_create(nombre=nombre, defaults={"descripcion": descripcion})

        mercados = {}
        for codigo, nombre in MERCADOS:
            mercados[codigo], _ = Mercado.objects.get_or_create(codigo=codigo, defaults={"nombre": nombre})

        for nemo, codigo, descripcion in INSTRUMENTOS:
            Instrumento.objects.get_or_create(
                mercado=mercados[codigo], nemo=nemo, defaults={"descripcion": descripcion}
            )

        # 29 factores numerados del 8 al 36 (igual que el prototipo). Nombres provisorios.
        for numero in range(8, 37):
            CatalogoFactor.objects.get_or_create(numero=numero, defaults={"nombre": f"Factor {numero}"})

        # RUT ficticio solo para demostración.
        Corredor.objects.get_or_create(rut="76.000.000-0", defaults={"razon_social": "Corredora Demo S.A."})

        self.stdout.write(self.style.SUCCESS("Datos iniciales cargados."))
