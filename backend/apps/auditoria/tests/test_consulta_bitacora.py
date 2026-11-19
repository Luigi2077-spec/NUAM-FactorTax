"""
Pruebas de filtros y paginación de la consulta de bitácora.

MongoDB se simula completamente. Estas pruebas no escriben,
modifican ni eliminan documentos en una instancia real.
"""

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
from rest_framework.test import APIClient

from apps.cargas.tests.test_contrato_cargas import (
    datos_carga,
)


class CursorSimulado:
    """
    Cursor mínimo que reproduce las operaciones utilizadas por
    ConsultarBitacoraView: sort, skip, limit e iteración.
    """

    def __init__(self, documentos):
        self.documentos = list(documentos)
        self.campo_orden = None
        self.direccion_orden = None
        self.cantidad_skip = 0
        self.cantidad_limit = None

    def sort(self, campo, direccion):
        self.campo_orden = campo
        self.direccion_orden = direccion

        reverso = direccion == -1

        self.documentos.sort(
            key=lambda documento: documento.get(campo),
            reverse=reverso,
        )

        return self

    def skip(self, cantidad):
        self.cantidad_skip = cantidad
        self.documentos = self.documentos[cantidad:]
        return self

    def limit(self, cantidad):
        self.cantidad_limit = cantidad
        self.documentos = self.documentos[:cantidad]
        return self

    def __iter__(self):
        return iter(self.documentos)


class ColeccionSimulada:
    """
    Colección simulada que registra el filtro recibido y devuelve
    documentos compatibles con la vista de Auditoría.
    """

    def __init__(self, documentos):
        self.documentos = list(documentos)
        self.filtro_count = None
        self.filtro_find = None
        self.cursor = None

    def count_documents(self, filtros):
        self.filtro_count = filtros
        return len(self.documentos)

    def find(self, filtros):
        self.filtro_find = filtros
        self.cursor = CursorSimulado(
            self.documentos,
        )
        return self.cursor


class BaseMongoSimulada:
    """
    Simula bd_mongo()[COLECCION].
    """

    def __init__(self, coleccion):
        self.coleccion = coleccion
        self.nombre_coleccion = None

    def __getitem__(self, nombre):
        self.nombre_coleccion = nombre
        return self.coleccion


def _documentos():
    return [
        {
            "_id": "documento-1",
            "usuario_id": 10,
            "id_calificacion": 101,
            "accion": "INGRESO",
            "fecha_hora": datetime(
                2026,
                11,
                17,
                10,
                0,
                tzinfo=timezone.utc,
            ),
        },
        {
            "_id": "documento-2",
            "usuario_id": 20,
            "id_calificacion": 202,
            "accion": "CARGA",
            "fecha_hora": datetime(
                2026,
                11,
                18,
                11,
                0,
                tzinfo=timezone.utc,
            ),
        },
        {
            "_id": "documento-3",
            "usuario_id": 20,
            "id_calificacion": 303,
            "accion": "CARGA",
            "fecha_hora": datetime(
                2026,
                11,
                19,
                12,
                0,
                tzinfo=timezone.utc,
            ),
        },
    ]


def _preparar_mongo(monkeypatch, documentos=None):
    coleccion = ColeccionSimulada(
        documentos or _documentos(),
    )

    base = BaseMongoSimulada(
        coleccion,
    )

    mongo_mock = Mock(
        return_value=base,
    )

    monkeypatch.setattr(
        "apps.auditoria.views.bd_mongo",
        mongo_mock,
    )

    return coleccion, base, mongo_mock


@pytest.mark.django_db
def test_auditoria_aplica_todos_los_filtros(
    datos_carga,
    monkeypatch,
):
    """
    Verifica construcción real del filtro Mongo para fecha,
    usuario, calificación y acción.
    """

    coleccion, base, mongo_mock = _preparar_mongo(
        monkeypatch,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta = cliente.get(
        "/api/auditoria/",
        {
            "fecha_desde": "2026-11-18",
            "fecha_hasta": "2026-11-19",
            "usuario": "20",
            "calificacion": "202",
            "accion": "carga",
        },
    )

    assert respuesta.status_code == 200

    filtro = coleccion.filtro_find

    assert coleccion.filtro_count == filtro
    assert filtro["usuario_id"] == 20
    assert filtro["id_calificacion"] == 202
    assert filtro["accion"] == "CARGA"

    assert "fecha_hora" in filtro
    assert "$gte" in filtro["fecha_hora"]
    assert "$lte" in filtro["fecha_hora"]

    assert (
        filtro["fecha_hora"]["$gte"].isoformat()
        == "2026-11-18T00:00:00+00:00"
    )

    assert (
        filtro["fecha_hora"]["$lte"].date().isoformat()
        == "2026-11-19"
    )

    mongo_mock.assert_called_once()

    assert base.nombre_coleccion is not None


@pytest.mark.django_db
def test_auditoria_aplica_paginacion_y_orden(
    datos_carga,
    monkeypatch,
):
    """
    La segunda página de dos elementos utiliza skip=2,
    limit=2 y orden descendente por fecha_hora.
    """

    coleccion, _, _ = _preparar_mongo(
        monkeypatch,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta = cliente.get(
        "/api/auditoria/",
        {
            "pagina": "2",
            "por_pagina": "2",
        },
    )

    assert respuesta.status_code == 200

    assert respuesta.data["pagina"] == 2
    assert respuesta.data["por_pagina"] == 2
    assert respuesta.data["total"] == 3

    cursor = coleccion.cursor

    assert cursor.campo_orden == "fecha_hora"
    assert cursor.direccion_orden == -1
    assert cursor.cantidad_skip == 2
    assert cursor.cantidad_limit == 2

    resultados = respuesta.data["resultados"]

    assert len(resultados) == 1
    assert resultados[0]["id"] == "documento-1"
    assert resultados[0]["accion"] == "INGRESO"

    assert (
        resultados[0]["fecha_hora"]
        == "2026-11-17T10:00:00+00:00"
    )


@pytest.mark.django_db
def test_auditoria_limita_por_pagina_a_100(
    datos_carga,
    monkeypatch,
):
    """
    Aunque el cliente solicite más resultados, la vista aplica
    el máximo contractual de cien por página.
    """

    coleccion, _, _ = _preparar_mongo(
        monkeypatch,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta = cliente.get(
        "/api/auditoria/",
        {
            "pagina": "1",
            "por_pagina": "500",
        },
    )

    assert respuesta.status_code == 200
    assert respuesta.data["pagina"] == 1
    assert respuesta.data["por_pagina"] == 100

    assert coleccion.cursor.cantidad_skip == 0
    assert coleccion.cursor.cantidad_limit == 100


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("parametro", "valor", "detalle_esperado"),
    [
        (
            "usuario",
            "texto",
            "usuario debe ser numérico",
        ),
        (
            "calificacion",
            "texto",
            "calificacion debe ser numérica",
        ),
        (
            "accion",
            "accion-inexistente",
            "Acción no válida",
        ),
        (
            "fecha_desde",
            "19-11-2026",
            "fecha_desde debe usar YYYY-MM-DD",
        ),
        (
            "fecha_hasta",
            "mañana",
            "fecha_hasta debe usar YYYY-MM-DD",
        ),
    ],
)
def test_auditoria_rechaza_filtros_invalidos(
    datos_carga,
    monkeypatch,
    parametro,
    valor,
    detalle_esperado,
):
    """
    Los parámetros inválidos responden 400 antes de consultar
    MongoDB.
    """

    mongo_mock = Mock()

    monkeypatch.setattr(
        "apps.auditoria.views.bd_mongo",
        mongo_mock,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta = cliente.get(
        "/api/auditoria/",
        {
            parametro: valor,
        },
    )

    assert respuesta.status_code == 400

    assert respuesta.data["detalle"] == detalle_esperado

    mongo_mock.assert_not_called()


@pytest.mark.django_db
def test_corredor_no_consulta_auditoria_simulada(
    datos_carga,
    monkeypatch,
):
    """
    El control de permisos responde 403 antes de consultar
    MongoDB.
    """

    mongo_mock = Mock()

    monkeypatch.setattr(
        "apps.auditoria.views.bd_mongo",
        mongo_mock,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["usuario"],
    )

    respuesta = cliente.get(
        "/api/auditoria/",
    )

    assert respuesta.status_code == 403
    mongo_mock.assert_not_called()
    