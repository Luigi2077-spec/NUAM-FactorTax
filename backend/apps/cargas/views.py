"""
Endpoints del módulo de cargas masivas.

Rutas:
- POST /api/cargas/previsualizar/
- POST /api/cargas/confirmar/
"""

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.auditoria.servicio import registrar
from apps.calificaciones.models import (
    CalificacionTributaria,
    Instrumento,
)
from apps.calificaciones.motor import (
    ErrorDeCalculo,
    calcular_factores,
    validar_suma,
)
from apps.cuentas.permisos import EsCorredor

from .models import CargaArchivo
from .servicios import (
    eliminar_previsualizacion,
    guardar_fila,
    guardar_previsualizacion,
    obtener_previsualizacion,
    resumen_previsualizacion,
)
from .validacion import (
    ErrorDeFila,
    ErrorDeFormato,
    neutralizar_formula,
    validar_archivo,
    validar_columnas,
    validar_nemo,
)


MAXIMO_FILAS = 50000

TIPOS_PERMITIDOS = (
    "FACTOR",
    "MONTO",
)


def _convertir_entero(valor, campo):
    """
    Convierte un valor CSV a entero positivo.
    """

    try:
        numero = int(
            str(valor).strip()
        )
    except (TypeError, ValueError) as error:
        raise ErrorDeFila(
            f"{campo} debe ser un número entero"
        ) from error

    if numero < 0:
        raise ErrorDeFila(
            f"{campo} no puede ser negativo"
        )

    return numero


def _convertir_decimal(valor, campo):
    """
    Convierte un valor CSV a Decimal exacto y finito.
    """

    try:
        numero = Decimal(
            str(valor).strip()
        )
    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ) as error:
        raise ErrorDeFila(
            f"{campo} debe ser un número válido"
        ) from error

    if not numero.is_finite():
        raise ErrorDeFila(
            f"{campo} debe ser un número finito"
        )

    return numero


def _convertir_fecha(valor):
    """
    Convierte una fecha ISO con formato YYYY-MM-DD.
    """

    try:
        return date.fromisoformat(
            str(valor).strip()
        )
    except (TypeError, ValueError) as error:
        raise ErrorDeFila(
            "fecha_pago debe usar el formato YYYY-MM-DD"
        ) from error


def _buscar_instrumento(fila):
    """
    Busca un instrumento inscrito por mercado y nemo.
    """

    try:
        return Instrumento.objects.select_related(
            "mercado"
        ).get(
            mercado__nombre__iexact=fila["mercado"],
            nemo=fila["instrumento"],
            inscrito=True,
        )
    except Instrumento.DoesNotExist as error:
        raise ErrorDeFila(
            "El instrumento no existe o no está inscrito"
        ) from error


def _extraer_factores(fila):
    """
    Extrae factor_8 hasta factor_36 usando Decimal.

    También delega la regla de suma al motor.
    """

    factores = {}

    for numero in range(8, 37):
        columna = f"factor_{numero}"

        valor = _convertir_decimal(
            fila.get(columna),
            columna,
        )

        if valor < 0 or valor > 1:
            raise ErrorDeFila(
                f"{columna} debe estar entre 0 y 1"
            )

        factores[numero] = valor
        fila[columna] = str(valor)

    try:
        validar_suma(factores)
    except ErrorDeCalculo as error:
        raise ErrorDeFila(
            str(error)
        ) from error

    return factores


def _extraer_montos_y_calcular_factores(fila):
    """
    Extrae monto_8 hasta monto_36 y calcula los factores.

    Esta validación ocurre durante la vista previa.

    Si los montos son inválidos, negativos o suman cero,
    la fila queda con error y no llega a la confirmación.
    """

    montos = {}

    for numero in range(8, 37):
        columna = f"monto_{numero}"

        valor = _convertir_decimal(
            fila.get(columna),
            columna,
        )

        if valor < 0:
            raise ErrorDeFila(
                f"{columna} no puede ser negativo"
            )

        montos[numero] = valor
        fila[columna] = str(valor)

    try:
        factores_calculados = calcular_factores(
            montos
        )

        validar_suma(
            factores_calculados
        )

    except ErrorDeCalculo as error:
        raise ErrorDeFila(
            str(error)
        ) from error

    return montos, factores_calculados


def _validar_fila(fila_original, tipo, usuario):
    """
    Valida y normaliza una fila del archivo.

    Los errores lanzados por esta función afectan
    solamente a la fila correspondiente.
    """

    fila = {
        clave: (
            valor.strip()
            if isinstance(valor, str)
            else valor
        )
        for clave, valor in fila_original.items()
    }

    fila["ejercicio"] = _convertir_entero(
        fila.get("ejercicio"),
        "ejercicio",
    )

    fila["secuencia"] = _convertir_entero(
        fila.get("secuencia"),
        "secuencia",
    )

    fila["fecha_pago"] = _convertir_fecha(
        fila.get("fecha_pago")
    )

    fila["dividendo"] = _convertir_decimal(
        fila.get("dividendo", 0),
        "dividendo",
    )

    fila["mercado"] = str(
        fila.get("mercado", "")
    ).strip()

    fila["instrumento"] = str(
        fila.get("instrumento", "")
    ).strip()

    validar_nemo(
        fila["instrumento"]
    )

    fila["descripcion"] = neutralizar_formula(
        str(
            fila.get(
                "descripcion",
                "",
            )
        ).strip()
    )

    instrumento = _buscar_instrumento(
        fila
    )

    if tipo == "FACTOR":
        _extraer_factores(
            fila
        )

    elif tipo == "MONTO":
        _, factores_calculados = (
            _extraer_montos_y_calcular_factores(
                fila
            )
        )

        # Se guardan en Redis como evidencia del cálculo
        # realizado durante la previsualización.
        fila["factores_calculados"] = {
            str(numero): str(valor)
            for numero, valor
            in factores_calculados.items()
        }

    else:
        raise ErrorDeFila(
            "El tipo debe ser FACTOR o MONTO"
        )

    corredor = getattr(
        usuario,
        "corredor",
        None,
    )

    if corredor is None:
        raise ErrorDeFila(
            "El usuario no pertenece a una corredora"
        )

    existe = CalificacionTributaria.objects.filter(
        ejercicio=fila["ejercicio"],
        instrumento=instrumento,
        secuencia_evento=fila["secuencia"],
        corredor=corredor,
    ).exists()

    # Redis almacena JSON. Por eso se convierten
    # las fechas y Decimal a texto.
    fila["fecha_pago"] = (
        fila["fecha_pago"].isoformat()
    )

    fila["dividendo"] = str(
        fila["dividendo"]
    )

    return {
        "datos": fila,
        "accion": (
            "ACTUALIZAR"
            if existe
            else "INSERTAR"
        ),
    }


def _clave_fila(fila, usuario):
    """
    Construye la clave de negocio para detectar
    duplicados dentro del mismo archivo CSV.

    La corredora proviene del usuario autenticado.
    """

    corredor = getattr(
        usuario,
        "corredor",
        None,
    )

    corredor_id = (
        corredor.pk
        if corredor is not None
        else None
    )

    return (
        fila.get("ejercicio"),
        fila.get("instrumento"),
        fila.get("secuencia"),
        corredor_id,
    )


def _leer_csv(archivo, tipo, usuario):
    """
    Valida primero el archivo completo y después cada fila.

    Los errores de formato rechazan el archivo completo.

    Los errores de reglas de negocio afectan solo
    a la fila correspondiente.
    """

    contenido = archivo.read()

    validar_archivo(
        archivo.name,
        contenido,
    )

    try:
        texto = contenido.decode(
            "utf-8-sig"
        )
    except UnicodeDecodeError as error:
        raise ErrorDeFormato(
            "El archivo debe estar codificado en UTF-8"
        ) from error

    lector = csv.DictReader(
        io.StringIO(texto),
        delimiter=",",
    )

    if lector.fieldnames is None:
        raise ErrorDeFormato(
            "El archivo no contiene encabezado"
        )

    encabezado = [
        nombre.strip()
        for nombre in lector.fieldnames
        if nombre is not None
    ]

    validar_columnas(
        encabezado,
        tipo,
    )

    filas = []

    claves_vistas = set()

    for numero_fila, fila_original in enumerate(
        lector,
        start=2,
    ):
        if numero_fila - 1 > MAXIMO_FILAS:
            raise ErrorDeFormato(
                "El archivo supera el máximo de 50000 filas"
            )

        if None in fila_original:
            raise ErrorDeFormato(
                "Una fila contiene más columnas que el encabezado"
            )

        try:
            validada = _validar_fila(
                fila_original,
                tipo,
                usuario,
            )

            clave = _clave_fila(
                validada["datos"],
                usuario,
            )

            if clave in claves_vistas:
                raise ErrorDeFila(
                    "La clave ejercicio, instrumento, "
                    "secuencia y corredora está repetida "
                    "dentro del archivo CSV"
                )

            claves_vistas.add(
                clave
            )

            filas.append(
                {
                    "numero_fila": numero_fila,
                    "valida": True,
                    "motivo": None,
                    "accion": validada["accion"],
                    "datos": validada["datos"],
                }
            )

        except ErrorDeFila as error:
            filas.append(
                {
                    "numero_fila": numero_fila,
                    "valida": False,
                    "motivo": str(error),
                    "accion": None,
                    "datos": None,
                }
            )

    if not filas:
        raise ErrorDeFormato(
            "El archivo no contiene filas de datos"
        )

    return filas


class PrevisualizarCargaView(APIView):
    """
    Valida el archivo y guarda la previsualización
    temporalmente en Redis.

    No guarda calificaciones en PostgreSQL.
    """

    permission_classes = [
        IsAuthenticated,
        EsCorredor,
    ]

    parser_classes = [
        MultiPartParser,
        FormParser,
    ]

    def post(self, request):
        archivo = request.FILES.get(
            "archivo"
        )

        tipo = str(
            request.data.get(
                "tipo",
                "",
            )
        ).upper().strip()

        if archivo is None:
            return Response(
                {
                    "detalle": (
                        "Debe adjuntar un archivo"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if tipo not in TIPOS_PERMITIDOS:
            return Response(
                {
                    "detalle": (
                        "El tipo debe ser FACTOR o MONTO"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            filas = _leer_csv(
                archivo,
                tipo,
                request.user,
            )
        except ErrorDeFormato as error:
            return Response(
                {
                    "detalle": str(error),
                    "tipo_error": "FORMATO",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        token = guardar_previsualizacion(
            filas=filas,
            tipo=tipo,
            usuario_id=request.user.pk,
            nombre_archivo=archivo.name,
        )

        resumen = resumen_previsualizacion(
            filas
        )

        return Response(
            {
                "token": token,
                "vence_en_segundos": 1800,
                "resumen": resumen,
                "filas": [
                    {
                        "numero_fila": fila[
                            "numero_fila"
                        ],
                        "valida": fila["valida"],
                        "motivo": fila["motivo"],
                        "accion": fila["accion"],
                    }
                    for fila in filas
                ],
            },
            status=status.HTTP_200_OK,
        )


class ConfirmarCargaView(APIView):
    """
    Confirma una previsualización y ejecuta el Upsert.
    """

    permission_classes = [
        IsAuthenticated,
        EsCorredor,
    ]

    def post(self, request):
        token = str(
            request.data.get(
                "token",
                "",
            )
        ).strip()

        if not token:
            return Response(
                {
                    "detalle": (
                        "Debe indicar el token"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        previsualizacion = (
            obtener_previsualizacion(
                token
            )
        )

        # Se devuelve el mismo 404 tanto cuando el token
        # no existe como cuando pertenece a otro usuario.
        # Esto evita revelar la existencia de tokens ajenos.
        if (
            previsualizacion is None
            or int(
                previsualizacion.get(
                    "usuario_id",
                    -1,
                )
            )
            != request.user.pk
        ):
            return Response(
                {
                    "detalle": (
                        "El token no existe o ya venció"
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        filas = previsualizacion["filas"]

        filas_validas = [
            fila
            for fila in filas
            if fila["valida"] is True
        ]

        total = len(filas)

        cantidad_ok = len(
            filas_validas
        )

        cantidad_error = (
            total - cantidad_ok
        )

        # Una confirmación sin filas válidas no representa
        # una carga efectiva. Se rechaza antes de crear
        # CargaArchivo, modificar calificaciones o registrar
        # una acción permanente en la bitácora.
        #
        # El token no se elimina: permanece en Redis hasta
        # vencer por su TTL de 30 minutos.
        if cantidad_ok == 0:
            return Response(
                {
                    "detalle": (
                        "La previsualización no contiene "
                        "filas válidas para confirmar"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                carga = CargaArchivo.objects.create(
                    usuario=request.user,
                    tipo=previsualizacion["tipo"],
                    nombre_archivo=(
                        previsualizacion[
                            "nombre_archivo"
                        ]
                    ),
                    total=total,
                    ok=cantidad_ok,
                    con_error=cantidad_error,
                    estado=(
                        CargaArchivo.Estado.CON_ERRORES
                        if cantidad_error
                        else CargaArchivo.Estado.CONFIRMADA
                    ),
                )

                insertadas = 0
                actualizadas = 0

                for fila in filas_validas:
                    resultado = guardar_fila(
                        fila=fila["datos"],
                        tipo=previsualizacion["tipo"],
                        usuario=request.user,
                        carga=carga,
                    )

                    if resultado["creada"]:
                        insertadas += 1
                    else:
                        actualizadas += 1

        except (
            ErrorDeFila,
            ErrorDeCalculo,
            ValueError,
        ):
            return Response(
                {
                    "detalle": (
                        "No fue posible confirmar la carga"
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        registrar(
            usuario_id=request.user.pk,
            accion="CARGA",
            valor_nuevo={
                "carga_id": carga.pk,
                "tipo": carga.tipo,
                "nombre_archivo": (
                    carga.nombre_archivo
                ),
                "total": carga.total,
                "ok": carga.ok,
                "con_error": carga.con_error,
                "insertadas": insertadas,
                "actualizadas": actualizadas,
            },
        )

        eliminar_previsualizacion(
            token
        )

        return Response(
            {
                "carga_id": carga.pk,
                "total": total,
                "cargadas": cantidad_ok,
                "con_error": cantidad_error,
                "insertadas": insertadas,
                "actualizadas": actualizadas,
            },
            status=status.HTTP_201_CREATED,
        )