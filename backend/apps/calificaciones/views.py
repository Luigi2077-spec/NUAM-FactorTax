from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .motor import calcular_calificaciones

class CalcularCalificacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            data = request.data
            corredora_id = request.user.profile.corredora_id if hasattr(request.user, 'profile') else None
            resultado = calcular_calificaciones(data, corredora_id=corredora_id)
            return Response({"status": "success", "data": resultado}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ListarGuardarCalificacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"calificaciones": []}, status=status.HTTP_200_OK)

    def post(self, request):
        return Response({"message": "Calificaciones guardadas exitosamente"}, status=status.HTTP_201_CREATED)
