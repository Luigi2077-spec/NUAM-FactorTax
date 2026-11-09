import pytest
from decimal import Decimal
from django.urls import reverse
from rest_framework import status

@pytest.mark.django_db
class TestContratoCalificaciones:
    def test_crear_desde_montos(self, api_client, corredor_user):
        api_client.force_authenticate(user=corredor_user)
        url = reverse('calificacion-list')
        montos = [1000] * 29
        data = {
            'ejercicio': 2026,
            'instrumento': 'ACC',
            'secuencia': 1,
            'mercado': 'LOCAL',
            'origen': 'MANUAL',
            'descripcion': 'Prueba montos',
            'montos': montos
        }
        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_filtro_duplicado(self, api_client, corredor_user):
        api_client.force_authenticate(user=corredor_user)
        url = reverse('calificacion-list') + '?ejercicio=2025&ejercicio=2026'
        response = api_client.get(url)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
