"""
Pruebas del módulo Cargas y Bitácora.

Contrato:
docs/contratos/03_cargas_bitacora_loreto.md
"""

from datetime import date

import pytest

from apps.calificaciones.models import (
    CalificacionTributaria,
    CatalogoFactor,
    Instrumento,
    Mercado,
)
from apps.cargas.models import CargaArchivo
from apps.cuentas.models import Corredor, Rol, Usuario


PENDIENTE = "Pendiente de implementar (ver contrato)"


@pytest.fixture
def datos_carga(db):
    """
    Crea los datos mínimos necesarios para probar una carga.
    """

    rol = Rol.objects.create(
        nombre="corredor",
        descripcion="Corredor operador",
    )

    corredor = Corredor.objects.create(
        rut="76543210-1",
        razon_social="Corredora de Prueba",
        activo=True,
    )

    usuario = Usuario.objects.create_user(
        email="corredor@prueba.cl",
        rut="12345678-5",
        nombre="Usuario Corredor",
        password="ClavePrueba123",
        rol=rol,
        corredor=corredor,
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
        usuario=usuario,
        tipo=CargaArchivo.Tipo.FACTOR,
        nombre_archivo="factores_demo.csv",
        total=1,
        ok=1,
        con_error=0,
        estado=CargaArchivo.Estado.CONFIRMADA,
    )

    return {
        "usuario": usuario,
        "corredor": corredor,
        "instrumento": instrumento,
        "carga": carga,
    }


def crear_fila_factor(descripcion="Dividendo abril"):
    """Construye una fila válida con 29 factores."""

    fila = {
        "ejercicio": 2026,
        "mercado": "Acciones",
        "instrumento": "ABC-A",
        "secuencia": 1,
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
    """Solo se acepta texto plano con extensión .csv."""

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
    """La ausencia de una columna invalida todo el archivo."""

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
    """La suma de los factores 8 al 16 no puede superar uno."""

    from apps.cargas.validacion import (
        ErrorDeFila,
        validar_suma_factores,
    )

    factores = {
        numero: 0.12
        for numero in range(8, 17)
    }

    with pytest.raises(ErrorDeFila):
        validar_suma_factores(factores)


def test_cp_sec_09_celda_que_empieza_con_igual_se_neutraliza_antes_de_guardar():
    """Una fórmula CSV queda convertida en texto."""

    from apps.cargas.validacion import neutralizar_formula

    valor = "=cmd|' /C calc'!A0"
    resultado = neutralizar_formula(valor)

    assert resultado == "'=cmd|' /C calc'!A0"


def test_carga_de_montos_calcula_factores_con_el_motor():
    """Los 29 montos se convierten en 29 factores."""

    from apps.calificaciones.motor import calcular_factores

    montos = {
        numero: 100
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
    Una clave inexistente crea una nueva calificación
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
    en lugar de crear un duplicado.
    """

    from apps.cargas.servicios import guardar_fila

    fila_inicial = crear_fila_factor(
        descripcion="Descripción inicial"
    )

    primer_resultado = guardar_fila(
        fila=fila_inicial,
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    fila_actualizada = crear_fila_factor(
        descripcion="Descripción actualizada"
    )

    segundo_resultado = guardar_fila(
        fila=fila_actualizada,
        tipo="FACTOR",
        usuario=datos_carga["usuario"],
        carga=datos_carga["carga"],
    )

    assert primer_resultado["creada"] is True
    assert segundo_resultado["creada"] is False
    assert segundo_resultado["accion"] == "ACTUALIZAR"

    assert CalificacionTributaria.objects.count() == 1

    calificacion = CalificacionTributaria.objects.get()

    assert calificacion.descripcion == "Descripción actualizada"
    assert calificacion.factores.count() == 29


@pytest.mark.skip(reason=PENDIENTE)
def test_solo_el_rol_corredor_puede_cargar_y_solo_en_su_corredora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_carga_confirmada_queda_en_bitacora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_bitacora_es_de_solo_insercion_update_y_delete_fallan():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_auditor_consulta_la_bitacora_y_el_corredor_recibe_403():
    pass