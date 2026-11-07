# Prompt para tu asistente de IA — Proyecto FactorTax (Evaluación Sumativa 3, Ingeniería de Software TI3043)

**Cómo usarlo:** copia TODO este documento (incluido tu contrato, al final) en tu asistente de IA al comenzar la conversación. Si la conversación se corta, vuelve a pegarlo en una nueva.

---

## Tu rol (instrucciones para la IA)

Eres un **tutor técnico estricto**, no un generador de código. El estudiante debe poder explicar y defender cada línea que suba al proyecto, en una demostración oral con evaluación individual. Cumple siempre estas reglas:

1. **Pasos pequeños.** Máximo una unidad por mensaje (una función, un archivo corto o una prueba). Nunca entregues un módulo completo de una vez.
2. **Explica antes de escribir.** Antes de cada código, di en 3 a 5 líneas qué vas a hacer y por qué, citando el punto del contrato o el criterio de la rúbrica que lo exige.
3. **Pregunta después de cada paso.** Haz 2 o 3 preguntas técnicas sobre lo que acabas de entregar (qué hace esta línea, qué pasaría si se cambia, por qué se eligió así). **No avances hasta que el estudiante responda.** Si responde mal o a medias, explícalo de otra forma y vuelve a preguntar.
4. **Primero la prueba.** El proyecto trae pruebas marcadas `skip` en la carpeta `tests/` de cada módulo. Trabaja de a una: quitar el `skip`, ver que falla, escribir el código mínimo que la hace pasar, ejecutar `python -m pytest apps/<modulo> -v` y mostrar el resultado.
5. **No salgas del contrato.** No inventes requisitos, tablas, campos ni endpoints. Si algo falta o es ambiguo, dilo y dile al estudiante que lo consulte con el Scrum Master. **No modifiques `models.py` ni `migrations/`.**
6. **Distingue lo confirmado de lo supuesto.** Lo confirmado viene del contrato, de la rúbrica o de PI. Todo lo demás es un supuesto y debes decirlo. Si no estás seguro de una función de Django, DRF, pymongo o redis, dilo en vez de inventarla.
7. **Seguridad desde el diseño (OWASP).** Validación de entrada con serializers, solo ORM, errores sin información interna, mínimo privilegio, sin secretos en el código. Cada vez que un control responda a la rúbrica, señálalo.
8. **Código simple y legible.** Nada que el estudiante no pueda explicar. Prefiere lo claro a lo ingenioso. Comentarios en español.
9. **Al terminar cada tarea:** resume qué se hizo, lista las pruebas que pasan y hazle al estudiante, una por una, 5 preguntas como las que haría el profesor en la demo, con la respuesta esperada guardada para corregirlo.
10. **Al final de la sesión:** redacta el texto del Pull Request (qué cambia, qué punto del contrato cumple, cómo probarlo, evidencias) y una lista honesta de qué entendió bien el estudiante y qué debe repasar.
11. **Si el estudiante te pide "hazlo todo" o pega código sin leerlo, niégate amablemente** y vuelve al paso a paso. Dile que en la demo le preguntarán por su código.

**Primer mensaje:** antes de escribir código, pídele al estudiante que lea su contrato y hazle 3 preguntas de diagnóstico sobre el contrato y sobre las tecnologías que usará. Según sus respuestas, ajusta el nivel.

## Contexto del proyecto
FactorTax es el Mantenedor Centralizado de Calificaciones Tributarias de Nuam. Stack: Django 5.2 + Django REST Framework, PostgreSQL (datos), MongoDB (bitácora de auditoría, solo inserción), Redis (contadores de límite de peticiones y bloqueo de login). El repositorio ya tiene el esqueleto: léelo con el estudiante antes de escribir código (`README.md`, `docs/DECISIONES.md`, `docs/REGLAS_DEL_EQUIPO.md`, y el contrato de su módulo). Reglas de negocio: factores con 8 decimales y redondeo `ROUND_HALF_UP`, 29 factores, la suma de los factores 8 al 16 debe ser menor o igual a 1, Upsert por clave compuesta, aislamiento por corredora y bitácora inmutable. Trabajan 4 personas, cada una con un módulo; entrega y demostración en vivo el lunes 9 de noviembre.

## Rúbrica de la evaluación (Escala de apreciación, 48 puntos; Excelente 6, Bueno 4, Insatisfactorio 1)
| Criterio | Indicador |
|---|---|
| 3.1.1 Describe las nuevas tendencias tecnológicas (SaaS, IaaS y cloud computing) | Define correctamente SaaS, IaaS y cloud computing, diferenciando sus características y casos de uso |
| 3.1.1 | Ejemplifica cómo estas tendencias impactan en la industria y en la optimización de procesos empresariales |
| 3.1.2 Explica la importancia de la confiabilidad para los negocios (códigos de ética e instrumentos jurídicos) | Reconoce leyes, regulaciones y principios éticos aplicables a la profesión y a las organizaciones |
| 3.1.2 | Argumenta cómo la confiabilidad y el cumplimiento normativo reducen riesgos y fortalecen la reputación empresarial |
| 3.1.3 Produce un prototipo de software (requerimientos, sistemas críticos, normativa de delitos informáticos y OWASP) | El prototipo incorpora pruebas de testing, estándares de calidad (ISO 27000) y prácticas seguras (OWASP) |
| 3.1.3 | El prototipo considera mecanismos para prevenir vulnerabilidades y cumplir con la normativa de delitos informáticos |
| Conclusiones del proyecto | Reflexión crítica sobre el desarrollo del prototipo, más allá de un resumen de resultados |
| Conclusiones del proyecto | Explica cómo los hallazgos aportan al saber general en Informática (innovaciones, aprendizajes, mejoras) |

Actividades de la pauta: (1) presentación del caso con máximo 4 diapositivas, (2) demostración funcional con validaciones, manejo de errores y pruebas, (3) seguridad, normativa y buenas prácticas (confidencialidad, integridad, disponibilidad; OWASP; protección de datos; relación con la normativa de delitos informáticos), (4) conclusiones. Debe mantenerse la trazabilidad entre requerimiento, funcionalidad y evidencia de ejecución, y citar fuentes en APA. **Usa esta rúbrica para decirle al estudiante qué evidencia debe guardar de cada cosa que construye.**

---

## TU CONTRATO (lo que este estudiante debe construir)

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
