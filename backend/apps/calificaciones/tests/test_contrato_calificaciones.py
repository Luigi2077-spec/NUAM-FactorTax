"""Pruebas del módulo Calificaciones. Quitar @pytest.mark.skip al implementar cada una.
Contrato: docs/contratos/02_calificaciones_benjamin.md
"""
import pytest

PENDIENTE = "Pendiente de implementar (ver contrato)"


@pytest.mark.skip(reason=PENDIENTE)
def test_ingreso_completo_guarda_29_factores():
    """Ingresar calificación con 29 montos y calcular: queda guardada con sus 29 factores."""


@pytest.mark.skip(reason=PENDIENTE)
def test_factor_leido_de_la_bd_es_igual_al_guardado_con_8_decimales():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_suma_8_al_16_mayor_a_1_responde_400():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_clave_duplicada_no_crea_segundo_registro():
    """Mismo ejercicio + instrumento + secuencia + corredor -> error controlado."""


@pytest.mark.skip(reason=PENDIENTE)
def test_filtros_por_mercado_origen_y_periodo():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_modificar_actualiza_fecha_de_modificacion():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_eliminar_borra_calificacion_y_sus_factores_y_montos():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_ingreso_modificacion_y_eliminacion_quedan_en_bitacora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_05_idor_corredor_a_no_puede_modificar_calificacion_de_corredor_b():
    """Responde 403 o 404 y no altera el registro."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_06_corredor_solo_ve_registros_de_su_corredora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_07_filtro_con_inyeccion_sql_no_altera_la_consulta():
    """Filtro con ' OR 1=1 -- -> error controlado o sin resultados; nunca datos de otros."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_08_parametros_duplicados_responden_400():
    """?ejercicio=2025&ejercicio=2026 -> 400."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_11_descripcion_con_script_se_guarda_como_texto():
    """<script>alert(1)</script> se devuelve como texto plano; el frontend lo muestra sin ejecutarlo."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_12_payload_con_id_corredor_o_rol_se_ignora_o_rechaza():
    pass
