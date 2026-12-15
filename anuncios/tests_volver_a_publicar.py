import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from calificaciones.models import Calificacion

from .models import Anuncio, Categoria, FotoAnuncio
from .tests import imagen_png


class VolverAPublicarTests(TestCase):
    """UP-55 · Volver a publicar un anuncio vendido."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.dueno = Usuario.objects.create_user(
            email="dueno@example.com", password="clave-segura-123",
            email_verificado=True, verificacion="aprobada",
        )
        cls.comprador = Usuario.objects.create_user(
            email="comprador@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.otro = Usuario.objects.create_user(
            email="otro@example.com", password="clave-segura-123",
            email_verificado=True, verificacion="aprobada",
        )
        cls.comida = Categoria.objects.get(nombre="Comida")

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        self.client.force_login(self.dueno)

    def crear_anuncio(self, estado=Anuncio.Estado.VENDIDO, fotos=2, **kwargs):
        datos = {
            "vendedor": self.dueno,
            "categoria": self.comida,
            "titulo": "Brownies caseros",
            "descripcion": "Caja de 6, con nueces",
            "estado_producto": Anuncio.EstadoProducto.NUEVO,
            "precio": Decimal("35.00"),
            "punto_entrega": Anuncio.PuntoEntrega.BIBLIOTECA,
            "horario_entrega": "Lunes a viernes, 12:00 a 14:00",
            "estado": estado,
        }
        if estado == Anuncio.Estado.VENDIDO:
            datos["comprador"] = self.comprador
        datos.update(kwargs)
        anuncio = Anuncio.objects.create(**datos)
        for i in range(fotos):
            FotoAnuncio.objects.create(anuncio=anuncio, imagen=imagen_png(f"foto{i}.png"), orden=i)
        return anuncio

    def url(self, anuncio):
        return reverse("anuncios:volver_a_publicar", args=[anuncio.pk])

    def existe(self, nombre):
        return FotoAnuncio._meta.get_field("imagen").storage.exists(nombre)

    def copia_de(self, original):
        return Anuncio.objects.exclude(pk=original.pk).get()

    # --- Criterio 1: cada anuncio vendido tiene el botón ---

    def test_mis_anuncios_muestra_el_boton_solo_en_vendidos(self):
        vendido = self.crear_anuncio()
        activo = self.crear_anuncio(estado=Anuncio.Estado.ACTIVO)

        respuesta = self.client.get(reverse("anuncios:mis_anuncios"))

        self.assertContains(respuesta, f'action="{self.url(vendido)}"')
        self.assertContains(respuesta, "Volver a publicar")
        self.assertNotContains(respuesta, self.url(activo))

    # --- Criterio 2: copia con los mismos datos y fotos, en revisión ---

    def test_crea_una_copia_con_los_mismos_datos_en_revision(self):
        original = self.crear_anuncio()

        self.client.post(self.url(original))

        copia = self.copia_de(original)
        for campo in ("titulo", "descripcion", "categoria", "estado_producto", "precio",
                      "punto_entrega", "horario_entrega", "vendedor"):
            with self.subTest(campo=campo):
                self.assertEqual(getattr(copia, campo), getattr(original, campo))
        self.assertEqual(copia.estado, Anuncio.Estado.EN_REVISION)
        self.assertIsNone(copia.comprador)
        self.assertIsNone(copia.vendido_en)

    def test_la_copia_tiene_sus_propias_fotos(self):
        original = self.crear_anuncio(fotos=2)
        nombres_originales = set(original.fotos.values_list("imagen", flat=True))

        self.client.post(self.url(original))

        nombres_copia = list(self.copia_de(original).fotos.values_list("imagen", flat=True))
        self.assertEqual(len(nombres_copia), 2)
        self.assertTrue(all(self.existe(nombre) for nombre in nombres_copia))
        self.assertFalse(nombres_originales & set(nombres_copia))

    # --- Criterio 3: mensaje y vuelta a Mis anuncios ---

    def test_muestra_el_mensaje_y_vuelve_a_mis_anuncios(self):
        original = self.crear_anuncio()

        respuesta = self.client.post(self.url(original), follow=True)

        self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, "Publicamos una copia de «Brownies caseros». Está en revisión.")

    # --- Criterio 4: el vendido queda igual, con su comprador y su calificación ---

    def test_el_vendido_queda_igual_con_comprador_y_calificacion(self):
        original = self.crear_anuncio()
        Calificacion.objects.create(
            anuncio=original, comprador=self.comprador, vendedor=self.dueno, estrellas=5
        )
        fotos_antes = list(original.fotos.values_list("imagen", flat=True))

        self.client.post(self.url(original))

        original.refresh_from_db()
        self.assertEqual(original.estado, Anuncio.Estado.VENDIDO)
        self.assertEqual(original.comprador, self.comprador)
        self.assertEqual(original.calificacion.estrellas, 5)
        self.assertEqual(list(original.fotos.values_list("imagen", flat=True)), fotos_antes)

    def test_eliminar_la_copia_no_borra_las_fotos_del_vendido(self):
        original = self.crear_anuncio(fotos=2)
        fotos_originales = list(original.fotos.values_list("imagen", flat=True))
        self.client.post(self.url(original))
        copia = self.copia_de(original)

        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("anuncios:eliminar", args=[copia.pk]))

        self.assertTrue(all(self.existe(nombre) for nombre in fotos_originales))

    # --- Criterio 5: solo el dueño y solo un vendido; si no, 404 ---

    def test_otro_usuario_recibe_404_y_no_se_crea_nada(self):
        original = self.crear_anuncio()
        self.client.force_login(self.otro)

        self.assertEqual(self.client.post(self.url(original)).status_code, 404)
        self.assertEqual(Anuncio.objects.count(), 1)

    def test_solo_se_vuelve_a_publicar_un_vendido(self):
        for estado in (Anuncio.Estado.EN_REVISION, Anuncio.Estado.ACTIVO, Anuncio.Estado.RECHAZADO):
            with self.subTest(estado=estado):
                anuncio = self.crear_anuncio(estado=estado)
                antes = Anuncio.objects.count()
                self.assertEqual(self.client.post(self.url(anuncio)).status_code, 404)
                self.assertEqual(Anuncio.objects.count(), antes)

    # --- Criterio 6: solo por POST ---

    def test_abrir_el_enlace_no_crea_nada(self):
        original = self.crear_anuncio()

        respuesta = self.client.get(self.url(original))

        self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(Anuncio.objects.count(), 1)

    def test_sin_sesion_va_al_inicio_de_sesion(self):
        original = self.crear_anuncio()
        self.client.logout()

        respuesta = self.client.post(self.url(original))

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)
        self.assertEqual(Anuncio.objects.count(), 1)

    # --- UP-53: igual que al publicar, solo un estudiante verificado ---

    def test_vendedor_sin_verificar_no_puede_volver_a_publicar(self):
        original = self.crear_anuncio()
        self.dueno.verificacion = "sin_enviar"
        self.dueno.save()

        respuesta = self.client.post(self.url(original))

        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, "usuarios/verificacion_requerida.html")
        self.assertEqual(Anuncio.objects.count(), 1)