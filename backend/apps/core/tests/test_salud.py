import pytest
from django.test import Client


@pytest.mark.django_db
def test_salud_responde_ok():
    """Requiere los 3 servicios de Docker levantados (docker compose up -d)."""
    respuesta = Client().get("/api/salud/")
    assert respuesta.status_code == 200, respuesta.json()
    assert respuesta.json() == {"postgresql": "ok", "mongodb": "ok", "redis": "ok"}
