from django.contrib import admin

from .models import CalificacionTributaria, CatalogoFactor, Instrumento, Mercado

admin.site.register(Mercado)
admin.site.register(Instrumento)
admin.site.register(CatalogoFactor)
admin.site.register(CalificacionTributaria)
