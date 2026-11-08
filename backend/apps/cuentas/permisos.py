
"""
Permisos por rol (matriz de PI 4.1.2).

Regla de seguridad:
Toda acción que no esté permitida explícitamente
queda denegada (principio de mínimo privilegio).
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission


def nombre_rol(request):
    """
    Obtiene el nombre del rol del usuario autenticado.

    Si el usuario no está autenticado o no tiene
    un rol asignado, devuelve None.
    """

    usuario = request.user

    # Denegar acceso si el usuario no está autenticado.
    if not usuario or not usuario.is_authenticated:
        return None

    # Verificar que el usuario tenga un rol asignado.
    rol = getattr(usuario, "rol", None)

    if rol is None:
        return None

    return rol.nombre


class EsCorredor(BasePermission):
    """
    Corredor Operador.

    Permite el acceso a usuarios con rol corredor.
    El aislamiento de datos por corredora debe
    comprobarse también en las vistas y consultas.
    """

    def has_permission(self, request, view):
        return nombre_rol(request) == "corredor"


class EsAuditor(BasePermission):
    """
    Auditor.

    Permite únicamente operaciones de lectura:
    GET, HEAD y OPTIONS.

    Las operaciones de escritura quedan denegadas.
    """

    def has_permission(self, request, view):
        return (
            nombre_rol(request) == "auditor"
            and request.method in SAFE_METHODS
        )


class EsAdministrador(BasePermission):
    """
    Administrador Nuam.

    Comprueba que el usuario tenga rol administrador.
    El acceso debe limitarse a usuarios y parámetros
    en las vistas correspondientes.

    No debe acceder a factores privados de corredoras.
    """

    def has_permission(self, request, view):
        return nombre_rol(request) == "administrador"
