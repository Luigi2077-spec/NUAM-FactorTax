"""Permisos por rol (matriz de PI 4.1.2). Versión base: el módulo Seguridad la completa y endurece.

Regla: toda acción que no esté permitida explícitamente queda denegada (mínimo privilegio).
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission


def nombre_rol(request):
    usuario = request.user
    if not usuario or not usuario.is_authenticated:
        return None
    return usuario.rol.nombre


class EsCorredor(BasePermission):
    """Corredor Operador: lectura y escritura sobre su propia corredora."""

    def has_permission(self, request, view):
        return nombre_rol(request) == "corredor"


class EsAuditor(BasePermission):
    """Auditor: solo lectura (GET/HEAD/OPTIONS). POST, PUT y DELETE responden 403."""

    def has_permission(self, request, view):
        return nombre_rol(request) == "auditor" and request.method in SAFE_METHODS


class EsAdministrador(BasePermission):
    """Administrador Nuam: parámetros y usuarios. No ve factores privados de las corredoras."""

    def has_permission(self, request, view):
        return nombre_rol(request) == "administrador"
