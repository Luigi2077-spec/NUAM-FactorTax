
"""
Pruebas de creación de usuarios y cambio de contraseña.

Proyecto: NUAM-FactorTax
Módulo: Seguridad y acceso
Contrato: AB#82
"""

import pytest

from rest_framework.test import APIClient

from apps.cuentas.models import Rol, Usuario


# ============================================================
# FIXTURE: ADMINISTRADOR
# ============================================================

@pytest.fixture
def usuario_administrador(db):
    """
    Crea un administrador para realizar
    las pruebas de creación de usuarios.
    """

    rol = Rol.objects.create(
        nombre="administrador",
        descripcion="Administrador de pruebas",
    )

    return Usuario.objects.create_user(
        email="adminpruebas@ejemplo.cl",
        rut="12345678-5",
        nombre="Administrador Pruebas",
        password="ClaveAdmin123!",
        rol=rol,
    )


# ============================================================
# FIXTURE: USUARIO NORMAL
# ============================================================

@pytest.fixture
def usuario_normal(db):
    """
    Crea un usuario corredor para probar
    el cambio de contraseñas.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor de pruebas",
    )

    return Usuario.objects.create_user(
        email="corredorpruebas@ejemplo.cl",
        rut="23456789-6",
        nombre="Corredor Pruebas",
        password="ClaveActual123!",
        rol=rol,
    )


# ============================================================
# PRUEBA 1: RECHAZAR CONTRASEÑA DÉBIL AL CREAR USUARIO
# ============================================================

@pytest.mark.django_db
def test_administrador_no_puede_crear_usuario_con_password_debil(
    usuario_administrador,
):
    """
    Un administrador autenticado no puede crear
    usuarios con contraseñas débiles.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario_administrador
    )

    respuesta = cliente.post(
        "/api/auth/usuarios/",
        {
            "email": "nuevo@ejemplo.cl",
            "rut": "34567890-7",
            "nombre": "Usuario Nuevo",
            "rol": "administrador",
            "password": "debil123",
        },
        format="json",
    )

    assert respuesta.status_code == 400, respuesta.data

    assert not Usuario.objects.filter(
        email="nuevo@ejemplo.cl"
    ).exists()


# ============================================================
# PRUEBA 2: RECHAZAR CAMBIO A CONTRASEÑA DÉBIL
# ============================================================

@pytest.mark.django_db
def test_usuario_no_puede_cambiar_a_password_debil(
    usuario_normal,
):
    """
    Rechaza una contraseña nueva que
    no cumple la política de seguridad.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario_normal
    )

    respuesta = cliente.post(
        "/api/auth/cambiar-password/",
        {
            "password_actual": "ClaveActual123!",
            "password_nueva": "debil123",
        },
        format="json",
    )

    assert respuesta.status_code == 400, respuesta.data

    usuario_normal.refresh_from_db()

    assert usuario_normal.check_password(
        "ClaveActual123!"
    )


# ============================================================
# PRUEBA 3: CAMBIAR A CONTRASEÑA SEGURA
# ============================================================

@pytest.mark.django_db
def test_usuario_puede_cambiar_a_password_segura(
    usuario_normal,
):
    """
    Permite cambiar la contraseña cuando
    cumple los requisitos de seguridad.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario_normal
    )

    respuesta = cliente.post(
        "/api/auth/cambiar-password/",
        {
            "password_actual": "ClaveActual123!",
            "password_nueva": "NuevaClaveSegura456!",
        },
        format="json",
    )

    assert respuesta.status_code == 200, respuesta.data

    usuario_normal.refresh_from_db()

    assert usuario_normal.check_password(
        "NuevaClaveSegura456!"
    )

    # La contraseña anterior ya no debe funcionar.
    assert not usuario_normal.check_password(
        "ClaveActual123!"
    )


# ============================================================
# PRUEBA 4: RECHAZAR CONTRASEÑA ACTUAL INCORRECTA
# ============================================================

@pytest.mark.django_db
def test_usuario_no_puede_cambiar_password_sin_conocer_actual(
    usuario_normal,
):
    """
    El cambio de contraseña requiere
    conocer la contraseña actual.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario_normal
    )

    respuesta = cliente.post(
        "/api/auth/cambiar-password/",
        {
            "password_actual": "Incorrecta123!",
            "password_nueva": "NuevaClaveSegura456!",
        },
        format="json",
    )

    assert respuesta.status_code == 400, respuesta.data

    usuario_normal.refresh_from_db()

    assert usuario_normal.check_password(
        "ClaveActual123!"
    )


# ============================================================
# PRUEBA 5: ADMINISTRADOR CREA USUARIO CON CONTRASEÑA SEGURA
# ============================================================

@pytest.mark.django_db
def test_administrador_puede_crear_usuario_con_password_segura(
    usuario_administrador,
):
    """
    Un administrador autenticado puede crear
    un usuario con una contraseña segura.
    """

    # Asegurar que el rol corredor exista.
    Rol.objects.get_or_create(
        nombre="corredor",
        defaults={
            "descripcion": "Corredor de prueba",
        },
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario_administrador
    )

    respuesta = cliente.post(
        "/api/auth/usuarios/",
        {
            "email": "nuevo.seguro@ejemplo.cl",
            "rut": "45678901-2",
            "nombre": "Nuevo Usuario Seguro",
            "rol": "corredor",
            "password": "NuevaClaveSegura456!",
        },
        format="json",
    )

    assert respuesta.status_code == 201, respuesta.data

    # Comprobar que el usuario fue creado.
    usuario_nuevo = Usuario.objects.get(
        email="nuevo.seguro@ejemplo.cl"
    )

    assert usuario_nuevo.nombre == "Nuevo Usuario Seguro"

    assert usuario_nuevo.rol.nombre == "corredor"

    # Verificar que la contraseña no se guarda
    # directamente en texto plano.
    assert usuario_nuevo.password != "NuevaClaveSegura456!"

    # Verificar que Django reconoce la contraseña.
    assert usuario_nuevo.check_password(
        "NuevaClaveSegura456!"
    )

    # La API no debe devolver la contraseña
    # ni el hash almacenado.
    assert "password" not in respuesta.data
