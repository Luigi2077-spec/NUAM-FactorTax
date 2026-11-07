"""Bitácora de auditoría en MongoDB (colección de solo inserción).

Versión base FUNCIONAL: cualquier módulo puede llamar a `registrar(...)` desde el primer día.
El módulo Cargas/Bitácora la endurece (usuario de MongoDB solo con permiso de insertar, índices,
consulta para el Auditor). No existe ninguna función para modificar ni borrar registros: es a propósito.
"""
from datetime import datetime, timezone
from decimal import Decimal

from apps.core.conexiones import bd_mongo

COLECCION = "bitacora"
ACCIONES = ("INGRESO", "MODIFICACION", "ELIMINACION", "CARGA")


def _normalizar(valor):
    """MongoDB no guarda Decimal de Python: se convierte a texto para no perder los 8 decimales."""
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, dict):
        return {str(k): _normalizar(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_normalizar(v) for v in valor]
    return valor


def registrar(usuario_id, accion, id_calificacion=None, valor_anterior=None, valor_nuevo=None):
    """Agrega un registro a la bitácora. Devuelve el id del documento insertado.

    Sin llaves foráneas: el registro debe sobrevivir aunque se elimine la calificación o el usuario.
    """
    if accion not in ACCIONES:
        raise ValueError(f"Acción no válida: {accion}")
    documento = {
        "usuario_id": usuario_id,
        "id_calificacion": id_calificacion,
        "accion": accion,
        "fecha_hora": datetime.now(timezone.utc),
        "valor_anterior": _normalizar(valor_anterior),
        "valor_nuevo": _normalizar(valor_nuevo),
    }
    return bd_mongo()[COLECCION].insert_one(documento).inserted_id
