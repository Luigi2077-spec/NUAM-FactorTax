# Evidencias de validación - Módulo de Cargas CSV y Bitácora

## Responsable

Loreto Millanao

## Versión validada

- Commit integrado: `ba2b4c1`
- Rama utilizada para la validación: `integration/prueba-final-loreto`

## Resultados automatizados

- Django system check: 0 problemas
- Migraciones pendientes: 0
- Auditoría: 2 passed
- Cargas: 14 passed
- Suite integrada: 110 passed, 9 skipped y 0 failed

## Casos funcionales comprobados

1. Servicios PostgreSQL, MongoDB y Redis en estado saludable.
2. Previsualización de carga FACTOR.
3. Confirmación de carga FACTOR.
4. Upsert: segunda carga actualiza sin duplicar.
5. Previsualización y confirmación de carga MONTO.
6. Rechazo por total de montos igual a cero.
7. Detección de claves repetidas dentro del mismo CSV.
8. Rechazo de archivo con columna obligatoria faltante.
9. Rechazo de archivo ZIP renombrado como CSV.
10. Neutralización de CSV Injection, CP-SEC-09.
11. Corredor recibe HTTP 403 al consultar Auditoría.
12. Auditor puede consultar Auditoría.
13. Auditor recibe HTTP 403 al intentar cargar archivos.
14. Registro de cargas FACTOR y MONTO en la bitácora.

## Hallazgo menor

El frontend mantiene habilitado el botón `Confirmar carga` cuando la
previsualización contiene cero filas válidas. El backend conserva la
integridad y realiza cero inserciones y cero actualizaciones.

No se modificó el código del producto durante esta validación.
