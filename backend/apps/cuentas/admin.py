from django.contrib import admin

from .models import Corredor, Rol, Usuario

admin.site.register(Corredor)
admin.site.register(Rol)
admin.site.register(Usuario)
