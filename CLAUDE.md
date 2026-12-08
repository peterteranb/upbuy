# UPBuy · Contexto para Claude Code

## Qué es
Marketplace web de la Universidad Privada Boliviana (UPB, Santa Cruz). Solo los estudiantes con
correo `@upb.edu` publican anuncios (comida, entradas, ropa, libros, tecnología, servicios) y
coordinan la entrega en persona dentro del campus. Proyecto de la materia Certificación I, con Scrum.

- Repo: https://github.com/peterteranb/upbuy (rama principal `main`)
- Jira: https://urieltb2402.atlassian.net · proyecto `UP` · tablero 2 · Sprint 3 = sprint id 5 (activo)
- Planes: `docs/sprint-1/`, `docs/sprint-2/` y `docs/sprint-3/PLAN-SPRINT-3.md`

## Equipo
| Persona | Rol |
| --- | --- |
| Raúl Vaca | Product Owner. En el Sprint 3 revisa los PR, prueba los criterios y prepara los datos de demo |
| Uriel Terán | Scrum Master y desarrollador (fundación y chat) |
| Santiago Arauz | Desarrollador (Mis conversaciones, fotos y videos en el chat) |
| Gonzalo Cárdenas | Desarrollador (vendido, calificar, reseñas) |

## Cómo trabajar con el equipo
- Explica en español y en simple qué haces y por qué.
- **Si tienes dudas, pregunta. No asumas nada** (reglas de negocio, textos, nombres).
- Usa Windows con PowerShell y un entorno `.venv`. Da los comandos en PowerShell.
- **Mensajes de commit sin acentos ni eñes**, en el formato `UP-N Descripcion corta`.
- **Nunca hagas push a `main` ni fusiones PR.** Cada PR lo revisa otro integrante.
- No cambies modelos de otras apps sin avisar: una migración nueva afecta a todo el equipo.

## Stack y comandos
- Django 5.2 · Python 3.12/3.13 · Bootstrap 5.3 por CDN · Pillow · python-decouple (`.env`)
- PostgreSQL opcional; sin `DATABASE_URL` se usa SQLite (`db.sqlite3`, ignorado por git)
- Apps: `usuarios`, `anuncios`, `catalogo`, `moderacion`, `denuncias`, `chat`, `calificaciones`; plantillas en `templates/`

```powershell
.venv\Scripts\activate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test            # con la fundación del Sprint 3: 186 pruebas, todas OK
python manage.py cargar_demo     # 3 usuarios demo, el moderador y 15 anuncios
python manage.py runserver
```

Cuentas demo (clave `Demo12345`): `demo1@upb.edu` (Ana Quiroga), `demo2@upb.edu`, `demo3@upb.edu`
y `moderador@upb.edu` (staff). Con UP-33 (PR #28), `cargar_demo` le da en el admin solo los permisos
para ver y atender denuncias; hasta que ese PR esté en `main`, no tiene permisos de modelo.

## Reglas de negocio que ya están en el código
- Registro solo con `@upb.edu` («Usa tu correo institucional (@upb.edu).»); la contraseña tiene al menos 8 caracteres; hay que verificar el correo para publicar.
- Anuncio: precio obligatorio y mayor a Bs 0 (también un CheckConstraint); de 1 a 5 fotos de 5 MB como máximo.
- Estados de `Anuncio.Estado`: `revision` (En revisión, por defecto), `activo`, `rechazado`, `vendido`. Campos de moderación: `motivo_rechazo`, `revisado_por`, `revisado_en`.
- `EstadoProducto`: nuevo, como_nuevo, usado. `PuntoEntrega`: campus, entrada, biblioteca, convenir.
- El catálogo y el detalle muestran solo anuncios activos; cualquier otro estado responde 404. Paginación de 12.
- UPBuy no procesa pagos (la pasarela es Won't). No se venden tareas, trabajos ni tutorías.

## Definición de Terminado (DoD)
Una historia está terminada cuando:
1. Cumple todos sus criterios de aceptación de Jira.
2. Está en `main` por un PR revisado por otro integrante.
3. Tiene pruebas automáticas (una o más por criterio) y pasa toda la suite.
4. Se ve bien en un celular de 360 px, sin scroll horizontal.
5. Está en «Finalizada» en Jira.

Flujo: una rama por historia, `UP-N-descripcion` → código y pruebas → `check` y `test` → probar a mano en 360 px → commit → push → PR.

## Estado del proyecto (7/12/2026)
- **Sprint 1** (9 – 20 nov) y **Sprint 2** (23 nov – 4 dic): cerrados, todas sus historias en main (48 h).
- **Sprint 3** (7 – 17 dic): activo. Objetivo: «Comprador y vendedor chatean con fotos y videos, cierran la venta y se califican.» Plan, reparto, rutas y decisiones técnicas en `docs/sprint-3/PLAN-SPRINT-3.md`.
- Entrega final: viernes 18/12.

Vistas provisionales (`pendiente.html`) que quedan en main hasta que se fusione su PR:
- `chat/views.py` → `lista` (UP-36), `iniciar`, `conversacion`, `mensajes` (UP-35)
- `anuncios/views.py` → `marcar_vendido` (UP-21)
- `calificaciones/views.py` → `calificar` (UP-38)
- `templates/calificaciones/_resumen_vendedor.html` es solo un comentario (UP-39)
