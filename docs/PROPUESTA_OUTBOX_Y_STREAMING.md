# Propuesta de Outbox y evaluación de lectura CSV

## Contexto

Esta propuesta corresponde al módulo de Cargas CSV y Bitácora.

No incluye implementación, modelos ni migraciones. Su objetivo es
documentar una solución para la inconsistencia potencial entre PostgreSQL
y MongoDB, y evaluar la lectura actual de archivos CSV.

---

# 1. Problema de consistencia entre PostgreSQL y MongoDB

## Estado actual confirmado

Actualmente, `ConfirmarCargaView` realiza el siguiente flujo:

1. Inicia una transacción PostgreSQL.
2. Crea `CargaArchivo`.
3. Inserta o actualiza las calificaciones.
4. Finaliza la transacción PostgreSQL.
5. Ejecuta `registrar()` para escribir la auditoría en MongoDB.
6. Elimina el token de Redis.

La llamada a `registrar()` ocurre después de confirmar PostgreSQL.

Si MongoDB falla:

- PostgreSQL conserva la carga y las calificaciones.
- La auditoría no queda registrada.
- La API puede responder HTTP 500.
- El token de Redis permanece disponible.
- Un reintento puede crear un segundo `CargaArchivo`.

Este estado incumple el requisito de auditoría obligatoria.

---

# 2. Propuesta: Transactional Outbox

## Objetivo

Guardar la carga y una obligación durable de auditoría dentro de la misma
transacción PostgreSQL.

La escritura posterior en MongoDB se realiza mediante un proceso
idempotente con reintentos.

## Modelo conceptual

Se propone una entidad PostgreSQL similar a:

```text
EventoAuditoriaOutbox
- id: UUID
- tipo_evento: CARGA
- usuario_id
- carga_id
- payload: JSON
- estado: PENDIENTE | PROCESANDO | PROCESADO | FALLIDO
- intentos
- proximo_intento
- ultimo_error
- creado_en
- procesado_en