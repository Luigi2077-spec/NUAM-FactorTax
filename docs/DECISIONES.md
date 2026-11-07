# Registro de decisiones y diferencias con PI

La versión más nueva manda. Las filas "Pendiente en PI" son correcciones que se harán DESPUÉS de esta entrega
(ver el ítem del backlog "Alinear documentación de PI con decisiones vigentes").

| # | Tema | PI / prototipo (versión anterior) | Vigente en el prototipo | Quién lo decidió | Pendiente en PI |
|---|------|-----------------------------------|-------------------------|------------------|-----------------|
| 1 | Suma de factores | Diagrama de procesos: "8 al 19" | **8 al 16 ≤ 1** (el texto de PI y las reglas de negocio ya dicen 8 al 16) | Confirmado por revisión de PI | Corregir el diagrama de procesos |
| 2 | Intentos de login fallidos | PI 4.4.1 y prototipo: 5 intentos | **3 intentos** en 15 min | Decisión del Scrum Master (6-nov) | Actualizar PI 4.4.1, caso CP-SEC-01 y el mensaje del prototipo |
| 3 | Duración del bloqueo | "Incremento exponencial", sin valor | **Supuesto:** 1 min y se duplica (1, 2, 4, 8; tope 30 min) | Supuesto de la IA, confirmar | Fijar el valor en PI |
| 4 | Contraseñas | PI no fija reglas | **12+ caracteres, mayúscula, minúscula, número y símbolo; no común ni parecida al correo/RUT** | Decisión del Scrum Master | Agregar la política a PI 4.1 |
| 5 | Redis | Tabla de tecnologías: "(opcional)" | **Implementado** (bloqueo de login y 100 peticiones/min por token) | Alineación PI–ISW | Quitar "(opcional)" |
| 6 | Clave del Upsert | Notas: ejercicio+mercado+instrumento+secuencia. Texto PI: ejercicio+instrumento+secuencia+corredor. DER: solo ejercicio+secuencia | **Ejercicio + instrumento + secuencia + corredor** (el mercado queda implícito en el instrumento) | Supuesto de la IA, **confirmar** | Unificar texto, DER y notas |
| 7 | Claves primarias compuestas del DER | `calificacion_factor` y `calificacion_monto` con PK compuesta | PK numérica automática + restricción única (calificación, factor). Equivalente | Decisión técnica | Anotar en el DER |
| 8 | Predominancia local (RF09) | Dato del corredor prevalece sobre el de la Bolsa | **Solo aislamiento por corredor.** No se cargan datos de la Bolsa en este prototipo | Recorte de alcance | Mejora pendiente (conclusiones) |
| 9 | Fórmula montos → factores | Fórmulas de homologación (DJ 1948) por confirmar con la contraparte | **PROVISORIA:** proporción de cada monto sobre el total | Supuesto, **declararlo en la demo** | Confirmar fórmula real |
| 10 | Catálogo de factores | Nombres por confirmar con la fuente | 29 factores numerados 8 al 36, nombre "Factor N" | Igual que el prototipo | Cargar nombres reales |
| 11 | Códigos de mercado | No definidos | 1 Acciones, 2 CFI, 3 Fondos mutuos (provisorio) | Supuesto | Confirmar con Nuam |
| 12 | Formato del CSV | PI no define columnas | Ver `docs/contratos/03_cargas_bitacora_loreto.md` y `docs/ejemplos_csv/` | Propuesta de la IA | Documentar en PI |
| 13 | Tokens | PI 4.1.1: access 15 min, refresh 8 h con rotación | Igual | PI | — |
| 14 | Versión de Django | — | Django 5.2 LTS | Decisión técnica | — |
| 15 | Panel /admin | — | Solo disponible con DEBUG=1 | Decisión técnica | — |
