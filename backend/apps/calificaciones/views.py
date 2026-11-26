"""Vistas del módulo Calificaciones (contrato 02)."""
from decimal import Decimal

from django.db import IntegrityError, transaction
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.auditoria.servicio import registrar
from apps.cuentas.permisos import EsAuditor, EsCorredor

from . import motor
from .models import (
    CalificacionFactor, CalificacionMonto, CalificacionTributaria, CatalogoFactor,
)
from .serializers import CalificacionDetalleSerializer, CalificacionSerializer, a_texto

NUMEROS_FACTOR = set(range(8, 37))  # los 29 factores: del 8 al 36
LIMITE_FACTOR = Decimal("100")      # DecimalField(10, 8) no admite 100 o más
LIMITE_MONTO = Decimal(10) ** 14    # DecimalField(18, 4) admite hasta 14 enteros
CUATRO_DECIMALES = Decimal("0.0001")
FILTROS = ("mercado", "origen", "ejercicio", "pendiente")


def _error(error):
    """Los mensajes de ErrorDeCalculo son seguros para el cliente (lo define motor.py)."""
    return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)


def _dict_por_numero(datos, nombre):
    """Convierte las claves a int y exige exactamente los factores 8 al 36."""
    mensaje = f"'{nombre}' debe indicar exactamente los 29 factores, numerados del 8 al 36"
    if not isinstance(datos, dict):
        raise motor.ErrorDeCalculo(mensaje)
    try:
        convertido = {int(k): v for k, v in datos.items()}
    except (TypeError, ValueError):
        raise motor.ErrorDeCalculo(mensaje)
    if set(convertido) != NUMEROS_FACTOR:
        raise motor.ErrorDeCalculo(mensaje)
    return convertido


def _resolver(datos, obligatorio):
    """Devuelve (factores, montos). Montos puede ser None (ingreso por factores manuales)."""
    if "montos" in datos and "factores" in datos:
        raise motor.ErrorDeCalculo("Envíe 'montos' o 'factores', no ambos")
    if "montos" in datos:
        montos = {}
        for numero, bruto in _dict_por_numero(datos["montos"], "montos").items():
            monto = motor.a_decimal(bruto)
            if abs(monto) >= LIMITE_MONTO:
                raise motor.ErrorDeCalculo("Un monto excede el máximo permitido")
            montos[numero] = monto
        factores = motor.calcular_factores(montos)   # valida negativos, total cero y cantidad
        motor.validar_suma(factores)                 # suma 8 al 16 <= 1
        return factores, {n: m.quantize(CUATRO_DECIMALES) for n, m in montos.items()}
    if "factores" in datos:
        factores = {}
        for numero, bruto in _dict_por_numero(datos["factores"], "factores").items():
            valor = motor.redondear8(bruto)
            if valor < 0 or valor >= LIMITE_FACTOR:
                raise motor.ErrorDeCalculo("Cada factor debe estar entre 0 y 99.99999999")
            factores[numero] = valor
        motor.validar_suma(factores)
        return factores, None
    if obligatorio:
        raise motor.ErrorDeCalculo("Debe enviar 'montos' o 'factores'")
    return None, None


def _guardar_factores_y_montos(calificacion, factores, montos):
    catalogo = {f.numero: f for f in CatalogoFactor.objects.filter(numero__in=NUMEROS_FACTOR)}
    if set(catalogo) != NUMEROS_FACTOR:
        raise motor.ErrorDeCalculo("El catálogo de factores está incompleto")
    calificacion.factores.all().delete()
    calificacion.montos.all().delete()
    CalificacionFactor.objects.bulk_create(
        [CalificacionFactor(calificacion=calificacion, factor=catalogo[n], valor=v)
         for n, v in factores.items()]
    )
    if montos is not None:
        CalificacionMonto.objects.bulk_create(
            [CalificacionMonto(calificacion=calificacion, factor=catalogo[n], monto=m)
             for n, m in montos.items()]
        )


class CalificacionViewSet(viewsets.GenericViewSet):
    serializer_class = CalificacionSerializer

    def get_permissions(self):
        # Corredor consulta y escribe; Auditor solo consulta; Administrador queda fuera.
        if self.action in ("list", "retrieve"):
            return [(EsCorredor | EsAuditor)()]
        return [EsCorredor()]

    def get_queryset(self):
        # La corredora sale SIEMPRE de request.user, nunca del cuerpo ni de la URL.
        corredor = getattr(self.request.user, "corredor", None)
        if corredor is None:
            return CalificacionTributaria.objects.none()
        consulta = (
            CalificacionTributaria.objects.filter(corredor=corredor)
            .select_related("instrumento__mercado")
            .order_by("id")
        )
        if self.action == "list":
            return self._aplicar_filtros(consulta)
        return consulta.prefetch_related("factores__factor", "montos__factor")

    def _aplicar_filtros(self, consulta):
        params = self.request.query_params
        for nombre in FILTROS:
            if len(params.getlist(nombre)) > 1:
                raise ValidationError({"detail": f"El parámetro '{nombre}' no puede repetirse"})
        ejercicio = params.get("ejercicio")
        if ejercicio is not None:
            consulta = consulta.filter(ejercicio=self._entero(ejercicio, "ejercicio", 32767))
        mercado = params.get("mercado")
        if mercado is not None:
            consulta = consulta.filter(
                instrumento__mercado__codigo=self._entero(mercado, "mercado", 32767)
            )
        origen = params.get("origen")
        if origen is not None:
            if origen not in CalificacionTributaria.Origen.values:
                raise ValidationError({"detail": "Valor de 'origen' no válido"})
            consulta = consulta.filter(origen=origen)
        pendiente = params.get("pendiente")
        if pendiente is not None:
            valores = {"true": True, "false": False}
            if pendiente.lower() not in valores:
                raise ValidationError({"detail": "Valor de 'pendiente' no válido (use true o false)"})
            consulta = consulta.filter(pendiente=valores[pendiente.lower()])
        return consulta

    @staticmethod
    def _entero(texto, nombre, maximo):
        try:
            numero = int(texto)
        except ValueError:
            raise ValidationError({"detail": f"'{nombre}' debe ser un número entero"})
        if not 0 <= numero <= maximo:
            raise ValidationError({"detail": f"'{nombre}' fuera de rango"})
        return numero

    def _datos(self, request):
        if not isinstance(request.data, dict):
            raise ValidationError({"detail": "El cuerpo debe ser un objeto JSON"})
        return request.data

    def _recargar(self, pk):
        return self.get_queryset().get(pk=pk)

    @staticmethod
    def _foto(instancia):
        """Copia del registro (con factores y montos) para la bitácora."""
        return dict(CalificacionDetalleSerializer(instancia).data)

    # ---- lectura ----
    def list(self, request):
        datos = self.get_serializer(self.get_queryset(), many=True).data
        return Response(datos)

    def retrieve(self, request, pk=None):
        return Response(CalificacionDetalleSerializer(self.get_object()).data)

    # ---- escritura ----
    def create(self, request):
        datos = self._datos(request)
        serializer = self.get_serializer(data=datos)
        serializer.is_valid(raise_exception=True)
        try:
            factores, montos = _resolver(datos, obligatorio=True)
            with transaction.atomic():
                calificacion = serializer.save(
                    corredor=request.user.corredor,
                    usuario_ult_mod=request.user,
                    fuente_ingreso=CalificacionTributaria.FuenteIngreso.MANUAL,
                )
                _guardar_factores_y_montos(calificacion, factores, montos)
                nueva = self._recargar(calificacion.pk)
                foto = self._foto(nueva)
                registrar(request.user.id, "INGRESO", calificacion.pk, None, foto)
        except motor.ErrorDeCalculo as error:
            return _error(error)
        except IntegrityError:
            return Response(
                {"detail": "Ya existe una calificación con ese ejercicio, instrumento y secuencia"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(foto, status=status.HTTP_201_CREATED)

    def _actualizar(self, request, parcial):
        instancia = self.get_object()
        anterior = self._foto(instancia)
        datos = self._datos(request)
        serializer = self.get_serializer(instancia, data=datos, partial=parcial)
        serializer.is_valid(raise_exception=True)
        try:
            factores, montos = _resolver(datos, obligatorio=False)
            with transaction.atomic():
                calificacion = serializer.save(usuario_ult_mod=request.user)  # refresca fecha_ult_modificacion
                if factores is not None:
                    _guardar_factores_y_montos(calificacion, factores, montos)
                nueva = self._foto(self._recargar(calificacion.pk))
                registrar(request.user.id, "MODIFICACION", calificacion.pk, anterior, nueva)
        except motor.ErrorDeCalculo as error:
            return _error(error)
        except IntegrityError:
            return Response(
                {"detail": "Ya existe una calificación con ese ejercicio, instrumento y secuencia"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(nueva)

    def update(self, request, pk=None):
        return self._actualizar(request, parcial=False)

    def partial_update(self, request, pk=None):
        return self._actualizar(request, parcial=True)

    def destroy(self, request, pk=None):
        instancia = self.get_object()
        id_calificacion = instancia.pk
        anterior = self._foto(instancia)
        with transaction.atomic():
            instancia.delete()  # borra en cascada sus factores y montos
            registrar(request.user.id, "ELIMINACION", id_calificacion, anterior, None)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ---- cálculo sin guardar ----
    def calcular(self, request):
        datos = self._datos(request)
        if "montos" not in datos:
            return Response({"detail": "Se requiere el campo 'montos'"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            factores, _ = _resolver({"montos": datos["montos"]}, obligatorio=True)
        except motor.ErrorDeCalculo as error:
            return _error(error)
        return Response({"factores": {str(n): a_texto(v) for n, v in sorted(factores.items())}})