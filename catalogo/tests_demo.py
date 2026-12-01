import shutil
from io import StringIO
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from anuncios.models import Anuncio, FotoAnuncio

Usuario = get_user_model()
MEDIA_TEMPORAL = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class CargarDemoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)
        super().tearDownClass()

    def cargar(self, *args):
        call_command("cargar_demo", *args, stdout=StringIO())

    def test_es_idempotente(self):
        self.cargar()
        self.cargar()
        self.assertEqual(Usuario.objects.filter(email__startswith="demo").count(), 3)
        self.assertEqual(Anuncio.objects.filter(estado=Anuncio.Estado.ACTIVO).count(), 12)
        fotos = FotoAnuncio.objects.count()
        self.assertEqual(Anuncio.objects.filter(estado=Anuncio.Estado.EN_REVISION).count(), 3)
        moderador = Usuario.objects.get(email="moderador@upb.edu")
        self.assertTrue(moderador.is_staff)
        self.assertTrue(moderador.check_password("Demo12345"))
        self.assertTrue(12 <= fotos <= 36)
        self.assertTrue(Usuario.objects.get(email="demo1@upb.edu").check_password("Demo12345"))
        self.assertTrue(Usuario.objects.get(email="demo2@upb.edu").email_verificado)

    def test_moderador_solo_puede_ver_y_atender_denuncias(self):
        """UP-33 · En el admin, el moderador demo solo ve y atiende denuncias."""
        self.cargar()
        moderador = Usuario.objects.get(email="moderador@upb.edu")
        self.assertTrue(moderador.has_perm("denuncias.view_denuncia"))
        self.assertTrue(moderador.has_perm("denuncias.change_denuncia"))
        self.assertFalse(moderador.has_perm("denuncias.delete_denuncia"))
        self.assertFalse(moderador.has_perm("anuncios.change_anuncio"))
        self.assertFalse(moderador.is_superuser)

    def test_borrar_elimina_solo_datos_de_demo(self):
        otro = Usuario.objects.create_user(email="real@upb.edu", password="x")
        self.cargar()
        self.cargar("--borrar")
        self.assertFalse(Usuario.objects.filter(email__startswith="demo").exists())
        self.assertFalse(Usuario.objects.filter(email="moderador@upb.edu").exists())
        self.assertFalse(Anuncio.objects.exists())
        self.assertTrue(Usuario.objects.filter(pk=otro.pk).exists())
