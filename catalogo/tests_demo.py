import shutil
from io import StringIO
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from anuncios.models import Anuncio, FotoAnuncio
from calificaciones.models import Calificacion
from chat.models import Conversacion, Mensaje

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
        # UP-58: de los 12 publicados, la Polera queda vendida.
        self.assertEqual(Anuncio.objects.filter(estado=Anuncio.Estado.ACTIVO).count(), 11)
        self.assertEqual(Anuncio.objects.filter(estado=Anuncio.Estado.VENDIDO).count(), 1)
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

    # ---- UP-58 · Datos de demo del Sprint 3 ----

    def test_crea_conversacion_de_diego_con_ana_sobre_la_casio(self):
        """UP-58 · Criterio 1: conversación de Diego con Ana sobre la Casio, con 3 mensajes."""
        self.cargar()
        conversacion = Conversacion.objects.get()
        self.assertEqual(conversacion.anuncio.titulo, "Calculadora Casio fx-991LA CW")
        self.assertEqual(conversacion.comprador.email, "demo2@upb.edu")
        self.assertEqual(conversacion.vendedor.email, "demo1@upb.edu")
        mensajes = list(conversacion.mensajes.all())
        self.assertEqual(len(mensajes), 3)
        self.assertEqual([m.autor.email for m in mensajes],
                         ["demo2@upb.edu", "demo1@upb.edu", "demo2@upb.edu"])
        self.assertTrue(all(m.texto for m in mensajes))
        # Horas escalonadas y la conversación ordenada por su último mensaje.
        self.assertTrue(mensajes[0].enviado_en < mensajes[1].enviado_en < mensajes[2].enviado_en)
        self.assertEqual(conversacion.actualizado_en, mensajes[-1].enviado_en)

    def test_crea_la_venta_de_la_polera_a_valeria_con_calificacion(self):
        """UP-58 · Criterio 2: la Polera de Ana vendida a Valeria, con 4 estrellas y comentario."""
        self.cargar()
        polera = Anuncio.objects.get(titulo="Polera oficial UPB talla M")
        self.assertEqual(polera.vendedor.email, "demo1@upb.edu")
        self.assertEqual(polera.estado, Anuncio.Estado.VENDIDO)
        self.assertEqual(polera.comprador.email, "demo3@upb.edu")
        self.assertIsNotNone(polera.vendido_en)
        calificacion = polera.calificacion
        self.assertEqual(calificacion.estrellas, 4)
        self.assertEqual(calificacion.comprador.email, "demo3@upb.edu")
        self.assertEqual(calificacion.vendedor.email, "demo1@upb.edu")
        self.assertTrue(calificacion.comentario)
        self.assertGreater(calificacion.creado_en, polera.vendido_en)

    def test_la_casio_queda_activa_para_la_demo_en_vivo(self):
        """UP-58 · Criterio 3: la Casio sigue activa, sin comprador ni calificación."""
        self.cargar()
        casio = Anuncio.objects.get(titulo="Calculadora Casio fx-991LA CW")
        self.assertEqual(casio.estado, Anuncio.Estado.ACTIVO)
        self.assertIsNone(casio.comprador)
        self.assertIsNone(casio.vendido_en)
        self.assertFalse(Calificacion.objects.filter(anuncio=casio).exists())
        self.assertEqual(self.client.get(reverse("catalogo:detalle", args=[casio.pk])).status_code, 200)

    def test_cargar_dos_veces_no_duplica_chats_ni_ventas(self):
        """UP-58 · Criterio 4: correrlo dos veces no duplica conversaciones, mensajes ni calificaciones."""
        self.cargar()
        polera = Anuncio.objects.get(titulo="Polera oficial UPB talla M")
        vendido_en = polera.vendido_en
        self.cargar()
        self.assertEqual(Conversacion.objects.count(), 1)
        self.assertEqual(Mensaje.objects.count(), 3)
        self.assertEqual(Calificacion.objects.count(), 1)
        polera.refresh_from_db()
        self.assertEqual(polera.vendido_en, vendido_en)

    def test_borrar_elimina_chats_y_calificaciones(self):
        """UP-58 · Criterio 4: --borrar también elimina la conversación, sus mensajes y la calificación."""
        self.cargar()
        self.cargar("--borrar")
        self.assertFalse(Conversacion.objects.exists())
        self.assertFalse(Mensaje.objects.exists())
        self.assertFalse(Calificacion.objects.exists())

    def test_usuarios_demo_son_estudiantes_verificados_y_pueden_publicar(self):
        """UP-58 · Los usuarios demo quedan verificados (UP-53) y abren Publicar sin el aviso."""
        self.cargar()
        demos = Usuario.objects.filter(email__startswith="demo")
        self.assertTrue(all(u.es_estudiante_verificado for u in demos))
        self.assertEqual(len({u.codigo_upb for u in demos}), 3)
        self.client.login(username="demo1@upb.edu", password="Demo12345")
        respuesta = self.client.get(reverse("anuncios:publicar"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, "Verifica que eres estudiante", status_code=200)
