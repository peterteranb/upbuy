# UPBuy

Marketplace web de la comunidad de la Universidad Privada Boliviana (UPB): los estudiantes,
registrados con su correo institucional `@upb.edu`, publican anuncios (comida, entradas, ropa,
libros, tecnología, etc.) y coordinan la entrega dentro del campus.

Hecho con **Django 5.2**, **Bootstrap 5.3** y **PostgreSQL** (con SQLite como respaldo en desarrollo).

- Plan del Sprint 1 (roles, contratos y reglas): [docs/sprint-1/PLAN-SPRINT-1.md](docs/sprint-1/PLAN-SPRINT-1.md)
- Jira: proyecto `UP` · GitHub: https://github.com/peterteranb/upbuy

## Requisitos

- Python **3.12 o 3.13** (al instalar, marca "Add python.exe to PATH")
- Git
- PostgreSQL **17 o 18** (opcional: sin él, el proyecto usa SQLite)

## Instalación en Windows (PowerShell)

```powershell
git clone https://github.com/peterteranb/upbuy.git C:\proyectos\upbuy
cd C:\proyectos\upbuy

# 1. Entorno virtual y dependencias
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Variables de entorno
copy .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
#    Pega la clave generada en SECRET_KEY= dentro de .env

# 3. (Opcional) PostgreSQL: crea la base "upbuy" en pgAdmin y descomenta en .env
#    DATABASE_URL=postgres://postgres:TU_CLAVE@localhost:5432/upbuy
#    Si la clave tiene símbolos, codifícalos (@ -> %40, # -> %23).

# 4. Base de datos, administrador y servidor
python manage.py migrate
python manage.py createsuperuser      # pide correo y contraseña
python manage.py runserver
```

Abre http://127.0.0.1:8000/ y http://127.0.0.1:8000/admin/.

En desarrollo los correos (por ejemplo, el de verificación) se imprimen en la consola de `runserver`.

### Cada vez que te sientas a trabajar

```powershell
cd C:\proyectos\upbuy
.venv\Scripts\activate
git checkout main
git pull origin main
pip install -r requirements.txt
python manage.py migrate
git checkout TU-RAMA
git merge main
```

## Reglas del equipo (resumen)

Detalle completo en la sección 4 del [plan del sprint](docs/sprint-1/PLAN-SPRINT-1.md).

- **Ramas:** siempre desde `main` actualizado, con la clave de Jira: `UP-19-modelos`.
- **Commits:** empiezan con la clave de Jira: `UP-19 Agrega modelo Anuncio`.
- **Nadie hace push a `main`.** Todo entra por Pull Request con 1 aprobación.
  Título del PR: `UP-19 Modelos de anuncios y categorías`; en la descripción, qué hace, cómo probarlo y una captura si es visual.
- **Antes de abrir un PR** deben pasar:
  ```powershell
  python manage.py check
  python manage.py makemigrations --check --dry-run
  python manage.py test
  ```
- **Migraciones:** solo el dueño de una app crea migraciones de esa app; nunca se edita una migración que ya está en `main`.
- **Cada archivo tiene dueño** (tabla 4.1 del plan): no edites archivos ajenos; pide el cambio a su dueño.
- **Nunca se suben** `.env`, `db.sqlite3`, `media/`, `.venv/` ni `.idea/`.
- **Nadie hace `pip freeze > requirements.txt`.** Si necesitas un paquete, pídeselo a Uriel.
- **No uses "Reformat code" de PyCharm** sobre archivos ajenos.

## Estructura

| Carpeta | Contenido |
|---|---|
| `config/` | settings, URLs principales y pruebas del contrato de URLs |
| `usuarios/` | usuario propio (login con correo), registro y verificación |
| `anuncios/` | categorías, anuncios y fotos; publicar anuncio |
| `catalogo/` | lista de anuncios y detalle |
| `templates/` | `base.html`, parciales y plantillas por app |
| `static/` | CSS e imágenes propias |

## Publicar en Render

UPBuy está preparado para publicarse en [Render](https://render.com) con el archivo `render.yaml`
(UP-59). En la PC nada cambia: todo lo del servidor se activa solo con la variable `PRODUCCION=True`.

| Archivo | Para qué sirve |
|---|---|
| `render.yaml` | Crea la base PostgreSQL `upbuy-db` y el servicio web `upbuy`, los dos en el plan gratis |
| `build.sh` | Lo corre Render en cada despliegue: instala dependencias, `collectstatic`, `migrate` y los datos de demo |
| `requirements.txt` | Suma `gunicorn` (servidor web) y `whitenoise` (archivos estáticos) |

### Cómo publicar

1. Fusiona en `main` lo que quieras mostrar.
2. En Render: **New → Blueprint**, conecta el repositorio de GitHub y elige la rama `main`.
3. Render lee `render.yaml`, crea la base y el servicio y hace el primer despliegue (unos minutos).
4. Crea el administrador desde **Shell** del servicio en Render: `python manage.py createsuperuser`.
5. Abre la dirección `https://<nombre>.onrender.com` y entra con las cuentas de demo (clave `Demo12345`).

Cada push a `main` vuelve a desplegar solo.

### Variables de entorno

| Variable | Valor en Render | En la PC (`.env`) |
|---|---|---|
| `PRODUCCION` | `True`: WhiteNoise, HTTPS obligatorio y cookies seguras | no se pone (`False`) |
| `DEBUG` | `False` | `True` |
| `SECRET_KEY` | la genera Render | la tuya |
| `DATABASE_URL` | la de `upbuy-db`, la pone Render | opcional (sin ella, SQLite) |
| `ALLOWED_HOSTS` | no hace falta: se suma solo `RENDER_EXTERNAL_HOSTNAME` | `127.0.0.1,localhost` |
| `CSRF_TRUSTED_ORIGINS` | no hace falta: se suma solo `https://<dirección de Render>` | no se pone |
| `SERVIR_MEDIA` | `True`: sirve las fotos de anuncios y perfiles, **nunca** los archivos del chat | no se pone (con `DEBUG=True` ya se sirven) |
| `DB_CONN_MAX_AGE` | `60` (segundos que se reusa la conexión) | no se pone (`0`) |
| `WEB_CONCURRENCY` | `3` procesos de gunicorn | — |
| `CARGAR_DEMO` | `1`: borra y vuelve a crear los datos de demo en cada despliegue | — |
| `EMAIL_*` | opcionales, para enviar correos reales (ver `.env.example`) | opcionales |

Para usar otro dominio, agrégalo en `ALLOWED_HOSTS` y en `CSRF_TRUSTED_ORIGINS` (con `https://`).

### Limitaciones del plan gratis

- **El servicio se duerme** tras unos 15 minutos sin visitas; la primera visita después tarda cerca
  de un minuto en despertarlo. Antes de presentar, ábrelo unos minutos antes.
- **Las fotos subidas pueden borrarse:** el disco del servidor no es permanente y se borra al volver
  a publicar y al despertar. Las fotos de demo se crean en `build.sh` y se recrean en cada despliegue;
  las que suba alguien (anuncios, perfiles o chat) pueden desaparecer. Para la presentación, usa los
  anuncios de demo.
- `CARGAR_DEMO=1` borra y recrea los datos de demo en cada despliegue: lo que se haga con las cuentas
  de demo se pierde. Para conservarlo, cambia la variable a `0`.
- La base PostgreSQL gratis de Render vence a los 30 días.
- Sin las variables `EMAIL_*`, el correo de verificación solo aparece en los logs de Render:
  en la presentación conviene usar las cuentas de demo.
- `gunicorn` no funciona en Windows: en la PC se sigue usando `python manage.py runserver`.
