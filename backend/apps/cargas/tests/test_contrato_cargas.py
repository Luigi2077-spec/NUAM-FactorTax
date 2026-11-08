"""
Pruebas del módulo Cargas y Bitácora.

Contrato:
docs/contratos/03_cargas_bitacora_loreto.md
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pymongo.errors import OperationFailure
from rest_framework.test import APIClient

from apps.calificaciones.models import (
    CalificacionTributaria,
    CatalogoFactor,
    Instrumento,
    Mercado,
)
from apps.cargas.models import CargaArchivo
from apps.core.conexiones import bd_mongo
from apps.cuentas.models import Corredor, Rol, Usuario


@pytest.fixture
def datos_carga(db):
    """
    Crea usuarios, roles y datos maestros para probar
    cargas y permisos.
    """

    rol_corredor = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor operador",
    )

    rol_auditor = Rol.objects.create(
        nombre="auditor",
        descripcion="Auditor de la bitácora",
    )

    corredor = Corredor.objects.create(
        rut="76543210-1",
        razon_social="Corredora de Prueba",
        activo=True,
    )

    otro_corredor = Corredor.objects.create(
        rut="76543211-K",
        razon_social="Otra Corredora",
        activo=True,
    )

    usuario_corredor = Usuario.objects.create_user(
        email="corredor@prueba.cl",
        rut="12345678-5",
        nombre="Usuario Corredor",
        password="ClavePrueba123!",
        rol=rol_corredor,
        corredor=corredor,
    )

    usuario_otro_corredor = Usuario.objects.create_user(
        email="otro.corredor@prueba.cl",
        rut="12345679-3",
        nombre="Otro Corredor",
        password="ClavePrueba123!",
        rol=rol_corredor,
        corredor=otro_corredor,
    )

    usuario_auditor = Usuario.objects.create_user(
        email="auditor@prueba.cl",
        rut="12345670-7",
        nombre="Usuario Auditor",
        password="ClavePrueba123!",
        rol=rol_auditor,
        corredor=None,
    )

    mercado = Mercado.objects.create(
        codigo=1,
        nombre="Acciones",
    )

    instrumento = Instrumento.objects.create(
        mercado=mercado,
        nemo="ABC-A",
        descripcion="Instrumento de prueba",
        inscrito=True,
    )

    for numero in range(8, 37):
        CatalogoFactor.objects.create(
            numero=numero,
            nombre=f"Factor {numero}",
        )

    carga = CargaArchivo.objects.create(
        usuario=usuario_corredor,
        tipo=CargaArchivo.Tipo.FACTOR,
        nombre_archivo="factores_demo.csv",
        total=1,
        ok=1,
        con_error=0,
        estado=CargaArchivo.Estado.CONFIRMADA,
    )

    return {
        "usuario": usuario_corredor,
        "otro_usuario": usuario_otro_corredor,
        "auditor": usuario_auditor,
        "corredor": corredor,
        "otro_corredor": otro_corredor,
        "instrumento": instrumento,
        "carga": carga,
    }


def crear_fila_factor(
    descripcion="Dividendo abril",
    secuencia=1,
):
    """
    Construye una fila válida con 29 factores.
    """

    fila = {
        "ejercicio": 2026,
        "mercado": "Acciones",
        "instrumento": "ABC-A",
        "secuencia": secuencia,
        "fecha_pago": date(2026, 3, 15),
        "descripcion": descripcion,
        "dividendo": "1250000",
    }

    for numero in range(8, 37):
        if numero <= 16:
            fila[f"factor_{numero}"] = "0.05000000"
        else:
            fila[f"factor_{numero}"] = "0.01000000"

    return fila


def test_archivo_zip_o_no_csv_se_rechaza():
    """
    Solamente se acepta texto plano con extensión .csv.
    """

    from apps.cargas.validacion import (
        ErrorDeFormato,
        validar_archivo,
    )

    contenido_zip = (
        b"PK\x03\x04"
        b"resto del archivo comprimido"
    )

    with pytest.raises(ErrorDeFormato):
        validar_archivo(
            "factores.csv",
            contenido_zip,
        )

    with pytest.raises(ErrorDeFormato):
        validar_archivo(
            "factores.xlsx",
            b"ejercicio,mercado\n2025,Acciones\n",
        )


def test_archivo_mal_formado_se_rechaza_completo_antes_de_guardar():
    """
    La ausencia de una columna obligatoria
    invalida todo el archivo.
    """

    from apps.cargas.validacion import (
        ErrorDeFormato,
        validar_columnas,
    )

    encabezado = [
        "ejercicio",
        "mercado",
        "instrumento",
        "secuencia",
        "fecha_pago",
        "descripcion",
        "dividendo",
        "factor_8",
        "factor_9",
        "factor_10",
        "factor_11",
        # factor_12 se omite intencionalmente
        "factor_13",
        "factor_14",
        "factor_15",
        "factor_16",
    ]

    with pytest.raises(ErrorDeFormato):
        validar_columnas(
            encabezado,
            tipo="FACTOR",
        )


def test_fila_con_suma_mayor_a_1_queda_con_error_y_no_se_carga():
    """
    La suma de los factores 8 al 16
    no puede superar uno.
    """

    from apps.cargas.validacion import (
        ErrorDeFila,
        validar_suma_factores,
    )

    factores = {
        numero: Decimal("0.12")
        for numero in range(8, 17)
    }

    with pytest.raises(ErrorDeFila):
        validar_suma_factores(factores)


def test_cp_sec_09_celda_que_empieza_con_igual_se_neutraliza_antes_de_guardar():
    """
    Una fórmula CSV queda convertida en texto inofensivo.
    """

    from apps.cargas.validacion import neutralizar_formula

    valor = "=cmd|' /C calc'!A0"
    resultado = neutralizar_formula(valor)

    assert resultado.startswith("'")
    assert resultado == "'=cmd|' /C calc'!A0"


def test_carga_de_montos_calcula_factores_con_el_motor():
    """
    Los 29 montos se convierten en 29 factores.
    """

    from apps.calificaciones.motor import calcular_factores

    montos = {
        numero: Decimal("100")
        for numero in range(8, 37)
    }

    resultado = calcular_factores(montos)

    assert len(resultado) == 29
    assert set(resultado) == set(range(8, 37))
    assert resultado[8] > 0


@pytest.mark.django_db
def test_llave_nueva_crea_registro_con_fuente_masiva(
    datos_carga,
):
    """
    Una clave inexistente crea una calificación
    con fuente de ingreso masiva.
    """

    from apps.cargas.servicios import guardar_fila

    resultado = guardar_fila(
        fila=crear_fila_factor(),
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    assert resultado["creada"] is True
    assert resultado["accion"] == "INSERTAR"

    assert CalificacionTributaria.objects.count() == 1

    calificacion = CalificacionTributaria.objects.get()

    assert calificacion.fuente_ingreso == "MASIVA"
    assert calificacion.corredor == datos_carga["corredor"]
    assert calificacion.factores.count() == 29


@pytest.mark.django_db
def test_llave_existente_actualiza_sin_duplicar(
    datos_carga,
):
    """
    La misma clave actualiza el registro existente
    en lugar de generar un duplicado.
    """

    from apps.cargas.servicios import guardar_fila

    primer_resultado = guardar_fila(
        fila=crear_fila_factor(
            descripcion="Descripción inicial",
        ),
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    segundo_resultado = guardar_fila(
        fila=crear_fila_factor(
            descripcion="Descripción actualizada",
        ),
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    assert primer_resultado["creada"] is True
    assert segundo_resultado["creada"] is False
    assert segundo_resultado["accion"] == "ACTUALIZAR"

    assert CalificacionTributaria.objects.count() == 1

    calificacion = CalificacionTributaria.objects.get()

    assert calificacion.descripcion == (
        "Descripción actualizada"
    )

    assert calificacion.factores.count() == 29


@pytest.mark.django_db
def test_solo_el_rol_corredor_puede_cargar_y_solo_en_su_corredora(
    datos_carga,
):
    """
    El endpoint de cargas acepta al Corredor
    y rechaza al Auditor.

    Además, la corredora se obtiene del usuario,
    no del archivo.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta_auditor = cliente.post(
        "/api/cargas/previsualizar/",
        {
            "tipo": "FACTOR",
        },
        format="multipart",
    )

    assert respuesta_auditor.status_code == 403

    cliente.force_authenticate(
        user=datos_carga["usuario"],
    )

    respuesta_corredor = cliente.post(
        "/api/cargas/previsualizar/",
        {
            "tipo": "FACTOR",
        },
        format="multipart",
    )

    # 400 significa que superó el permiso,
    # pero falta el archivo obligatorio.
    assert respuesta_corredor.status_code == 400

    from apps.cargas.servicios import guardar_fila

    fila = crear_fila_factor(
        secuencia=10,
    )

    # Aunque alguien intente incluir otra corredora,
    # el servicio debe ignorarla.
    fila["corredor"] = datos_carga["otro_corredor"].pk

    resultado = guardar_fila(
        fila=fila,
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    assert resultado["calificacion"].corredor == (
        datos_carga["corredor"]
    )

    assert resultado["calificacion"].corredor != (
        datos_carga["otro_corredor"]
    )


@pytest.mark.django_db
def test_carga_confirmada_queda_en_bitacora(
    datos_carga,
    monkeypatch,
):
    """
    Confirmar una carga registra la acción CARGA
    en MongoDB con sus totales.
    """

    nombre_archivo = (
        f"prueba_bitacora_{uuid4().hex}.csv"
    )

    previsualizacion = {
        "usuario_id": datos_carga["usuario"].pk,
        "tipo": "FACTOR",
        "nombre_archivo": nombre_archivo,
        "filas": [
            {
                "numero_fila": 2,
                "valida": True,
                "motivo": None,
                "accion": "INSERTAR",
                "datos": {
                    "fila_simulada": True,
                },
            },
        ],
    }

    def obtener_previsualizacion_simulada(token):
        assert token == "token-prueba"
        return previsualizacion

    def guardar_fila_simulada(
        fila,
        tipo,
        usuario,
        carga,
    ):
        assert fila == {
            "fila_simulada": True,
        }

        assert tipo == "FACTOR"
        assert usuario == datos_carga["usuario"]
        assert carga.usuario == datos_carga["usuario"]

        return {
            "calificacion": None,
            "creada": True,
            "accion": "INSERTAR",
        }

    token_eliminado = {
        "valor": False,
    }

    def eliminar_previsualizacion_simulada(token):
        assert token == "token-prueba"
        token_eliminado["valor"] = True

    monkeypatch.setattr(
        "apps.cargas.views.obtener_previsualizacion",
        obtener_previsualizacion_simulada,
    )

    monkeypatch.setattr(
        "apps.cargas.views.guardar_fila",
        guardar_fila_simulada,
    )

    monkeypatch.setattr(
        "apps.cargas.views.eliminar_previsualizacion",
        eliminar_previsualizacion_simulada,
    )

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["usuario"],
    )

    respuesta = cliente.post(
        "/api/cargas/confirmar/",
        {
            "token": "token-prueba",
        },
        format="json",
    )

    assert respuesta.status_code == 201
    assert respuesta.data["cargadas"] == 1
    assert respuesta.data["insertadas"] == 1
    assert respuesta.data["actualizadas"] == 0
    assert token_eliminado["valor"] is True

    documento = bd_mongo()["bitacora"].find_one(
        {
            "accion": "CARGA",
            "valor_nuevo.nombre_archivo": nombre_archivo,
        }
    )

    assert documento is not None
    assert documento["usuario_id"] == (
        datos_carga["usuario"].pk
    )

    assert documento["valor_nuevo"]["total"] == 1
    assert documento["valor_nuevo"]["ok"] == 1
    assert documento["valor_nuevo"]["con_error"] == 0


def test_bitacora_es_de_solo_insercion_update_y_delete_fallan():
    """
    El usuario de aplicación puede insertar y consultar,
    pero no puede actualizar ni eliminar documentos.
    """

    coleccion = bd_mongo()["bitacora"]

    identificador_prueba = uuid4().hex

    resultado = coleccion.insert_one(
        {
            "usuario_id": 1,
            "accion": "CARGA",
            "fecha_hora": date.today().isoformat(),
            "valor_nuevo": {
                "prueba_inmutabilidad": identificador_prueba,
            },
        }
    )

    assert resultado.inserted_id is not None

    documento = coleccion.find_one(
        {
            "valor_nuevo.prueba_inmutabilidad": (
                identificador_prueba
            ),
        }
    )

    assert documento is not None

    with pytest.raises(OperationFailure) as error_update:
        coleccion.update_one(
            {
                "_id": resultado.inserted_id,
            },
            {
                "$set": {
                    "alterado": True,
                },
            },
        )

    assert error_update.value.code == 13

    with pytest.raises(OperationFailure) as error_delete:
        coleccion.delete_one(
            {
                "_id": resultado.inserted_id,
            }
        )

    assert error_delete.value.code == 13


@pytest.mark.django_db
def test_auditor_consulta_la_bitacora_y_el_corredor_recibe_403(
    datos_carga,
):
    """
    El Auditor puede consultar la bitácora.
    El Corredor recibe HTTP 403.
    """

    cliente = APIClient()

    cliente.force_authenticate(
        user=datos_carga["usuario"],
    )

    respuesta_corredor = cliente.get(
        "/api/auditoria/",
    )

    assert respuesta_corredor.status_code == 403

    cliente.force_authenticate(
        user=datos_carga["auditor"],
    )

    respuesta_auditor = cliente.get(
        "/api/auditoria/",
    )

    assert respuesta_auditor.status_code == 200
    assert "pagina" in respuesta_auditor.data
    assert "por_pagina" in respuesta_auditor.data
    assert "total" in respuesta_auditor.data
    assert "resultados" in respuesta_auditor.data