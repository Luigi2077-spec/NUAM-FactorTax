# Contrato del módulo 1 — Seguridad y acceso

**Responsable:** Jorge · **Rama:** `feature/seguridad-jorge` · **Carpetas:** `backend/apps/cuentas/` y `backend/apps/core/`
**Rúbrica:** 3.1.3 (pruebas, ISO 27000 y OWASP; prevención de vulnerabilidades y normativa de delitos informáticos), 3.1.2 (leyes y confiabilidad) y Actividad 3 de la pauta.
**Fuente en PI:** secciones 4.1 (autenticación y roles), 4.3 (estándares de código seguro), 4.4.1 (fuerza bruta y saturación), 4.7 (casos CP-SEC).

## Entregar PRIMERO (sábado 12:00)
`apps/cuentas/permisos.py` ya tiene una versión base (`EsCorredor`, `EsAuditor`, `EsAdministrador`). Los otros dos módulos dependen de ella. Revísala, corrígela si hace falta y súbela en un primer Pull Request pequeño.

## Qué hay que construir
1. **Login** `POST /api/auth/login/` (correo + contraseña). Devuelve access token (15 min) y refresh token (8 h). La configuración JWT ya está en `settings.py` (`SIMPLE_JWT`). Error genérico: "Credenciales inválidas", idéntico si el usuario no existe o la clave es incorrecta (evita enumerar usuarios).
2. **Refresh y logout** `POST /api/auth/refresh/` (con rotación) y `POST /api/auth/logout/` (invalida el refresh con la lista negra de `simplejwt`).
3. **Bloqueo por intentos fallidos (decisión vigente: 3, no 5).** 3 fallos seguidos del mismo correo + IP dentro de 15 minutos activan un bloqueo temporal: respuesta `429` con cabecera `Retry-After`. Primer bloqueo de 1 minuto; si vuelve a fallar al desbloquearse, 2, 4, 8… con tope de 30 minutos (*supuesto: confirmar con el Scrum Master*). Los contadores viven en **Redis** (`apps.core.conexiones.cliente_redis()`), con claves que expiran solas. Un login correcto reinicia el contador.
4. **Política de contraseñas.** Mínimo 12 caracteres, con mayúscula, minúscula, número y símbolo; rechazar contraseñas comunes y parecidas al correo, nombre o RUT. En `settings.py` ya están los validadores de Django (largo 12, comunes, numéricas, similitud). Falta el validador propio de complejidad: `apps/cuentas/validators.py` y agregarlo a `AUTH_PASSWORD_VALIDATORS`. Debe aplicarse en el cambio de contraseña (`POST /api/auth/cambiar-password/`) y en la creación de usuarios. Las contraseñas se guardan con el hash de Django (nunca en texto plano).
5. **Permisos por rol (RBAC)** según la matriz de PI 4.1.2: todo lo no permitido queda denegado y responde `403`. Auditor: solo lectura. Administrador: usuarios y parámetros, **sin** acceso a factores de las corredoras.
6. **Gestión de usuarios (solo Administrador)** `GET/POST /api/auth/usuarios/`. El serializer acepta solo campos permitidos: nadie puede asignarse rol ni corredor desde el cuerpo de una petición común (CP-SEC-12).
7. **Límite de peticiones:** 100 por minuto por token de corredor en los endpoints de consulta y cálculo, con contadores en Redis. Crear `apps/core/throttling.py` (clase de throttling de DRF) que responda `429`. Los otros módulos la agregan a sus vistas.
8. **Manejador global de excepciones (CP-SEC-10).** `apps/core/excepciones.py` y activarlo en `REST_FRAMEWORK["EXCEPTION_HANDLER"]`. Un error 500 responde un mensaje genérico, sin traza, rutas ni nombres de tablas; el detalle va al registro del servidor.
9. **Panel /admin:** hoy solo existe con `DEBUG=1`. Decidir y justificar qué se hace en producción.

## Qué NO hacer
Calificaciones, CSV y bitácora no son de este módulo. No modificar `models.py` ni migraciones (pedirlo al Scrum Master).

## Casos de prueba asignados (`apps/cuentas/tests/test_contrato_seguridad.py`)
| ID | Entrada | Resultado esperado |
|---|---|---|
| CP-SEC-01 (versión 3 intentos) | 3 logins con clave incorrecta en 15 min | Bloqueo temporal, respuesta 429 |
| CP-SEC-02 | Endpoint protegido sin cabecera Bearer | 401 |
| CP-SEC-03 | Access token con más de 15 minutos | 401 |
| CP-SEC-04 | Rol Auditor envía POST o DELETE | 403 |
| CP-SEC-10 | Forzar una excepción en el servidor | Sin traza, rutas ni nombres de tablas |
| CP-SEC-12 (usuarios) | Payload con rol o corredor no permitidos | Se ignoran o se rechazan |
Además, las demás pruebas del archivo (política de contraseñas, mensaje genérico, refresh rotado, logout, límite de 100/min).

## Criterios de aceptación
- Las pruebas anteriores pasan y ya no están en `skip`.
- Evidencia para la demo (capturas o Postman): login correcto, tercer intento fallido bloqueado, contraseña débil rechazada con su motivo, Auditor recibiendo 403, error 500 sin información interna.
- Puedes explicar cada control y a qué amenaza responde.

## Para la presentación oral (Actividad 3 y criterio 3.1.2)
Explica cómo cada control se relaciona con confidencialidad, integridad y disponibilidad, y con la normativa chilena de delitos informáticos y de protección de datos. **Investiga y cita en APA las leyes aplicables (por ejemplo, la ley de delitos informáticos y la de protección de datos personales) y confirma con el material de la Unidad 3 cuáles corresponden: no las des por sentadas.** Argumenta cómo la confiabilidad y el cumplimiento reducen riesgos y fortalecen la reputación de la empresa.

## Preguntas de defensa (practícalas)
1. ¿Por qué el mensaje de error del login es el mismo si el usuario no existe?
2. ¿Qué pasaría si los contadores de intentos se guardaran en memoria del servidor en vez de Redis?
3. ¿Para qué sirve rotar el refresh token y qué ataque dificulta?
4. ¿Qué es un IDOR y cómo lo evita este sistema?
5. ¿Por qué se guarda un hash de la contraseña y no la contraseña?
