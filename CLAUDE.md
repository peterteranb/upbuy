# UPBuy · Contexto para Claude Code

## Qué es
Marketplace web de la Universidad Privada Boliviana (UPB, Santa Cruz). Solo los estudiantes con
correo `@upb.edu` publican anuncios (comida, entradas, ropa, libros, tecnología, servicios) y
coordinan la entrega en persona dentro del campus. Proyecto de la materia Certificación I, con Scrum.

- Repo: https://github.com/peterteranb/upbuy (rama principal `main`)
- Jira: https://urieltb2402.atlassian.net · proyecto `UP` · tablero 2 · Sprint 2 = sprint id 4
- Planes: `docs/sprint-1/PLAN-SPRINT-1.md` y `docs/sprint-2/PLAN-SPRINT-2.md`

## Equipo
| Persona | Rol |
| --- | --- |
| Raúl Vaca (quien te habla) | Product Owner y desarrollador. Desde el 1/12 tiene asignadas todas las historias pendientes del Sprint 2 |
| Uriel Terán | Scrum Master. Cierra los sprints en Jira |
| Santiago Arauz | Desarrollador (perfil, tarjeta del vendedor) |
| Gonzalo Cárdenas | Desarrollador (modelos, Mis anuncios) |

## Cómo trabajar con Raúl
- Está aprendiendo desarrollo web: explica en español y en simple qué haces y por qué.
- **Si tienes dudas, pregunta. No asumas nada** (reglas de negocio, textos, nombres).
- Usa Windows con PowerShell y un entorno `.venv`. Da los comandos en PowerShell.
- **Mensajes de commit sin acentos ni eñes**, en el formato `UP-N Descripcion corta`.
- **Nunca hagas push a `main` ni fusiones PR.** Cada PR lo revisa otro integrante.
- No cambies modelos de otras apps sin avisar: una migración nueva afecta a todo el equipo.

## Stack y comandos
- Django 5.2 · Python 3.12/3.13 · Bootstrap 5.3 por CDN · Pillow · python-decouple (`.env`)
- PostgreSQL opcional; sin `DATABASE_URL` se usa SQLite (`db.sqlite3`, ignorado por git)
- Apps: `usuarios`, `anuncios`, `catalogo`, `moderacion`, `denuncias`; plantillas en `templates/`

```powershell
.venv\Scripts\activate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test            # en main hoy: 75 pruebas, todas OK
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

## Estado del Sprint 2 (al 1/12/2026)
Termina el **jueves 4/12 a las 12:00 (hora de La Paz)**. Objetivo: «Los anuncios pasan por moderación
antes de publicarse, se encuentran con búsqueda y filtros, y el vendedor gestiona sus anuncios y su perfil.»
Hay 5 de 24 puntos terminados; los otros 19 tienen el código listo y su PR abierto, esperando revisión.
Estimación del equipo: 1 punto ≈ 1 hora.

| Jira | Historia | Pts | Estado |
| --- | --- | --- | --- |
| UP-48 | Fundación del Sprint 2 | — | Finalizada |
| UP-30 | HU-17 Estado de mis anuncios | 2 | Finalizada (PR #23) |
| UP-17 | HU-04 Completar mi perfil | 3 | Finalizada (PR #24) |
| UP-29 | HU-16 Moderar anuncios | 5 | En curso: PR #25 abierto (rama `UP-29-moderacion`), falta revisión |
| UP-26 | HU-13 Buscar por palabra clave | 3 | En curso: PR #26 abierto (rama `UP-26-busqueda`), falta revisión |
| UP-27 | HU-14 Filtros del catálogo | 5 | En curso: PR #29 abierto (rama `UP-27-filtros`, creada desde `UP-26-busqueda`); depende de #26 |
| UP-20 | HU-07 Editar o eliminar mis anuncios | 3 | En curso: PR #27 abierto (rama `UP-20-editar-eliminar`), falta revisión |
| UP-33 | HU-20 Denunciar un anuncio o a un usuario | 3 | En curso: PR #28 abierto (rama `UP-33-denuncias`); trae la migración `denuncias/0001` |

Lo que sigue provisional en `main`, mostrando `pendiente.html` o «en construcción», hasta que se fusione su PR:
- `anuncios/views.py` → `editar` y `eliminar` (UP-20, PR #27)
- `denuncias/views.py` → `crear`; `denuncias/models.py` vacío; `templates/denuncias/_boton_denunciar.html` es solo un comentario (UP-33, PR #28)
- `moderacion/views.py` (UP-29, PR #25)

Al fusionar los PR:
1. Fusionar #26 antes que #29. Después, actualizar la rama `UP-27-filtros` contra `main`, para que #29 quede solo con el commit de UP-27.
2. Cuando #28 esté en `main`, todo el equipo corre `python manage.py migrate` y `python manage.py cargar_demo`.
3. Los PR #25, #26, #27 y #28 no comparten ningún archivo (comprobado con `git diff --name-only`), así que se pueden fusionar en cualquier orden.
4. Cada historia pasa a «Finalizada» en Jira cuando su PR está en `main`.

Los comentarios «Dueño: …» o «Raúl no edita debajo de esta línea» son del reparto anterior: ahora todo lo pendiente es de Raúl.

## Criterios de aceptación pendientes (copiados de Jira)

### UP-29 · HU-16 Moderar anuncios (Must)
Código en la rama `UP-29-moderacion`, PR #25 (abierto, falta revisión).
1. La cola muestra los anuncios en revisión, del más antiguo al más nuevo, con foto, título, precio, vendedor y fecha.
2. Al revisar veo el anuncio completo y puedo aprobarlo o rechazarlo; después vuelvo a la cola con un mensaje.
3. Aprobar lo deja Activo y aparece en el catálogo; rechazar lo deja Rechazado y no aparece.
4. Rechazar exige escribir un motivo, y se guarda quién revisó y cuándo.
5. Solo un administrador (staff) entra a la moderación.
6. Rechazar sin motivo muestra un error; un anuncio ya revisado responde 404; si la cola está vacía veo «No hay anuncios pendientes».
7. Se usa bien en un celular de 360 px.

### UP-26 · HU-13 Buscar por palabra clave (Must)
Va en `catalogo/views.py` → `lista` y `templates/catalogo/lista.html`.
1. Una barra de búsqueda arriba del catálogo busca en el título y en la descripción (parámetro `q`).
2. La búsqueda no distingue mayúsculas de minúsculas.
3. Se combina con la categoría elegida, y la paginación conserva la búsqueda.
4. Solo busca entre los anuncios activos.
5. Sin resultados veo «No encontramos anuncios para «<texto>»», con un enlace para limpiar la búsqueda.
6. La barra se usa bien en un celular de 360 px.

### UP-27 · HU-14 Filtros del catálogo (Must)
Va en la misma vista que UP-26: hazla después de UP-26, en su propia rama.
1. Filtros opcionales: categoría, precio mínimo, precio máximo, estado del producto y punto de entrega.
2. Los filtros se combinan entre sí y con la búsqueda.
3. Los filtros activos se ven como etiquetas con una «×» que quita solo ese filtro, y hay un botón «Limpiar todo».
4. La paginación conserva todos los filtros.
5. Si el precio mínimo es mayor que el máximo, veo un error y el rango no se aplica.
6. En el celular (360 px) los filtros van en un panel desplegable; en escritorio quedan a la vista.

### UP-20 · HU-07 Editar o eliminar mis anuncios (Must)
Reutiliza `AnuncioForm` (`anuncios/forms.py`). Hoy exige fotos, así que al editar hay que volverlas opcionales.
1. Edito el anuncio con el mismo formulario de publicar, ya precargado.
2. Al editar, las fotos son opcionales: si subo nuevas (1 a 5), reemplazan a las anteriores; si no subo nada, se conservan.
3. Al guardar, el anuncio vuelve a «En revisión», se borra el motivo de rechazo y veo «Cambios guardados. Tu anuncio volvió a revisión.»
4. Solo el dueño puede editar o eliminar; para cualquier otro usuario la página responde 404.
5. Un anuncio vendido no se puede editar.
6. Eliminar pide confirmación y borra el anuncio y los archivos de sus fotos.
7. Eliminar solo funciona por POST; abrir el enlace directamente no borra nada.
8. Se usa bien en un celular de 360 px.

### UP-33 · HU-20 Denunciar un anuncio o a un usuario (Should)
Necesita un modelo nuevo en `denuncias` con su migración, y registrarlo en el admin.
1. Desde el detalle, «Denunciar» abre un formulario: qué denuncio (este anuncio o al vendedor), el motivo de una lista y un detalle opcional.
2. Los motivos son: producto o servicio prohibido (tareas, trabajos, tutorías), posible estafa, contenido inapropiado, precio engañoso y otro.
3. No puedo denunciar mi propio anuncio, y solo puedo denunciar una vez cada anuncio; si repito, veo un aviso.
4. Al enviar vuelvo al detalle con «Gracias, el administrador revisará tu denuncia.»
5. El administrador ve la denuncia en la administración y puede marcarla como atendida.
6. El enlace «Denunciar» solo aparece con sesión y si no soy el vendedor; sin sesión voy al inicio de sesión.
7. Sin elegir un motivo, la denuncia no se envía y el campo se marca con un error.

## Cerrar el Sprint 2
1. Orden: UP-29 (PR) → UP-26 → UP-27 → UP-20 → UP-33. Moderación va primero porque, sin ella, ningún anuncio nuevo llega al catálogo.
2. Al terminar cada historia: rama propia, pruebas, `check`, revisión a mano en 360 px, commit, push y PR. En Jira, pásala a «En curso» al empezar y a «Finalizada» cuando su PR esté fusionado.
3. Si tienes el conector de Atlassian, mueve las historias tú. Si no, dile a Raúl exactamente qué cambiar en Jira.
4. Cuando las 7 historias estén en «Finalizada», Uriel cierra el Sprint 2 en Jira y el equipo hace la Review y la Retrospectiva.
5. Si el 4/12 a las 12:00 queda alguna historia sin terminar, no la marques como hecha: al cerrar el sprint vuelve al backlog.
