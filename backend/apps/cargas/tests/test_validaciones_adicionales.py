"""
Pruebas adicionales del contrato de cargas CSV.

Estas pruebas no utilizan Redis ni MongoDB reales.
"""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.calificaciones.models import (
    CalificacionTributaria,
    CatalogoFactor,
)
from apps.core.management.commands.seed_inicial import (
    INSTRUMENTOS,
    MERCADOS,
)
from apps.cargas.models import CargaArchivo
from apps.cargas.servicios import (
    TTL_PREVISUALIZACION,
    guardar_previsualizacion,
)
from apps.cargas.validacion import (
    ErrorDeFormato,
    MAXIMO_BYTES,
    validar_archivo,
)
from apps.cargas.views import _leer_csv

# Reutiliza la preparación de usuarios, corredoras,
# mercado e instrumento creada para la revisión del PR.
from apps.cargas.tests.test_revision_pr import (
    contexto_revision,
)


def _columnas(tipo):
    columnas = [
        "ejercicio",
        "mercado",
        "instrumento",
        "secuencia",
        "fecha_pago",
        "descripcion",
        "dividendo",
    ]

    prefijo = (
        "factor"
        if tipo == "FACTOR"
        else "monto"
    )

    columnas.extend(
        f"{prefijo}_{numero}"
        for numero in range(8, 37)
    )

    return columnas


def _fila_factor(
    instrumento="REV-A",
    secuencia="1",
    descripcion="Fila válida",
):
    fila = {
        "ejercicio": "2026",
        "mercado": "Acciones",
        "instrumento": instrumento,
        "secuencia": secuencia,
        "fecha_pago": "2026-06-15",
        "descripcion": descripcion,
        "dividendo": "500000",
    }

    for numero in range(8, 37):
        fila[f"factor_{numero}"] = (
            "0.05000000"
            if numero <= 16
            else "0.01000000"
        )

    return fila


def _fila_monto(
    instrumento="REV-A",
    secuencia="1",
    descripcion="Fila válida",
):
    fila = {
        "ejercicio": "2026",
        "mercado": "Acciones",
        "instrumento": instrumento,
        "secuencia": secuencia,
        "fecha_pago": "2026-06-15",
        "descripcion": descripcion,
        "dividendo": "500000",
    }

    for numero in range(8, 37):
        fila[f"monto_{numero}"] = "1000"

    return fila


def _csv(tipo, filas):
    columnas = _columnas(tipo)

    lineas = [
        ",".join(columnas),
    ]

    for fila in filas:
        lineas.append(
            ",".join(
                str(fila.get(columna, ""))
                for columna in columnas
            )
        )

    return (
        "\n".join(lineas) + "\n"
    ).encode("utf-8")


@pytest.mark.django_db
def test_previsualizacion_no_guarda_en_postgresql(
    contexto_revision,
    monkeypatch,
):
    """
    Previsualizar genera el token y el resumen, pero no crea
    CargaArchivo ni CalificacionTributaria.
    """

    usuario = contexto_revision["usuario_uno"]

    guardar_mock = Mock(
        return_value="token-previsualizacion",
    )

    monkeypatch.setattr(
        "apps.cargas.views.guardar_previsualizacion",
        guardar_mock,
    )

    cargas_antes = CargaArchivo.objects.count()

    calificaciones_antes = (
        CalificacionTributaria.objects.count()
    )

    archivo = SimpleUploadedFile(
        "factores.csv",
        _csv(
            "FACTOR",
            [
                _fila_factor(
                    secuencia="101",
                ),
            ],
        ),
        content_type="text/csv",
    )

    cliente = APIClient()
    cliente.force_authenticate(user=usuario)

    respuesta = cliente.post(
        "/api/cargas/previsualizar/",
        {
            "tipo": "FACTOR",
            "archivo": archivo,
        },
        format="multipart",
    )

    assert respuesta.status_code == 200

    assert respuesta.data["token"] == (
        "token-previsualizacion"
    )

    assert respuesta.data["resumen"]["ok"] == 1

    assert (
        CargaArchivo.objects.count()
        == cargas_antes
    )

    assert (
        CalificacionTributaria.objects.count()
        == calificaciones_antes
    )

    guardar_mock.assert_called_once()


@pytest.mark.parametrize(
    ("tipo", "nombre_archivo"),
    [
        ("FACTOR", "factores.csv"),
        ("MONTO", "montos.csv"),
    ],
)
def test_plantilla_se_acepta_en_previsualizacion(
    monkeypatch,
    tipo,
    nombre_archivo,
):
    usuario = SimpleNamespace(
        is_authenticated=True,
        rol=SimpleNamespace(nombre="corredor"),
        corredor=SimpleNamespace(pk=1),
        pk=1,
    )
    nombres_mercado = dict(MERCADOS)
    instrumentos_sembrados = {
        (nemo, nombres_mercado[codigo])
        for nemo, codigo, _ in INSTRUMENTOS
    }

    class InstrumentosSembrados:
        def select_related(self, *_):
            return self

        def get(self, **filters):
            assert (
                filters["nemo"],
                filters["mercado__nombre__iexact"],
            ) in instrumentos_sembrados
            assert filters["inscrito"] is True
            return SimpleNamespace(pk=1)

    consulta_calificaciones = Mock()
    consulta_calificaciones.objects.filter.return_value.exists.return_value = (
        False
    )
    monkeypatch.setattr(
        "apps.cargas.views.Instrumento.objects",
        InstrumentosSembrados(),
    )
    monkeypatch.setattr(
        "apps.cargas.views.CalificacionTributaria.objects",
        consulta_calificaciones.objects,
    )
    monkeypatch.setattr(
        "apps.cargas.views.guardar_previsualizacion",
        Mock(return_value="token-plantilla"),
    )
    ruta_plantilla = (
        Path(__file__).resolve().parents[4]
        / "frontend"
        / "plantillas"
        / nombre_archivo
    )
    archivo = SimpleUploadedFile(
        nombre_archivo,
        ruta_plantilla.read_bytes(),
        content_type="text/csv",
    )
    cliente = APIClient()
    cliente.force_authenticate(user=usuario)

    respuesta = cliente.post(
        "/api/cargas/previsualizar/",
        {
            "tipo": tipo,
            "archivo": archivo,
        },
        format="multipart",
    )

    assert respuesta.status_code == 200
    assert respuesta.data["resumen"]["ok"] == 1
    assert respuesta.data["resumen"]["con_error"] == 0
    assert respuesta.data["filas"][0]["valida"] is True


def test_archivo_mayor_de_10_mb_se_rechaza():
    contenido = b"a" * (
        MAXIMO_BYTES + 1
    )

    with pytest.raises(
        ErrorDeFormato,
        match="tamaño máximo de 10 MB",
    ):
        validar_archivo(
            "demasiado_grande.csv",
            contenido,
        )


def test_archivo_no_utf8_se_rechaza():
    contenido_invalido = b"\xff\xfe\xfa"

    with pytest.raises(
        ErrorDeFormato,
        match="codificado en UTF-8",
    ):
        validar_archivo(
            "no_utf8.csv",
            contenido_invalido,
        )


@pytest.mark.django_db
def test_instrumento_inexistente_afecta_solo_su_fila(
    contexto_revision,
):
    usuario = contexto_revision["usuario_uno"]

    filas = _leer_csv(
        SimpleUploadedFile(
            "instrumento_inexistente.csv",
            _csv(
                "FACTOR",
                [
                    _fila_factor(
                        instrumento="REV-A",
                        secuencia="201",
                    ),
                    _fila_factor(
                        instrumento="NO-EXISTE",
                        secuencia="202",
                    ),
                ],
            ),
        ),
        "FACTOR",
        usuario,
    )

    assert len(filas) == 2
    assert filas[0]["valida"] is True
    assert filas[1]["valida"] is False

    assert (
        "instrumento no existe"
        in filas[1]["motivo"].lower()
    )


@pytest.mark.django_db
def test_monto_negativo_afecta_solo_su_fila(
    contexto_revision,
):
    usuario = contexto_revision["usuario_uno"]

    fila_valida = _fila_monto(
        secuencia="301",
    )

    fila_invalida = _fila_monto(
        secuencia="302",
    )

    fila_invalida["monto_8"] = "-1"

    filas = _leer_csv(
        SimpleUploadedFile(
            "monto_negativo.csv",
            _csv(
                "MONTO",
                [
                    fila_valida,
                    fila_invalida,
                ],
            ),
        ),
        "MONTO",
        usuario,
    )

    assert len(filas) == 2
    assert filas[0]["valida"] is True
    assert filas[1]["valida"] is False

    assert "negativo" in filas[1]["motivo"].lower()


@pytest.mark.django_db
def test_nemo_invalido_afecta_solo_su_fila(
    contexto_revision,
):
    usuario = contexto_revision["usuario_uno"]

    filas = _leer_csv(
        SimpleUploadedFile(
            "nemo_invalido.csv",
            _csv(
                "FACTOR",
                [
                    _fila_factor(
                        instrumento="REV-A",
                        secuencia="401",
                    ),
                    _fila_factor(
                        instrumento="nemo inválido",
                        secuencia="402",
                    ),
                ],
            ),
        ),
        "FACTOR",
        usuario,
    )

    assert len(filas) == 2
    assert filas[0]["valida"] is True
    assert filas[1]["valida"] is False

    assert "nemo" in filas[1]["motivo"].lower()


def test_guardar_previsualizacion_usa_ttl_1800(
    monkeypatch,
):
    cliente_redis_mock = Mock()

    monkeypatch.setattr(
        "apps.cargas.servicios.cliente_redis",
        Mock(return_value=cliente_redis_mock),
    )

    token = guardar_previsualizacion(
        filas=[],
        tipo="FACTOR",
        usuario_id=1,
        nombre_archivo="factores.csv",
    )

    assert isinstance(token, str)
    assert TTL_PREVISUALIZACION == 1800

    cliente_redis_mock.setex.assert_called_once()

    argumentos = (
        cliente_redis_mock
        .setex
        .call_args
        .args
    )

    assert argumentos[1] == 1800


@pytest.mark.django_db
def test_cp_sec_09_persiste_descripcion_con_apostrofe(
    contexto_revision,
    monkeypatch,
):
    """
    Comprueba CSV Injection de punta a punta:
    previsualización, confirmación y valor persistido.
    """

    usuario = contexto_revision["usuario_uno"]

    for numero in range(8, 37):
        CatalogoFactor.objects.get_or_create(
            numero=numero,
            defaults={
                "nombre": f"Factor {numero}",
            },
        )

    filas = _leer_csv(
        SimpleUploadedFile(
            "formula.csv",
            _csv(
                "FACTOR",
                [
                    _fila_factor(
                        secuencia="501",
                        descripcion="=cmd|' /C calc'!A0",
                    ),
                ],
            ),
        ),
        "FACTOR",
        usuario,
    )

    previsualizacion = {
        "usuario_id": usuario.pk,
        "tipo": "FACTOR",
        "nombre_archivo": "formula.csv",
        "filas": filas,
    }

    registrar_mock = Mock()
    eliminar_mock = Mock()

    monkeypatch.setattr(
        "apps.cargas.views.obtener_previsualizacion",
        Mock(return_value=previsualizacion),
    )

    monkeypatch.setattr(
        "apps.cargas.views.registrar",
        registrar_mock,
    )

    monkeypatch.setattr(
        "apps.cargas.views.eliminar_previsualizacion",
        eliminar_mock,
    )

    cliente = APIClient()
    cliente.force_authenticate(user=usuario)

    respuesta = cliente.post(
        "/api/cargas/confirmar/",
        {
            "token": "token-formula",
        },
        format="json",
    )

    assert respuesta.status_code == 201

    calificacion = (
        CalificacionTributaria.objects.get(
            ejercicio=2026,
            instrumento=(
                contexto_revision["instrumento"]
            ),
            secuencia_evento=501,
            corredor=usuario.corredor,
        )
    )

    assert calificacion.descripcion == "'=cmd|' /C calc'!A0"

    registrar_mock.assert_called_once()
    eliminar_mock.assert_called_once_with(
        "token-formula"
    )


def test_csv_utf8_con_bom_conserva_caracteres_espanoles(
    monkeypatch,
):
    descripcion = "Descripción de Ñuñoa: acción y café"
    contenido = b"\xef\xbb\xbf" + _csv(
        "FACTOR",
        [
            _fila_factor(
                secuencia="502",
                descripcion=descripcion,
            ),
        ],
    )
    monkeypatch.setattr(
        "apps.cargas.views._validar_fila",
        lambda fila, tipo, usuario: {
            "datos": fila,
            "accion": "INSERTAR",
        },
    )
    monkeypatch.setattr(
        "apps.cargas.views._clave_fila",
        lambda fila, usuario: fila["secuencia"],
    )

    filas = _leer_csv(
        SimpleUploadedFile(
            "descripcion_utf8.csv",
            contenido,
        ),
        "FACTOR",
        object(),
    )

    assert filas[0]["valida"] is True
    assert filas[0]["datos"]["descripcion"] == descripcion


@pytest.mark.django_db
def test_mas_de_50000_filas_se_rechaza(
    contexto_revision,
    monkeypatch,
):
    """
    Comprueba el límite del lector sin ejecutar validaciones
    de negocio cincuenta mil veces.
    """

    usuario = contexto_revision["usuario_uno"]

    monkeypatch.setattr(
        "apps.cargas.views.validar_columnas",
        Mock(return_value=True),
    )

    def validar_fila_simulada(
        fila_original,
        tipo,
        usuario,
    ):
        numero = fila_original["numero"]

        return {
            "datos": {
                "ejercicio": 2026,
                "instrumento": numero,
                "secuencia": numero,
            },
            "accion": "INSERTAR",
        }

    monkeypatch.setattr(
        "apps.cargas.views._validar_fila",
        validar_fila_simulada,
    )

    monkeypatch.setattr(
        "apps.cargas.views._clave_fila",
        lambda fila, usuario: (
            fila["instrumento"],
        ),
    )

    contenido = (
        "numero\n"
        + "".join(
            f"{numero}\n"
            for numero in range(50001)
        )
    ).encode("utf-8")

    archivo = SimpleUploadedFile(
        "mas_de_50000.csv",
        contenido,
    )

    with pytest.raises(
        ErrorDeFormato,
        match="máximo de 50000 filas",
    ):
        _leer_csv(
            archivo,
            "FACTOR",
            usuario,
        )
        