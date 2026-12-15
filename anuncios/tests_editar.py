import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Anuncio, Categoria, FotoAnuncio
from .tests import imagen_png


class EditarEliminarTests(TestCase):
    """UP-20 · Editar o eliminar mis anuncios."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.dueno = Usuario.objects.create_user(
            email="dueno@example.com", password="clave-segura-123", email_verificado=True,
            verificacion="aprobada",  # UP-53: solo estudiantes verificados publican
        )
        cls.otro = Usuario.objects.create_user(
            email="otro@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.moderador = Usuario.objects.create_user(
            email="moderador@example.com", password="clave-segura-123", is_staff=True
        )
        cls.libros = Categoria.objects.get(nombre="Libros")
        cls.tecno = Categoria.objects.get(nombre="Tecnología")

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        self.client.force_login(self.dueno)

    def crear_anuncio(self, estado=Anuncio.Estado.ACTIVO, fotos=2, **kwargs):
        datos = {
            "vendedor": self.dueno,
            "categoria": self.libros,
            "titulo": "Libro de cálculo",
            "descripcion": "Stewart, 7.ª edición",
            "estado_producto": Anuncio.EstadoProducto.USADO,
            "precio": Decimal("50.00"),
            "punto_entrega": Anuncio.PuntoEntrega.BIBLIOTECA,
            "estado": estado,
        }
        datos.update(kwargs)
        anuncio = Anuncio.objects.create(**datos)
        for i in range(fotos):
            FotoAnuncio.objects.create(anuncio=anuncio, imagen=imagen_png(f"vieja{i}.png"), orden=i)
        return anuncio

    def datos_edicion(self, fotos=0, **kwargs):
        datos = {
            "titulo": "Libro de cálculo II",
            "descripcion": "Stewart, 8.ª edición",
            "categoria": self.tecno.pk,
            "precio": "80.00",
            "estado_producto": Anuncio.EstadoProducto.COMO_NUEVO,
            "punto_entrega": Anuncio.PuntoEntrega.CAMPUS,
            "horario_entrega": "",
        }
        if fotos:
            datos["fotos"] = [imagen_png(f"nueva{i}.png") for i in range(fotos)]
        datos.update(kwargs)
        return datos

    def url_editar(self, anuncio):
        return reverse("anuncios:editar", args=[anuncio.pk])

    def url_eliminar(self, anuncio):
        return reverse("anuncios:eliminar", args=[anuncio.pk])

    def existe(self, nombre):
        return FotoAnuncio._meta.get_field("imagen").storage.exists(nombre)

    # --- Criterio 1: mismo formulario de publicar, precargado ---

    def test_editar_muestra_el_formulario_precargado(self):
        anuncio = self.crear_anuncio()
        respuesta = self.client.get(self.url_editar(anuncio))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "anuncios/publicar.html")
        self.assertEqual(respuesta.context["form"].instance, anuncio)
        self.assertContains(respuesta, 'value="Libro de cálculo"')
        self.assertContains(respuesta, "Stewart, 7.ª edición")
        self.assertContains(respuesta, "<h1 class=\"h3 mb-3\">Editar anuncio</h1>", html=True)
        self.assertContains(respuesta, "Guardar cambios")
        self.assertContains(respuesta, "Fotos actuales")

    def test_editar_sin_sesion_va_al_inicio_de_sesion(self):
        anuncio = self.crear_anuncio()
        self.client.logout()
        respuesta = self.client.get(self.url_editar(anuncio))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)

    # --- Criterio 2: fotos opcionales; las nuevas reemplazan, sin fotos se conservan ---

    def test_sin_fotos_nuevas_se_conservan_las_anteriores(self):
        anuncio = self.crear_anuncio(fotos=2)
        antes = list(anuncio.fotos.values_list("imagen", flat=True))

        self.client.post(self.url_editar(anuncio), self.datos_edicion())

        self.assertEqual(list(anuncio.fotos.values_list("imagen", flat=True)), antes)
        self.assertTrue(all(self.existe(nombre) for nombre in antes))

    def test_fotos_nuevas_reemplazan_y_borran_los_archivos_viejos(self):
        anuncio = self.crear_anuncio(fotos=2)
        viejas = list(anuncio.fotos.values_list("imagen", flat=True))

        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url_editar(anuncio), self.datos_edicion(fotos=3))

        nuevas = list(anuncio.fotos.values_list("imagen", flat=True))
        self.assertEqual(len(nuevas), 3)
        self.assertTrue(all("nueva" in nombre for nombre in nuevas))
        self.assertTrue(all(self.existe(nombre) for nombre in nuevas))
        self.assertFalse(any(self.existe(nombre) for nombre in viejas))

    def test_mas_de_cinco_fotos_al_editar_da_error_y_no_cambia_nada(self):
        anuncio = self.crear_anuncio(fotos=2)
        respuesta = self.client.post(self.url_editar(anuncio), self.datos_edicion(fotos=6))
        self.assertContains(respuesta, "Sube entre 1 y 5 fotos.")
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.titulo, "Libro de cálculo")
        self.assertEqual(anuncio.fotos.count(), 2)

    def test_publicar_sigue_exigiendo_fotos(self):
        datos = self.datos_edicion()
        respuesta = self.client.post(reverse("anuncios:publicar"), datos)
        self.assertContains(respuesta, "Sube entre 1 y 5 fotos.")

    # --- Criterio 3: al guardar vuelve a revisión, sin motivo, con mensaje ---

    def test_guardar_vuelve_a_revision_borra_el_motivo_y_muestra_mensaje(self):
        anuncio = self.crear_anuncio(
            estado=Anuncio.Estado.RECHAZADO,
            motivo_rechazo="La foto no muestra el producto.",
            revisado_por=self.moderador,
            revisado_en=timezone.now(),
        )

        respuesta = self.client.post(self.url_editar(anuncio), self.datos_edicion(), follow=True)

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.titulo, "Libro de cálculo II")
        self.assertEqual(anuncio.categoria, self.tecno)
        self.assertEqual(anuncio.precio, Decimal("80.00"))
        self.assertEqual(anuncio.estado, Anuncio.Estado.EN_REVISION)
        self.assertEqual(anuncio.motivo_rechazo, "")
        self.assertIsNone(anuncio.revisado_por)
        self.assertIsNone(anuncio.revisado_en)
        self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, "Cambios guardados. Tu anuncio volvió a revisión.")

    def test_editar_un_activo_lo_saca_del_catalogo_hasta_que_lo_aprueben(self):
        anuncio = self.crear_anuncio(estado=Anuncio.Estado.ACTIVO)
        self.client.post(self.url_editar(anuncio), self.datos_edicion())
        catalogo = self.client.get(reverse("catalogo:lista"))
        self.assertNotIn(anuncio, catalogo.context["page_obj"])

    # --- Criterio 4: solo el dueño; para otros, 404 ---

    def test_otro_usuario_recibe_404_al_editar_y_no_cambia_nada(self):
        anuncio = self.crear_anuncio()
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url_editar(anuncio)).status_code, 404)
        self.assertEqual(
            self.client.post(self.url_editar(anuncio), self.datos_edicion()).status_code, 404
        )
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.titulo, "Libro de cálculo")

    def test_otro_usuario_recibe_404_al_eliminar_y_no_borra_nada(self):
        anuncio = self.crear_anuncio()
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url_eliminar(anuncio)).status_code, 404)
        self.assertEqual(self.client.post(self.url_eliminar(anuncio)).status_code, 404)
        self.assertTrue(Anuncio.objects.filter(pk=anuncio.pk).exists())

    # --- Criterio 5: un vendido no se edita ---

    def test_vendido_no_se_puede_editar(self):
        anuncio = self.crear_anuncio(estado=Anuncio.Estado.VENDIDO)

        respuesta = self.client.get(self.url_editar(anuncio), follow=True)
        self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, "Un anuncio vendido no se puede editar.")

        self.client.post(self.url_editar(anuncio), self.datos_edicion())
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.titulo, "Libro de cálculo")
        self.assertEqual(anuncio.estado, Anuncio.Estado.VENDIDO)

    def test_mis_anuncios_no_muestra_editar_en_un_vendido(self):
        anuncio = self.crear_anuncio(estado=Anuncio.Estado.VENDIDO)
        respuesta = self.client.get(reverse("anuncios:mis_anuncios"))
        self.assertNotContains(respuesta, self.url_editar(anuncio))

    # --- Criterio 6: eliminar pide confirmación y borra anuncio y archivos ---

    def test_eliminar_muestra_la_confirmacion(self):
        anuncio = self.crear_anuncio()
        respuesta = self.client.get(self.url_eliminar(anuncio))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "¿Eliminar «Libro de cálculo»?")
        self.assertContains(respuesta, "Esta acción no se puede deshacer.")
        self.assertContains(respuesta, "Sí, eliminar")
        self.assertContains(respuesta, f'action="{self.url_eliminar(anuncio)}"')

    def test_mis_anuncios_enlaza_a_la_confirmacion(self):
        anuncio = self.crear_anuncio()
        respuesta = self.client.get(reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, f'href="{self.url_eliminar(anuncio)}"')

    def test_eliminar_borra_el_anuncio_sus_fotos_y_los_archivos(self):
        anuncio = self.crear_anuncio(fotos=2)
        archivos = list(anuncio.fotos.values_list("imagen", flat=True))

        with self.captureOnCommitCallbacks(execute=True):
            respuesta = self.client.post(self.url_eliminar(anuncio), follow=True)

        self.assertFalse(Anuncio.objects.filter(pk=anuncio.pk).exists())
        self.assertFalse(FotoAnuncio.objects.filter(anuncio_id=anuncio.pk).exists())
        self.assertFalse(any(self.existe(nombre) for nombre in archivos))
        self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, "Anuncio eliminado.")

    # --- Criterio 7: solo por POST; abrir el enlace no borra nada ---

    def test_abrir_el_enlace_de_eliminar_no_borra_nada(self):
        anuncio = self.crear_anuncio(fotos=1)
        archivos = list(anuncio.fotos.values_list("imagen", flat=True))

        with self.captureOnCommitCallbacks(execute=True):
            self.client.get(self.url_eliminar(anuncio))

        self.assertTrue(Anuncio.objects.filter(pk=anuncio.pk).exists())
        self.assertTrue(all(self.existe(nombre) for nombre in archivos))

    def test_eliminar_sin_sesion_va_al_inicio_de_sesion_y_no_borra(self):
        anuncio = self.crear_anuncio()
        self.client.logout()
        respuesta = self.client.post(self.url_eliminar(anuncio))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)
        self.assertTrue(Anuncio.objects.filter(pk=anuncio.pk).exists())
