# Elementos de trabajo para Azure DevOps

PBI = Product Backlog Item: un elemento del backlog del producto (una funcionalidad o trabajo que aporta valor).
Cada PBI se divide en Tasks (tareas) más pequeñas. En este proyecto el proceso es Scrum.

Todos los de abajo van en el **Sprint 5** (26/10 – 08/11/2026), excepto el primero, que va al backlog sin Sprint.
Estados: PBI New → Approved → Committed → Done. Task: To Do → In Progress → Done. No marcar Done lo que no esté terminado.

## 0. (Sin Sprint) Alinear documentación de PI con decisiones vigentes
Descripción: actualizar los documentos de PI según `docs/DECISIONES.md` (suma 8 al 16 en el diagrama de procesos, 3 intentos de login, política de contraseñas, Redis definido, clave del Upsert, DER).
Criterio de aceptación: cada fila "Pendiente en PI" de DECISIONES.md corregida y revisada.

## 1. Módulo Seguridad y acceso — Jorge
Tasks: login con JWT (15 min / 8 h) · refresh con rotación y logout · bloqueo a 3 intentos con Redis · política de contraseñas · permisos por rol · gestión de usuarios (Administrador) · límite de 100 peticiones/min · manejador global de excepciones · pruebas CP-SEC-01, 02, 03, 04, 10 y 12.
Criterio de aceptación: las pruebas de `test_contrato_seguridad.py` pasan; Pull Request aprobado.

## 2. Módulo Calificaciones y motor de cálculo — Benjamín
Tasks: CRUD con filtros (mercado, origen, periodo) · ingreso por montos y por factores · motor de cálculo y validación de suma 8 al 16 · aislamiento por corredor · registro en bitácora · conectar pantallas Mantenedor e Ingreso · pruebas CP-SEC-05, 06, 07, 08, 11 y 12.
Criterio de aceptación: las pruebas de `test_contrato_calificaciones.py` y `test_motor.py` pasan; Pull Request aprobado.

## 3. Módulo Cargas CSV y bitácora — Loreto
Tasks: previsualización sin guardar · validación de formato (solo .csv) · Upsert por clave compuesta · carga de montos con cálculo · saneamiento de fórmulas · bitácora de solo inserción en MongoDB · consulta de bitácora para el Auditor · conectar la pantalla Carga masiva · pruebas CP-SEC-09 y las del contrato.
Criterio de aceptación: las pruebas de `test_contrato_cargas.py` pasan; Pull Request aprobado.

## 4. Integración, evidencias y demo — Luis
Tasks: revisión de Pull Requests · integración en main · ejecución de las pruebas completas y captura de evidencias · ensayo de la demo · diapositivas 1 y 2 y conclusiones.
Criterio de aceptación: todo integrado en main el domingo 8 a las 20:00; ensayo realizado el lunes.

## 5. Presentación (máximo 4 diapositivas)
Tasks: diapositiva 3 "Solución y tendencias tecnológicas (SaaS, IaaS, cloud)" — Loreto · diapositiva 4 "Arquitectura y tecnologías" — Benjamín · explicación oral de seguridad y normativa — Jorge.
