# Reglas del equipo — Evaluación Sumativa 3 (entrega: lunes 9 de noviembre)

## Roles
| Integrante | Módulo | Contrato |
|---|---|---|
| Jorge | 1. Seguridad y acceso | `docs/contratos/01_seguridad_jorge.md` |
| Benjamín | 2. Calificaciones y motor de cálculo | `docs/contratos/02_calificaciones_benjamin.md` |
| Loreto | 3. Cargas CSV y bitácora | `docs/contratos/03_cargas_bitacora_loreto.md` |
| Luis | Scrum Master: tablero, revisión de Pull Requests, integración, ensayo de la demo | — |

## Git, paso a paso
1. Nadie sube directo a `main`. Cada persona trabaja en su rama: `feature/seguridad-jorge`, `feature/calificaciones-benjamin`, `feature/cargas-loreto`.
2. Commits pequeños y con el número del ítem de Azure DevOps: `AB#123 Agrega bloqueo por intentos fallidos`.
3. Para integrar: abrir un Pull Request hacia `main` con la plantilla de abajo. Lo aprueba el Scrum Master.
4. Nunca subir `.env`, claves ni datos reales. Se revisa con `git status` antes de cada commit.
5. Los modelos y las migraciones (`models.py`, `migrations/`) los toca solo el Scrum Master. Si necesitas un campo nuevo, pídelo con una nota en tu Pull Request.

## Plantilla de Pull Request
```
## Qué cambia
## Requisito del contrato que cumple (punto N)
## Cómo probarlo (comandos exactos)
## Pruebas que pasan (pegar la salida de pytest)
## Evidencia (captura o respuesta de la API)
## Lo que no pude resolver / dudas
```

## Qué es "terminado"
- Las pruebas de tu módulo pasan (`python -m pytest apps/<modulo> -v`) y ya no quedan `skip` de tu contrato, salvo lo que se declare como pendiente.
- Tu Pull Request está aprobado y integrado.
- Puedes explicar tu código, línea por línea, sin mirar el computador (la pauta evalúa la participación y el dominio de forma individual).

## Puntos de control
- **Sábado 12:00:** tu módulo corre localmente y la primera prueba pasa. Jorge entrega primero los permisos por rol.
- **Domingo 12:00:** todas tus pruebas pasan y el Pull Request está abierto.
- **Domingo 20:00:** todo integrado en `main`. Después solo se corrigen errores.
- **Lunes temprano:** ensayo completo de la demo.

## Uso de IA
Usa el prompt de tu carpeta `docs/prompts/`. La IA es tu tutor, no un generador: tiene que explicarte cada paso y hacerte preguntas. Si no puedes explicar un trozo de código, no se sube.
