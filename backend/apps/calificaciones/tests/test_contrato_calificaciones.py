"""Pruebas del módulo Calificaciones.
Contrato: docs/contratos/02_calificaciones_benjamin.md
"""
from decimal import Decimal
from types import SimpleNamespace
from rest_framework_simplejwt.tokens import RefreshToken

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.calificaciones.models import (
    CalificacionFactor,
    CalificacionMonto,
    CalificacionTributaria,
    Instrumento,
)
from apps.cuentas.models import Corredor, Rol, Usuario

URL = "/api/calificaciones/"
CLAVE = "ClaveSegura#2026x"


# ---------------------------------------------------------------- fixtures y ayudas
@pytest.fixture(autouse=True)
def bitacora(monkeypatch):
    """Reemplaza registrar() por un registrador en memoria: las pruebas no escriben en MongoDB
    y permiten comprobar qué se envió a la bitácora."""
    llamadas = []

    def falso(usuario_id, accion, id_calificacion=None, valor_anterior=None, valor_nuevo=None):
        llamadas.append(
            {
                "usuario_id": usuario_id,
                "accion": accion,
                "id_calificacion": id_calificacion,
                "valor_anterior": valor_anterior,
                "valor_nuevo": valor_nuevo,
            }
        )

    monkeypatch.setattr("apps.calificaciones.views.registrar", falso)
    return llamadas


def _cliente(rol, corredor, email, rut):
    usuario = Usuario.objects.create_user(
        email=email, rut=rut, nombre=rol, password=CLAVE,
        rol=Rol.objects.get(nombre=rol), corredor=corredor,
    )
    # Token JWT real: incluye el claim "jti" que usa el throttling. 👻
    token = RefreshToken.for_user(usuario).access_token
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return cliente


@pytest.fixture
def mundo(db):
    call_command("seed_inicial")
    corredora_a = Corredor.objects.get(rut="76.000.000-0")
    corredora_b = Corredor.objects.create(rut="77.000.000-7", razon_social="Corredora B")
    return SimpleNamespace(
        a=corredora_a,
        b=corredora_b,
        corredor_a=_cliente("corredor", corredora_a, "a@test.cl", "11.111.111-1"),
        corredor_b=_cliente("corredor", corredora_b, "b@test.cl", "22.222.222-2"),
        auditor=_cliente("auditor", corredora_a, "auditor@test.cl", "33.333.333-3"),
        admin=_cliente("administrador", None, "admin@test.cl", "44.444.444-4"),
        abc=Instrumento.objects.get(nemo="ABC-A"),  # mercado 1
        dec=Instrumento.objects.get(nemo="DEF-C"),  # mercado 2
    )


def _montos(valor="100"):
    return {str(n): valor for n in range(8, 37)}


def _cuerpo(mundo, secuencia=10001, instrumento=None, ejercicio=2025, **extra):
    datos = {
        "instrumento": (instrumento or mundo.abc).pk,
        "ejercicio": ejercicio,
        "secuencia_evento": secuencia,
        "fecha_pago": "2025-06-30",
        "montos": _montos(),
    }
    datos.update(extra)
    return datos


def _crear(cliente, datos):
    respuesta = cliente.post(URL, datos, format="json")
    assert respuesta.status_code == 201, respuesta.content
    return respuesta.json()


# ---------------------------------------------------------------- contrato: integración
def test_ingreso_completo_guarda_29_factores(mundo):
    """Ingresar calificación con 29 montos y calcular: queda guardada con sus 29 factores."""
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    cal = CalificacionTributaria.objects.get(pk=creada["id"])
    assert cal.corredor == mundo.a
    assert cal.fuente_ingreso == "MANUAL"
    assert cal.factores.count() == 29
    assert cal.montos.count() == 29
    assert len(creada["factores"]) == 29
    assert len(creada["montos"]) == 29


def test_factor_leido_de_la_bd_es_igual_al_guardado_con_8_decimales(mundo):
    montos = _montos("0")
    montos["8"] = "1"
    montos["9"] = "2"
    creada = _crear(mundo.corredor_a, _cuerpo(mundo, montos=montos))
    assert creada["factores"]["8"] == "0.33333333"
    assert creada["factores"]["9"] == "0.66666667"
    assert creada["factores"]["10"] == "0.00000000"
    # lo que devuelve el detalle y lo que hay en la BD es idéntico (Decimal, no float)
    detalle = mundo.corredor_a.get(f"{URL}{creada['id']}/").json()
    assert detalle["factores"] == creada["factores"]
    fila = CalificacionFactor.objects.get(calificacion_id=creada["id"], factor__numero=8)
    assert fila.valor == Decimal("0.33333333")


def test_suma_8_al_16_mayor_a_1_responde_400(mundo):
    # Con montos la suma nunca pasa de 1 (cada factor es proporción del total),
    # así que la regla se prueba con factores manuales: 9 x 0.12 = 1.08
    factores = {str(n): "0" for n in range(8, 37)}
    for n in range(8, 17):
        factores[str(n)] = "0.12"
    datos = _cuerpo(mundo)
    del datos["montos"]
    datos["factores"] = factores
    respuesta = mundo.corredor_a.post(URL, datos, format="json")
    assert respuesta.status_code == 400
    assert "superar 1" in respuesta.json()["detail"]
    assert CalificacionTributaria.objects.count() == 0


def test_clave_duplicada_no_crea_segundo_registro(mundo):
    """Mismo ejercicio + instrumento + secuencia + corredor -> error controlado."""
    _crear(mundo.corredor_a, _cuerpo(mundo))
    respuesta = mundo.corredor_a.post(URL, _cuerpo(mundo), format="json")
    assert respuesta.status_code == 400
    assert CalificacionTributaria.objects.count() == 1


def test_filtros_por_mercado_origen_y_periodo(mundo):
    _crear(mundo.corredor_a, _cuerpo(mundo, secuencia=10001, instrumento=mundo.abc, ejercicio=2025))
    _crear(mundo.corredor_a, _cuerpo(mundo, secuencia=10002, instrumento=mundo.dec, ejercicio=2025, origen="BOLSA"))
    _crear(mundo.corredor_a, _cuerpo(mundo, secuencia=10003, instrumento=mundo.abc, ejercicio=2024))

    def cuantos(**params):
        respuesta = mundo.corredor_a.get(URL, params)
        assert respuesta.status_code == 200
        return len(respuesta.json())

    assert cuantos() == 3
    assert cuantos(mercado=1) == 2
    assert cuantos(mercado=2) == 1
    assert cuantos(origen="BOLSA") == 1
    assert cuantos(ejercicio=2024) == 1
    assert cuantos(ejercicio=2025, mercado=1) == 1
    primero = mundo.corredor_a.get(URL).json()[0]
    assert primero["fuente_ingreso"] == "MANUAL"


def test_modificar_actualiza_fecha_de_modificacion(mundo):
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    antes = CalificacionTributaria.objects.get(pk=creada["id"]).fecha_ult_modificacion
    respuesta = mundo.corredor_a.patch(f"{URL}{creada['id']}/", {"descripcion": "Corregida"}, format="json")
    assert respuesta.status_code == 200, respuesta.content
    despues = CalificacionTributaria.objects.get(pk=creada["id"])
    assert despues.descripcion == "Corregida"
    assert despues.fecha_ult_modificacion > antes


def test_eliminar_borra_calificacion_y_sus_factores_y_montos(mundo):
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    id_cal = creada["id"]
    assert CalificacionFactor.objects.filter(calificacion_id=id_cal).count() == 29
    respuesta = mundo.corredor_a.delete(f"{URL}{id_cal}/")
    assert respuesta.status_code == 204
    assert not CalificacionTributaria.objects.filter(pk=id_cal).exists()
    assert CalificacionFactor.objects.filter(calificacion_id=id_cal).count() == 0
    assert CalificacionMonto.objects.filter(calificacion_id=id_cal).count() == 0


def test_ingreso_modificacion_y_eliminacion_quedan_en_bitacora(mundo, bitacora):
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    id_cal = creada["id"]
    mundo.corredor_a.patch(f"{URL}{id_cal}/", {"descripcion": "Nueva"}, format="json")
    mundo.corredor_a.delete(f"{URL}{id_cal}/")
    assert [b["accion"] for b in bitacora] == ["INGRESO", "MODIFICACION", "ELIMINACION"]
    assert all(b["id_calificacion"] == id_cal for b in bitacora)
    ingreso, modificacion, eliminacion = bitacora
    assert ingreso["valor_anterior"] is None and ingreso["valor_nuevo"] is not None
    assert modificacion["valor_anterior"]["descripcion"] == ""
    assert modificacion["valor_nuevo"]["descripcion"] == "Nueva"
    assert eliminacion["valor_anterior"] is not None and eliminacion["valor_nuevo"] is None


# ---------------------------------------------------------------- contrato: seguridad
def test_cp_sec_05_idor_corredor_a_no_puede_modificar_calificacion_de_corredor_b(mundo):
    """Responde 403 o 404 y no altera el registro."""
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    url = f"{URL}{creada['id']}/"
    assert mundo.corredor_b.patch(url, {"descripcion": "Hackeada"}, format="json").status_code in (403, 404)
    assert mundo.corredor_b.delete(url).status_code in (403, 404)
    assert mundo.corredor_b.get(url).status_code in (403, 404)
    cal = CalificacionTributaria.objects.get(pk=creada["id"])
    assert cal.descripcion == ""


def test_cp_sec_06_corredor_solo_ve_registros_de_su_corredora(mundo):
    de_a = _crear(mundo.corredor_a, _cuerpo(mundo, secuencia=10001))
    de_b = _crear(mundo.corredor_b, _cuerpo(mundo, secuencia=10001))
    ids_a = [c["id"] for c in mundo.corredor_a.get(URL).json()]
    ids_b = [c["id"] for c in mundo.corredor_b.get(URL).json()]
    assert ids_a == [de_a["id"]]
    assert ids_b == [de_b["id"]]


def test_cp_sec_07_filtro_con_inyeccion_sql_no_altera_la_consulta(mundo):
    """Filtro con ' OR 1=1 -- -> error controlado o sin resultados; nunca datos de otros."""
    _crear(mundo.corredor_b, _cuerpo(mundo))
    for filtro in ("origen", "ejercicio", "mercado"):
        respuesta = mundo.corredor_a.get(URL, {filtro: "' OR 1=1 --"})
        assert respuesta.status_code == 400
        assert "OR 1=1" not in respuesta.content.decode()
    assert mundo.corredor_a.get(URL).json() == []


def test_cp_sec_08_parametros_duplicados_responden_400(mundo):
    """?ejercicio=2025&ejercicio=2026 -> 400."""
    assert mundo.corredor_a.get(f"{URL}?ejercicio=2025&ejercicio=2026").status_code == 400
    assert mundo.corredor_a.get(f"{URL}?origen=BOLSA&origen=CORREDOR").status_code == 400


def test_cp_sec_11_descripcion_con_script_se_guarda_como_texto(mundo):
    """<script>alert(1)</script> se devuelve como texto plano; el frontend lo muestra sin ejecutarlo."""
    texto = "<script>alert(1)</script>"
    respuesta = mundo.corredor_a.post(URL, _cuerpo(mundo, descripcion=texto), format="json")
    assert respuesta.status_code == 201
    assert respuesta["Content-Type"].startswith("application/json")
    assert respuesta.json()["descripcion"] == texto
    assert CalificacionTributaria.objects.get().descripcion == texto


def test_cp_sec_12_payload_con_id_corredor_o_rol_se_ignora_o_rechaza(mundo):
    for campo, valor in (("corredor", mundo.b.pk), ("id_corredor", mundo.b.pk), ("rol", 1)):
        respuesta = mundo.corredor_a.post(URL, _cuerpo(mundo, **{campo: valor}), format="json")
        assert respuesta.status_code == 400
    assert CalificacionTributaria.objects.count() == 0
    # sin campos extra, la corredora es siempre la del usuario autenticado
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    assert CalificacionTributaria.objects.get(pk=creada["id"]).corredor == mundo.a


# ---------------------------------------------------------------- pruebas adicionales
def test_calcular_devuelve_29_factores_sin_guardar(mundo):
    respuesta = mundo.corredor_a.post(f"{URL}calcular/", {"montos": _montos()}, format="json")
    assert respuesta.status_code == 200
    factores = respuesta.json()["factores"]
    assert len(factores) == 29
    assert factores["8"] == "0.03448276"  # 100 / 2900 a 8 decimales
    assert CalificacionTributaria.objects.count() == 0


def test_calcular_total_cero_responde_400(mundo):
    respuesta = mundo.corredor_a.post(f"{URL}calcular/", {"montos": _montos("0")}, format="json")
    assert respuesta.status_code == 400


def test_calcular_monto_negativo_responde_400(mundo):
    montos = _montos()
    montos["10"] = "-5"
    assert mundo.corredor_a.post(f"{URL}calcular/", {"montos": montos}, format="json").status_code == 400


def test_calcular_cantidad_incorrecta_de_montos_responde_400(mundo):
    montos = _montos()
    del montos["20"]
    assert mundo.corredor_a.post(f"{URL}calcular/", {"montos": montos}, format="json").status_code == 400


def test_calcular_texto_en_lugar_de_numero_responde_400(mundo):
    assert mundo.corredor_a.post(f"{URL}calcular/", {"montos": _montos("abc")}, format="json").status_code == 400


def test_crear_con_montos_invalidos_no_guarda_nada(mundo):
    respuesta = mundo.corredor_a.post(URL, _cuerpo(mundo, montos=_montos("-1")), format="json")
    assert respuesta.status_code == 400
    assert CalificacionTributaria.objects.count() == 0


def test_crear_por_factores_manuales(mundo):
    factores = {str(n): "0.01" for n in range(8, 37)}
    datos = _cuerpo(mundo)
    del datos["montos"]
    datos["factores"] = factores
    creada = _crear(mundo.corredor_a, datos)
    assert creada["factores"]["8"] == "0.01000000"
    assert CalificacionFactor.objects.filter(calificacion_id=creada["id"]).count() == 29
    assert CalificacionMonto.objects.filter(calificacion_id=creada["id"]).count() == 0


def test_auditor_solo_puede_consultar(mundo):
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    url = f"{URL}{creada['id']}/"
    assert mundo.auditor.get(URL).status_code == 200
    assert mundo.auditor.get(url).status_code == 200
    assert mundo.auditor.post(URL, _cuerpo(mundo, secuencia=10002), format="json").status_code == 403
    assert mundo.auditor.patch(url, {"descripcion": "x"}, format="json").status_code == 403
    assert mundo.auditor.delete(url).status_code == 403
    assert CalificacionTributaria.objects.get(pk=creada["id"]).descripcion == ""


def test_administrador_no_accede_a_los_factores(mundo):
    creada = _crear(mundo.corredor_a, _cuerpo(mundo))
    assert mundo.admin.get(URL).status_code == 403
    assert mundo.admin.get(f"{URL}{creada['id']}/").status_code == 403
    assert mundo.admin.post(f"{URL}calcular/", {"montos": _montos()}, format="json").status_code == 403