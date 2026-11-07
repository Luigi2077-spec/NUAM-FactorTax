from django.db import connection
from django.http import JsonResponse

from .conexiones import bd_mongo, cliente_redis


def salud(request):
    """Comprueba que PostgreSQL, MongoDB y Redis responden. No expone detalles de los errores."""
    estado = {}

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        estado["postgresql"] = "ok"
    except Exception:
        estado["postgresql"] = "error"

    try:
        bd_mongo().command("ping")
        estado["mongodb"] = "ok"
    except Exception:
        estado["mongodb"] = "error"

    try:
        cliente_redis().ping()
        estado["redis"] = "ok"
    except Exception:
        estado["redis"] = "error"

    codigo = 200 if all(v == "ok" for v in estado.values()) else 503
    return JsonResponse(estado, status=codigo)
