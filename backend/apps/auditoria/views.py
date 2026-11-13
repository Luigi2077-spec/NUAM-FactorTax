"""
Consulta de la bitácora MongoDB.

Solo el rol Auditor posee acceso de lectura.
"""

from datetime import datetime, time, timezone

from bson import ObjectId
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.auditoria.servicio import ACCIONES, COLECCION
from apps.core.conexiones import bd_mongo
from apps.core.throttling import CorredorPorTokenThrottle
from apps.cuentas.permisos import EsAuditor


MAXIMO_POR_PAGINA = 100
TAMANIO_POR_DEFECTO = 20


def _serializar_documento(documento):
    """
    Convierte ObjectId y datetime a valores JSON.
    """

    resultado = dict(documento)

    identificador = resultado.pop("_id", None)

    if isinstance(identificador, ObjectId):
        resultado["id"] = str(identificador)
    elif identificador is not None:
        resultado["id"] = str(identificador)

    fecha = resultado.get("fecha_hora")

    if isinstance(fecha, datetime):
        resultado["fecha_hora"] = fecha.isoformat()

    return resultado


def _entero_positivo(valor, predeterminado):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return predeterminado

    return numero if numero > 0 else predeterminado


class ConsultarBitacoraView(APIView):
    """
    GET /api/auditoria/

    Filtros:
    - fecha_desde: YYYY-MM-DD
    - fecha_hasta: YYYY-MM-DD
    - usuario: id numérico
    - calificacion: id numérico
    - accion: INGRESO, MODIFICACION, ELIMINACION o CARGA
    - pagina
    - por_pagina
    """

    permission_classes = [
        IsAuthenticated,
        EsAuditor,
    ]
    throttle_classes = [CorredorPorTokenThrottle]

    def get(self, request):
        filtros = {}

        usuario = request.query_params.get("usuario")
        calificacion = request.query_params.get(
            "calificacion"
        )
        accion = request.query_params.get("accion")
        fecha_desde = request.query_params.get(
            "fecha_desde"
        )
        fecha_hasta = request.query_params.get(
            "fecha_hasta"
        )

        if usuario:
            try:
                filtros["usuario_id"] = int(usuario)
            except ValueError:
                return Response(
                    {
                        "detalle": "usuario debe ser numérico",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if calificacion:
            try:
                filtros["id_calificacion"] = int(
                    calificacion
                )
            except ValueError:
                return Response(
                    {
                        "detalle": (
                            "calificacion debe ser numérica"
                        ),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if accion:
            accion = accion.upper().strip()

            if accion not in ACCIONES:
                return Response(
                    {
                        "detalle": "Acción no válida",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            filtros["accion"] = accion

        filtro_fecha = {}

        if fecha_desde:
            fecha = parse_date(fecha_desde)

            if fecha is None:
                return Response(
                    {
                        "detalle": (
                            "fecha_desde debe usar YYYY-MM-DD"
                        ),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            filtro_fecha["$gte"] = datetime.combine(
                fecha,
                time.min,
                tzinfo=timezone.utc,
            )

        if fecha_hasta:
            fecha = parse_date(fecha_hasta)

            if fecha is None:
                return Response(
                    {
                        "detalle": (
                            "fecha_hasta debe usar YYYY-MM-DD"
                        ),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            filtro_fecha["$lte"] = datetime.combine(
                fecha,
                time.max,
                tzinfo=timezone.utc,
            )

        if filtro_fecha:
            filtros["fecha_hora"] = filtro_fecha

        pagina = _entero_positivo(
            request.query_params.get("pagina"),
            1,
        )

        por_pagina = _entero_positivo(
            request.query_params.get("por_pagina"),
            TAMANIO_POR_DEFECTO,
        )

        por_pagina = min(
            por_pagina,
            MAXIMO_POR_PAGINA,
        )

        salto = (pagina - 1) * por_pagina

        coleccion = bd_mongo()[COLECCION]

        total = coleccion.count_documents(filtros)

        cursor = (
            coleccion
            .find(filtros)
            .sort("fecha_hora", -1)
            .skip(salto)
            .limit(por_pagina)
        )

        resultados = [
            _serializar_documento(documento)
            for documento in cursor
        ]

        return Response(
            {
                "pagina": pagina,
                "por_pagina": por_pagina,
                "total": total,
                "resultados": resultados,
            },
            status=status.HTTP_200_OK,
        )