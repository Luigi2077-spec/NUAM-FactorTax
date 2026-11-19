"""
Pruebas de las observaciones realizadas durante la revisión del PR #2.

Comprueban:

1. Una carga MONTO cuyo total es cero queda inválida
   durante la previsualización.

2. Una clave repetida dentro del mismo CSV deja
   la segunda fila con error.

3. Un token perteneciente a otro usuario devuelve
   el mismo HTTP 404 que un token inexistente.

4. Una previsualización sin filas válidas no puede
   confirmarse ni generar persistencia o auditoría.
"""
from io import BytesIO
from unittest.mock import Mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.calificaciones.models import (
    CalificacionTributaria,
    Instrumento,
    Mercado,
)
from apps.cargas.models import CargaArchivo
from apps.cargas.validacion import ErrorDeFila
from apps.cuentas.models import Corredor, Rol, Usuario


@pytest.fixture
def contexto_revision(db):
    """
    Crea los usuarios y datos maestros mínimos
    necesarios para las pruebas de revisión.
    """

    rol_corredor, _ = Rol.objects.get_or_create(
        nombre="corredor",
        defaults={
            "descripcion": "Corredor operador",
        },
    )

    corredor_uno = Corredor.objects.create(
        rut="76111111-1",
        razon_social="Corredora Uno",
        activo=True,
    )

    corredor_dos = Corredor.objects.create(
        rut="76222222-2",
        razon_social="Corredora Dos",
        activo=True,
    )

    usuario_uno = Usuario.objects.create_user(
        email="revision.uno@prueba.cl",
        rut="11111111-1",
        nombre="Corredor Uno",
        password="ClaveRevision123!",
        rol=rol_corredor,
        corredor=corredor_uno,
    )

    usuario_dos = Usuario.objects.create_user(
        email="revision.dos@prueba.cl",
        rut="22222222-2",
        nombre="Corredor Dos",
        password="ClaveRevision123!",
        rol=rol_corredor,
        corredor=corredor_dos,
    )

    mercado = Mercado.objects.create(
        codigo=91,
        nombre="Acciones",
    )

    instrumento = Instrumento.objects.create(
        mercado=mercado,
        nemo="REV-A",
        descripcion="Instrumento para revisión del PR",
        inscrito=True,
    )

    return {
        "usuario_uno": usuario_uno,
        "usuario_dos": usuario_dos,
        "corredor_uno": corredor_uno,
        "corredor_dos": corredor_dos,
        "instrumento": instrumento,
    }


def crear_fila_montos_en_cero():
    """
    Construye una fila MONTO con los 29 montos iguales a cero.
    """

    fila = {
        "ejercicio": "2026",
        "mercado": "Acciones",
        "instrumento": "REV-A",
        "secuencia": "1",
        "fecha_pago": "2026-06-15",
        "descripcion": "Montos con total cero",
        "dividendo": "500000",
    }

    for numero in range(8, 37):
        fila[f"monto_{numero}"] = "0"

    return fila


def crear_csv_con_clave_repetida():
    """
    Construye un CSV de factores con dos filas
    que contienen la misma clave de negocio.
    """

    columnas_base = [
        "ejercicio",
        "mercado",
        "instrumento",
        "secuencia",
        "fecha_pago",
        "descripcion",
        "dividendo",
    ]

    columnas_factores = [
        f"factor_{numero}"
        for numero in range(8, 37)
    ]

    encabezado = ",".join(
        columnas_base + columnas_factores
    )

    valores_factores = []

    for numero in range(8, 37):
        if numero <= 16:
            valores_factores.append("0.05000000")
        else:
            valores_factores.append("0.01000000")

    fila_uno = ",".join(
        [
            "2026",
            "Acciones",
            "REV-A",
            "5",
            "2026-07-15",
            "Primera fila",
            "100000",
        ]
        + valores_factores
    )

    fila_dos = ",".join(
        [
            "2026",
            "Acciones",
            "REV-A",
            "5",
            "2026-07-15",
            "Segunda fila repetida",
            "100000",
        ]
        + valores_factores
    )

    contenido = (
        encabezado
        + "\n"
        + fila_uno
        + "\n"
        + fila_dos
        + "\n"
    )

    return contenido.encode("utf-8")


@pytest.mark.django_db
def test_previsualizacion_monto_total_cero_marca_fila_con_error(
    contexto_revision,
):
    """
    calcular_factores debe ejecutarse durante la vista previa.

    Como los 29 montos suman cero, la fila debe generar
    ErrorDeFila y no puede pasar como válida.
    """

    from apps.cargas.views import _validar_fila

    fila = crear_fila_montos_en_cero()

    with pytest.raises(
        ErrorDeFila,
        match="total de los montos es cero",
    ):
        _validar_fila(
            fila_original=fila,
            tipo="MONTO",
            usuario=contexto_revision["usuario_uno"],
        )


@pytest.mark.django_db
def test_clave_repetida_dentro_del_csv_marca_segunda_fila_con_error(
    contexto_revision,
):
    """
    Dos filas con la misma clave de negocio no deben
    quedar ambas como válidas.
    """

    from apps.cargas.views import _leer_csv

    archivo = SimpleUploadedFile(
        name="factores_repetidos.csv",
        content=crear_csv_con_clave_repetida(),
        content_type="text/csv",
    )

    filas = _leer_csv(
        archivo=archivo,
        tipo="FACTOR",
        usuario=contexto_revision["usuario_uno"],
    )

    assert len(filas) == 2

    assert filas[0]["valida"] is True
    assert filas[0]["accion"] == "INSERTAR"

    assert filas[1]["valida"] is False
    assert filas[1]["accion"] is None

    assert "repetida" in filas[1]["motivo"].lower()


@pytest.mark.django_db
def test_token_de_otro_usuario_devuelve_el_mismo_404(
    contexto_revision,
    monkeypatch,
):
    """
    Un token ajeno no debe revelar que existe.

    El endpoint devuelve el mismo 404 utilizado
    para un token inexistente o vencido.
    """

    previsualizacion_ajena = {
        "usuario_id": contexto_revision[
            "usuario_dos"
        ].pk,
        "tipo": "FACTOR",
        "nombre_archivo": "archivo_ajeno.csv",
        "filas": [],
    }

    def obtener_token_ajeno(token):
        assert token == "token-ajeno"
        return previsualizacion_ajena

    monkeypatch.setattr(
        "apps.cargas.views.obtener_previsualizacion",
        obtener_token_ajeno,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=contexto_revision["usuario_uno"],
    )

    respuesta_ajena = cliente.post(
        "/api/cargas/confirmar/",
        {
            "token": "token-ajeno",
        },
        format="json",
    )

    assert respuesta_ajena.status_code == 404

    def obtener_token_inexistente(token):
        assert token == "token-inexistente"
        return None

    monkeypatch.setattr(
        "apps.cargas.views.obtener_previsualizacion",
        obtener_token_inexistente,
    )

    respuesta_inexistente = cliente.post(
        "/api/cargas/confirmar/",
        {
            "token": "token-inexistente",
        },
        format="json",
    )

    assert respuesta_inexistente.status_code == 404

    assert respuesta_ajena.data == respuesta_inexistente.data

@pytest.mark.django_db
def test_confirmar_sin_filas_validas_responde_400_sin_persistir(
    contexto_revision,
    monkeypatch,
):
    """
    Una previsualización sin filas válidas no debe producir
    una carga vacía ni una entrada de auditoría.

    La confirmación rechazada tampoco consume el token.
    """

    usuario = contexto_revision["usuario_uno"]

    previsualizacion = {
        "usuario_id": usuario.pk,
        "tipo": "MONTO",
        "nombre_archivo": "montos_cero.csv",
        "filas": [
            {
                "numero_fila": 2,
                "valida": False,
                "motivo": (
                    "El total de los montos es cero: "
                    "no se pueden calcular factores"
                ),
                "accion": None,
                "datos": None,
            },
            {
                "numero_fila": 3,
                "valida": False,
                "motivo": (
                    "El total de los montos es cero: "
                    "no se pueden calcular factores"
                ),
                "accion": None,
                "datos": None,
            },
        ],
    }

    obtener_mock = Mock(
        return_value=previsualizacion,
    )

    registrar_mock = Mock()
    eliminar_mock = Mock()
    guardar_fila_mock = Mock()

    monkeypatch.setattr(
        "apps.cargas.views.obtener_previsualizacion",
        obtener_mock,
    )

    monkeypatch.setattr(
        "apps.cargas.views.registrar",
        registrar_mock,
    )

    monkeypatch.setattr(
        "apps.cargas.views.eliminar_previsualizacion",
        eliminar_mock,
    )

    monkeypatch.setattr(
        "apps.cargas.views.guardar_fila",
        guardar_fila_mock,
    )

    cargas_antes = CargaArchivo.objects.count()

    calificaciones_antes = (
        CalificacionTributaria.objects.count()
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=usuario,
    )

    respuesta = cliente.post(
        "/api/cargas/confirmar/",
        {
            "token": "token-sin-filas-validas",
        },
        format="json",
    )

    assert respuesta.status_code == 400

    assert respuesta.data == {
        "detalle": (
            "La previsualización no contiene "
            "filas válidas para confirmar"
        ),
    }

    assert (
        CargaArchivo.objects.count()
        == cargas_antes
    )

    assert (
        CalificacionTributaria.objects.count()
        == calificaciones_antes
    )

    guardar_fila_mock.assert_not_called()
    registrar_mock.assert_not_called()

    # La confirmación fue rechazada, por lo que el token
    # debe permanecer disponible hasta vencer por TTL.
    eliminar_mock.assert_not_called()

    obtener_mock.assert_called_once_with(
        "token-sin-filas-validas"
    )
