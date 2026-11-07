"""Pruebas del módulo Seguridad. Cada prueba marcada 'skip' es una tarea pendiente:
quitar el @pytest.mark.skip cuando se implemente y verificar que pasa.
Contrato: docs/contratos/01_seguridad_jorge.md
"""
import pytest

PENDIENTE = "Pendiente de implementar (ver contrato)"


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_01_bloqueo_tras_3_intentos_fallidos():
    """3 logins con clave incorrecta en 15 min -> el siguiente intento recibe 429 (bloqueo temporal)."""


@pytest.mark.skip(reason=PENDIENTE)
def test_bloqueo_se_duplica_en_bloqueos_consecutivos():
    """Primer bloqueo 1 min; si vuelve a fallar al desbloquearse, 2 min, luego 4..."""


@pytest.mark.skip(reason=PENDIENTE)
def test_login_exitoso_reinicia_contador():
    """Un login correcto antes del tercer fallo deja el contador en cero."""


@pytest.mark.skip(reason=PENDIENTE)
def test_mensaje_de_login_es_generico():
    """Usuario inexistente y clave incorrecta responden exactamente el mismo mensaje."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_02_endpoint_protegido_sin_token_responde_401():
    """Petición sin cabecera Bearer -> 401."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_03_token_expirado_responde_401():
    """Access token con más de 15 minutos -> 401."""


@pytest.mark.skip(reason=PENDIENTE)
def test_refresh_rota_y_no_se_puede_reutilizar():
    """Usar un refresh token dos veces -> el segundo uso falla."""


@pytest.mark.skip(reason=PENDIENTE)
def test_logout_invalida_el_refresh_token():
    """Después del logout el refresh token ya no sirve."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_04_auditor_no_puede_hacer_post_ni_delete():
    """Rol Auditor con POST/PUT/DELETE -> 403."""


@pytest.mark.skip(reason=PENDIENTE)
def test_administrador_no_puede_ver_factores_de_corredoras():
    """Rol Administrador consultando calificaciones -> 403."""


@pytest.mark.skip(reason=PENDIENTE)
@pytest.mark.parametrize(
    "clave",
    ["corta1A!", "sinmayusculas123!", "SINMINUSCULAS123!", "SinNumeros!!!!!!", "SinSimbolos1234A", "Password12345!"],
)
def test_politica_de_contrasenas_rechaza_claves_debiles(clave):
    """Menos de 12 caracteres, sin mayúscula/minúscula/número/símbolo, o contraseña común -> rechazada."""


@pytest.mark.skip(reason=PENDIENTE)
def test_contrasena_parecida_al_correo_o_rut_es_rechazada():
    pass


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_10_error_500_no_filtra_informacion():
    """Forzar una excepción -> respuesta sin traza, rutas ni nombres de tablas."""


@pytest.mark.skip(reason=PENDIENTE)
def test_cp_sec_12_creacion_de_usuario_ignora_campos_no_permitidos():
    """Un no-administrador no puede asignarse rol ni corredor por el payload."""


@pytest.mark.skip(reason=PENDIENTE)
def test_limite_100_peticiones_por_minuto_por_token():
    """La petición 101 en un minuto responde 429."""
