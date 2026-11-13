# FactorTax — Mantenedor Centralizado de Calificaciones Tributarias (prototipo)

Backend: Django REST Framework · Datos: PostgreSQL · Bitácora: MongoDB · Límite de peticiones: Redis.
Frontend de referencia: `frontend/index.html` (prototipo de pantallas; se conecta a la API por módulo).

## Estructura

```
docker-compose.yml        Servicios: PostgreSQL, MongoDB, Redis
.env.example              Plantilla de configuración (copiar a .env; nunca subir .env)
backend/
  config/                 Configuración de Django y rutas principales
  apps/core/              Conexiones (Mongo/Redis), endpoint /api/salud/, datos iniciales
  apps/cuentas/           Usuarios, roles, corredores, permisos            -> módulo 1 Seguridad
  apps/calificaciones/    Calificaciones, 29 factores, motor de cálculo    -> módulo 2 Calificaciones
  apps/cargas/            Carga masiva CSV                                 -> módulo 3 Cargas y bitácora
  apps/auditoria/         Bitácora en MongoDB                              -> módulo 3 Cargas y bitácora
frontend/                 Prototipo HTML
docs/                     Contratos por módulo, reglas del equipo, decisiones, prompts, PBIs
```

## Primer arranque (lo hace UNA persona: el Scrum Master)

Requisitos: Docker Desktop (con WSL2), Python 3.10 o superior, Git. Comandos en PowerShell, dentro de la carpeta del repositorio.

1. **Configuración:** `Copy-Item .env.example .env` y abrir `.env` para cambiar las tres claves (solo letras y números).
2. **Servicios:** `docker compose up -d` y luego `docker compose ps`. Los tres deben aparecer `running` / `healthy` (la primera vez descarga imágenes: 5 a 10 minutos).
3. **Entorno de Python:**
   ```
   cd backend
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   Si PowerShell bloquea el script de activación: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` y repetir.
4. **Base de datos:**
   ```
   python manage.py makemigrations cuentas cargas calificaciones
   python manage.py migrate
   python manage.py seed_inicial
   python manage.py createsuperuser
   ```
   La contraseña del superusuario debe cumplir la política (mínimo 12 caracteres).
5. **Servidor:** `python manage.py runserver` y abrir http://127.0.0.1:8000/api/salud/ — debe mostrar:
   `{"postgresql": "ok", "mongodb": "ok", "redis": "ok"}`
6. **Pruebas:** desde `backend`, ejecuta `python manage.py check` y luego `python -m pytest -v apps/calificaciones`. Ejecuta `python -m pytest -v apps/cuentas` y `python -m pytest -v apps/cargas` con PostgreSQL y Redis de pruebas disponibles. La suite de cargas y auditoría puede insertar documentos en MongoDB: usa una instancia/base aislada de pruebas, nunca una bitácora compartida o con datos reales. Las escrituras externas a MongoDB no se revierten al finalizar las pruebas.
7. **Subir las migraciones a `main`** (carpetas `apps/*/migrations/`). Hasta que no estén en `main`, nadie crea su rama.

Si algo falla con MongoDB o Redis, revisa `docker compose ps` y los registros con `docker compose logs mongo redis`. No borres volúmenes para resolver un error de conexión: contienen datos persistentes. Para pruebas destructivas o de escritura, utiliza servicios y credenciales aislados.

## Cada integrante, después del primer arranque

`git clone`, `copy .env.example .env`, `docker compose up -d`, crear el entorno de Python (paso 3), `python manage.py migrate`, `python manage.py seed_inicial`, y crear su rama (`docs/REGLAS_DEL_EQUIPO.md`).

## Ver el frontend

```
cd frontend
py -m http.server 5500
```
Abrir http://localhost:5500 (aún no está conectado a la API: cada módulo conecta su pantalla).
