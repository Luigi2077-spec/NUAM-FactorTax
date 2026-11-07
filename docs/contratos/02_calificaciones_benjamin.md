# Contrato del módulo 2 — Calificaciones y motor de cálculo

**Responsable:** Benjamín · **Rama:** `feature/calificaciones-benjamin` · **Carpeta:** `backend/apps/calificaciones/`
**Rúbrica:** 3.1.3 (prototipo funcional, pruebas y prácticas seguras) y Actividad 2 (demostración con validaciones y manejo de errores).
**Requisitos de PI:** RF01 filtros, RF02 detalle, RF03 nueva calificación, RF04 conversión de montos a factores, RF05 suma de factores 8 al 16 ≤ 1, RF06 29 factores, RF07 modificación, RF08 eliminación, RF09 aislamiento local (solo por corredor, ver `docs/DECISIONES.md` #8).
**Depende de:** permisos por rol de Jorge (`apps/cuentas/permisos.py`, ya hay una versión base) y `apps.auditoria.servicio.registrar` (ya funciona).

## Qué hay que construir
1. **Endpoints** (rol Corredor; el Auditor puede solo consultar; el Administrador no tiene acceso):
   - `GET /api/calificaciones/` — lista con filtros `mercado`, `origen`, `ejercicio` (RF01), solo de la corredora del usuario. Cada registro muestra su `fuente_ingreso` (Manual / Carga masiva / Sistema).
   - `GET /api/calificaciones/{id}/` — detalle con sus 29 factores y montos (RF02).
   - `POST /api/calificaciones/` — crea por montos (el sistema calcula los factores) o por factores manuales (RF03, RF04, RF06).
   - `PUT/PATCH /api/calificaciones/{id}/` — modifica; actualiza `fecha_ult_modificacion` (RF07).
   - `DELETE /api/calificaciones/{id}/` — elimina junto con sus factores y montos (RF08).
   - `POST /api/calificaciones/calcular/` — recibe 29 montos y devuelve los 29 factores **sin guardar** (para la pestaña Montos del prototipo).
2. **Motor de cálculo.** `apps/calificaciones/motor.py` ya existe, con sus pruebas pasando (`test_motor.py`). Úsalo tal cual. Todo el cálculo con `Decimal`, nunca `float`; 8 decimales con redondeo `ROUND_HALF_UP`. **La fórmula monto → factor es provisoria** (ver `docs/DECISIONES.md` #9): decláralo en la demo.
3. **Regla de negocio:** suma de factores 8 al 16 ≤ 1, si no, error `400` con mensaje claro (`validar_suma`).
4. **Aislamiento por corredor:** el corredor de la calificación sale de `request.user.corredor`, **nunca** del cuerpo de la petición. Un corredor no ve ni modifica los datos de otro.
5. **Clave única:** ejercicio + instrumento + secuencia + corredor. Si se repite en un POST, error controlado (no un 500).
6. **Seguridad de entrada:** serializers con campos permitidos explícitos; ignorar o rechazar `id_corredor`, `corredor`, `rol` y similares en el payload (CP-SEC-12); rechazar parámetros repetidos como `?ejercicio=2025&ejercicio=2026` con 400 (CP-SEC-08); filtros solo con el ORM (CP-SEC-07). El campo `descripcion` se guarda como texto y se devuelve como texto (CP-SEC-11).
7. **Bitácora:** ingreso, modificación y eliminación llaman a `registrar(...)` con el valor anterior y el nuevo.
8. **Frontend:** conectar las pantallas **Mantenedor** e **Ingreso** del prototipo a la API (reemplazar las filas escritas a mano). El token JWT se guarda en una variable en memoria, no en `localStorage`. Mostrar los textos con `textContent`, no con `innerHTML` (evita XSS).

## Qué NO hacer
Carga CSV, bitácora y login no son de este módulo. No modificar `models.py` ni migraciones. No inventar campos ni endpoints.

## Casos de prueba asignados
`apps/calificaciones/tests/test_contrato_calificaciones.py` (más `test_motor.py`, que ya pasa):
| ID | Entrada | Resultado esperado |
|---|---|---|
| CP-SEC-05 | Corredor A modifica una calificación de la corredora B | 403 o 404 y no altera el registro |
| CP-SEC-06 | Corredor consulta el mantenedor | Solo registros de su corredora |
| CP-SEC-07 | Filtro con `' OR 1=1 --` | No altera la consulta; error controlado |
| CP-SEC-08 | `?ejercicio=2025&ejercicio=2026` | 400 |
| CP-SEC-11 | Descripción con `<script>alert(1)</script>` | Se muestra como texto, no se ejecuta |
| CP-SEC-12 | Payload con `id_corredor` o rol no permitidos | Se ignora o se rechaza |
Y de integración (PI 4.7): ingreso completo con 29 factores, factor leído de la BD idéntico al guardado, filtros por mercado/origen/periodo.

## Criterios de aceptación
- Las pruebas pasan y ya no están en `skip`.
- Demo: ingresar por montos, ver los factores calculados, intentar guardar con suma > 1 (rechazado con mensaje), modificar, eliminar, y mostrar que otro corredor no ve el registro.
- Puedes explicar por qué `Decimal` y no `float`.

## Para la presentación (diapositiva 4: arquitectura y tecnologías)
Capas (frontend, API REST, motor de cálculo, PostgreSQL/MongoDB/Redis), por qué cada tecnología, y cómo se relaciona cada requisito con su implementación y su evidencia (trazabilidad exigida por la pauta).

## Preguntas de defensa (practícalas)
1. ¿Por qué `0.1 + 0.2` falla con `float` y cómo lo resuelve `Decimal`?
2. ¿Cómo sabe el sistema a qué corredora pertenece lo que guardas?
3. ¿Qué hace la restricción única y qué responde la API si se viola?
4. ¿Por qué el filtro `' OR 1=1 --` no funciona contra el ORM?
5. ¿Qué parte del cálculo es provisoria y qué falta para dejarla definitiva?
