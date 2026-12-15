"""UP-59 · Preparación del despliegue en Render, sin cambiar el desarrollo local."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

BASE_DIR = Path(settings.BASE_DIR)

# Corre en otro proceso, con las variables de Render, y devuelve lo que interesa en JSON.
SCRIPT_SERVIDOR = """
import json, django
django.setup()
from django.conf import settings
from django.test import Client
from config.wsgi import application  # gunicorn carga esto

cliente = Client()
https = {"secure": True, "HTTP_HOST": "upbuy.onrender.com"}
print(json.dumps({
    "debug": settings.DEBUG,
    "middleware_1": settings.MIDDLEWARE[1],
    "storage": settings.STORAGES["staticfiles"]["BACKEND"],
    "allowed_hosts": settings.ALLOWED_HOSTS,
    "csrf": settings.CSRF_TRUSTED_ORIGINS,
    "ssl_redirect": settings.SECURE_SSL_REDIRECT,
    "cookies_seguras": settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE,
    "proxy": list(settings.SECURE_PROXY_SSL_HEADER),
    "conn_max_age": settings.DATABASES["default"]["CONN_MAX_AGE"],
    "foto_anuncio": cliente.get("/media/anuncios/2026/12/prueba.jpg", **https).status_code,
    "archivo_chat": cliente.get("/media/chat/2026/12/prueba.jpg", **https).status_code,
    "http_redirige": cliente.get("/cuenta/login/", HTTP_HOST="upbuy.onrender.com").status_code,
}))
"""


class DesarrolloLocalIgualTests(SimpleTestCase):
    """Sin variables nuevas, todo queda como antes de UP-59."""

    def test_modo_servidor_apagado_por_defecto(self):
        self.assertFalse(settings.PRODUCCION)
        self.assertNotIn("whitenoise.middleware.WhiteNoiseMiddleware", settings.MIDDLEWARE)
        self.assertFalse(settings.SECURE_SSL_REDIRECT)
        self.assertFalse(settings.SESSION_COOKIE_SECURE)
        self.assertEqual(
            settings.STORAGES["staticfiles"]["BACKEND"],
            "django.contrib.staticfiles.storage.StaticFilesStorage",
        )

    def test_csrf_trusted_origins_vacio_por_defecto(self):
        self.assertEqual(settings.CSRF_TRUSTED_ORIGINS, [])
        self.assertFalse(settings.SERVIR_MEDIA)


class ModoServidorTests(SimpleTestCase):
    """Con las variables que pone render.yaml, el servidor queda bien configurado."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        media = tempfile.mkdtemp()
        for carpeta in ("anuncios", "chat"):
            (Path(media) / carpeta / "2026" / "12").mkdir(parents=True)
            (Path(media) / carpeta / "2026" / "12" / "prueba.jpg").write_bytes(b"jpg")
        entorno = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "PRODUCCION": "True",
            "DEBUG": "False",
            "SECRET_KEY": "clave-solo-para-esta-prueba-" + "x" * 40,
            "RENDER_EXTERNAL_HOSTNAME": "upbuy.onrender.com",
            "SERVIR_MEDIA": "True",
            "DB_CONN_MAX_AGE": "60",
            "DATABASE_URL": "sqlite:///" + (Path(media) / "prueba.sqlite3").as_posix(),
            "MEDIA_ROOT_PRUEBA": media,
        }
        script = SCRIPT_SERVIDOR.replace(
            "django.setup()",
            "django.setup()\nimport os\nfrom django.conf import settings as s\n"
            "s.MEDIA_ROOT = os.environ['MEDIA_ROOT_PRUEBA']",
        )
        salida = subprocess.run(
            [sys.executable, "-c", script], cwd=BASE_DIR, env=entorno,
            capture_output=True, text=True, timeout=120,
        )
        if salida.returncode != 0:
            raise AssertionError(salida.stderr)
        cls.servidor = json.loads(salida.stdout.strip().splitlines()[-1])

    def test_debug_apagado(self):
        self.assertFalse(self.servidor["debug"])

    def test_whitenoise_sirve_los_estaticos(self):
        self.assertEqual(self.servidor["middleware_1"], "whitenoise.middleware.WhiteNoiseMiddleware")
        self.assertEqual(self.servidor["storage"], "whitenoise.storage.CompressedManifestStaticFilesStorage")

    def test_direccion_de_render_en_allowed_hosts_y_csrf(self):
        self.assertIn("upbuy.onrender.com", self.servidor["allowed_hosts"])
        self.assertIn("https://upbuy.onrender.com", self.servidor["csrf"])

    def test_https_y_cookies_seguras(self):
        self.assertTrue(self.servidor["ssl_redirect"])
        self.assertTrue(self.servidor["cookies_seguras"])
        self.assertEqual(self.servidor["proxy"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertEqual(self.servidor["http_redirige"], 301)

    def test_conexion_a_la_base_se_reusa(self):
        self.assertEqual(self.servidor["conn_max_age"], 60)

    def test_sirve_fotos_de_anuncios_pero_no_archivos_del_chat(self):
        self.assertEqual(self.servidor["foto_anuncio"], 200)
        self.assertEqual(self.servidor["archivo_chat"], 404)


class ArchivosDeDespliegueTests(SimpleTestCase):
    def test_requirements_tiene_gunicorn_whitenoise_y_postgres(self):
        requisitos = (BASE_DIR / "requirements.txt").read_text(encoding="utf-8")
        for paquete in ("gunicorn==", "whitenoise==", "psycopg[binary]==", "dj-database-url=="):
            self.assertIn(paquete, requisitos)

    def test_render_yaml_usa_gunicorn_postgres_y_variables_de_entorno(self):
        render = (BASE_DIR / "render.yaml").read_text(encoding="utf-8")
        self.assertIn("startCommand: gunicorn config.wsgi:application", render)
        self.assertIn("buildCommand: bash build.sh", render)
        self.assertIn("property: connectionString", render)
        self.assertIn("key: SECRET_KEY\n        generateValue: true", render)
        self.assertIn('key: DEBUG\n        value: "False"', render)
        self.assertIn('key: WEB_CONCURRENCY\n        value: "3"', render)

    def test_build_prepara_estaticos_y_migra(self):
        build = (BASE_DIR / "build.sh").read_text(encoding="utf-8")
        self.assertIn("set -o errexit", build)
        self.assertIn("collectstatic --no-input", build)
        self.assertIn("migrate --no-input", build)

    def test_readme_explica_como_publicar_y_limitaciones(self):
        readme = (BASE_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("## Publicar en Render", readme)
        self.assertIn("se duerme", readme)
        self.assertIn("fotos", readme)
