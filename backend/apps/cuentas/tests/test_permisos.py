
"""
Pruebas de permisos por rol del módulo Seguridad y acceso.

Contrato: punto 5 - RBAC.
Proyecto: NUAM-FactorTax.
Responsable: Jorge - AB#82.
"""

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.cuentas.permisos import (
    nombre_rol,
    EsAuditor,
    EsCorredor,
    EsAdministrador,
)


# ==========================================
# PRUEBA 1: USUARIO ANÓNIMO
# ==========================================

def test_usuario_anonimo_no_tiene_rol():
    request = SimpleNamespace(
        user=AnonymousUser()
    )

    resultado = nombre_rol(request)

    assert resultado is None


# ==========================================
# PRUEBA 2: USUARIO SIN ROL
# ==========================================

def test_usuario_sin_rol_no_obtiene_permisos():
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=None
    )

    request = SimpleNamespace(user=usuario)

    resultado = nombre_rol(request)

    assert resultado is None


# ==========================================
# PRUEBA 3: AUDITOR NO PUEDE ESCRIBIR
# ==========================================

def test_auditor_no_puede_escribir():
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre="auditor")
    )

    request = SimpleNamespace(
        user=usuario,
        method="POST"
    )

    permiso = EsAuditor()

    assert permiso.has_permission(request, None) is False


# ==========================================
# PRUEBA 4: AUDITOR SOLO LECTURA
# ==========================================

@pytest.mark.parametrize(
    "metodo, permitido",
    [
        ("GET", True),
        ("HEAD", True),
        ("OPTIONS", True),
        ("POST", False),
        ("PUT", False),
        ("PATCH", False),
        ("DELETE", False),
    ],
)
def test_auditor_solo_lectura(metodo, permitido):
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre="auditor")
    )

    request = SimpleNamespace(
        user=usuario,
        method=metodo
    )

    permiso = EsAuditor()

    resultado = permiso.has_permission(request, None)

    assert resultado is permitido


# ==========================================
# PRUEBA 5: PERMISOS DEL CORREDOR
# ==========================================

@pytest.mark.parametrize(
    "rol, permitido",
    [
        ("corredor", True),
        ("auditor", False),
        ("administrador", False),
    ],
)
def test_solo_corredor_tiene_permiso_de_corredor(
    rol, permitido
):
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre=rol)
    )

    request = SimpleNamespace(
        user=usuario,
        method="GET"
    )

    permiso = EsCorredor()

    resultado = permiso.has_permission(request, None)

    assert resultado is permitido


# ==========================================
# PRUEBA 6: PERMISOS DEL ADMINISTRADOR
# ==========================================

@pytest.mark.parametrize(
    "rol, permitido",
    [
        ("administrador", True),
        ("corredor", False),
        ("auditor", False),
    ],
)
def test_solo_administrador_tiene_permiso(
    rol, permitido
):
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre=rol)
    )

    request = SimpleNamespace(
        user=usuario,
        method="GET"
    )

    permiso = EsAdministrador()

    resultado = permiso.has_permission(request, None)

    assert resultado is permitido
