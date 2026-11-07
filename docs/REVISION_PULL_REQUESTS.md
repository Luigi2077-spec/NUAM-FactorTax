# Checklist del Scrum Master para revisar un Pull Request

## 1. Cumple el contrato
- [ ] Cada punto del contrato que el PR dice cubrir está realmente implementado (no solo el nombre).
- [ ] No agrega endpoints, tablas ni campos que el contrato no pide.
- [ ] No modifica `models.py` ni `migrations/` (salvo que lo haya pedido el Scrum Master).
- [ ] Los casos de prueba asignados ya no están en `skip` y pasan (pegar la salida de `python -m pytest apps/<modulo> -v`).

## 2. Seguridad (lo que mira la rúbrica 3.1.3)
- [ ] Sin contraseñas, claves ni tokens escritos en el código ni en los commits.
- [ ] Los datos de entrada pasan por un serializer con campos permitidos explícitos (nada de `fields = "__all__"`).
- [ ] Consultas solo con el ORM; no hay SQL armado con texto.
- [ ] El corredor sale del usuario autenticado (`request.user.corredor`), nunca del cuerpo de la petición.
- [ ] Los errores no muestran trazas ni nombres internos; no hay `print` ni `except: pass`.
- [ ] Permisos por rol explícitos en cada vista (denegar por defecto).

## 3. ¿Entiende lo que subió? (3 preguntas por PR)
Hazlas en persona o por llamada, sin que mire el código. Elige las que correspondan:
1. "¿Qué pasa exactamente, paso a paso, cuando llega la petición X a tu endpoint?"
2. "¿Por qué lo hiciste así y no de otra forma?" (por ejemplo: ¿por qué `Decimal` y no `float`?)
3. "Si borro esta línea, ¿qué prueba falla y por qué?"
4. "¿Qué control de OWASP es este y qué ataque evita?"

## 4. Señales de código pegado sin leer
- Comentarios genéricos o en inglés, distintos al resto del proyecto.
- Nombres que no existen en el proyecto (modelos, funciones o archivos inventados).
- Imports sin usar, funciones que nadie llama, `TODO` olvidados.
- Pruebas que siempre pasan (`assert True`) o que quedaron en `skip` sin avisar.
- Todo el módulo en un solo commit enorme, sin pasos intermedios.
- No sabe explicar por qué falló algo que él mismo escribió.

## 5. Decisión
- **Aprobar:** todo lo anterior cumple.
- **Pedir cambios:** anota cada punto con archivo y línea. No arregles tú el código: devuélvelo.
- **Registrar en Azure DevOps:** mover el ítem a Done solo después de aprobar el Pull Request.
