"""Pruebas del módulo Cargas y Bitácora. Quitar @pytest.mark.skip al implementar cada una.
Contrato: docs/contratos/03_cargas_bitacora_loreto.md
"""
import pytest

PENDIENTE = "Pendiente de implementar (ver contrato)"


@pytest.mark.skip(reason=PENDIENTE)
def test_previsualizar_no_guarda_nada_en_la_base_de_datos():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_archivo_zip_o_no_csv_se_rechaza():
    """Solo texto plano .csv; nunca se descomprime."""


@pytest.mark.skip(reason=PENDIENTE)
def test_archivo_mal_formado_se_rechaza_completo_antes_de_guardar():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_fila_con_suma_mayor_a_1_queda_con_error_y_no_se_carga():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_llave_existente_actualiza_sin_duplicar():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_llave_nueva_crea_registro_con_fuente_masiva():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_carga_de_montos_calcula_factores_con_el_motor():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_09_celda_que_empieza_con_igual_se_neutraliza_antes_de_guardar():
    """Descripción '=cmd|...' queda guardada como texto inofensivo."""


@pytest.mark.skip(reason=PENDIENTE)
def test_solo_el_rol_corredor_puede_cargar_y_solo_en_su_corredora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_carga_confirmada_queda_en_bitacora():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_bitacora_es_de_solo_insercion_update_y_delete_fallan():
    """Con el usuario de aplicación de MongoDB, update_one/delete_one -> error de autorización."""


@pytest.mark.skip(reason=PENDIENTE)
def test_auditor_consulta_la_bitacora_y_el_corredor_recibe_403():
    pass
