import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from chat.models import Conversacion

from .models import Anuncio, Categoria, FotoAnuncio
from .tests import imagen_png


class MarcarVendidoTests(TestCase):
    """UP-21 · Marcar un anuncio como vendido."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.dueno = Usuario.objects.create_user(
            email="dueno@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.comprador = Usuario.objects.create_user(
            email="comprador@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.interesado = Usuario.objects.create_user(
            email="interesado@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.otro = Usuario.objects.create_user(
            email="otro@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.libros = Categoria.objects.get(nombre="Libros")

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        self.client.force_login(self.dueno)

    def crear_anuncio(self, estado=Anuncio.Estado.ACTIVO, **kwargs):
        datos = {
            "vendedor": self.dueno,
            "categoria": self.libros,
            "titulo": "Libro de cálculo",
            "estado_producto": Anuncio.EstadoProducto.USADO,
            "precio": Decimal("50.00"),
            "punto_entrega": Anuncio.PuntoEntrega.BIBLIOTECA,
            "estado": estado,
        }
        datos.update(kwargs)
        anuncio = Anuncio.objects.create(**datos)
        FotoAnuncio.objects.create(anuncio=anuncio, imagen=imagen_png("foto.png"), orden=0)
        return anuncio

    def escribir(self, anuncio, comprador):
        return Conversacion.objects.create(anuncio=anuncio, comprador=comprador, vendedor=anuncio.vendedor)

    def url(self, anuncio):
        return reverse("anuncios:marcar_vendido", args=[anuncio.pk])

    # --- Criterio 1: marco un activo como vendido y elijo entre quienes me escribieron ---

    def test_el_comprador_se_elige_solo_entre_quienes_escribieron(self):
        anuncio = self.crear_anuncio()
        self.escribir(anuncio, self.comprador)
        self.escribir(anuncio, self.interesado)

        respuesta = self.client.get(self.url(anuncio))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "anuncios/marcar_vendido.html")
        opciones = set(respuesta.context["form"].fields["comprador"].queryset)
        self.assertEqual(opciones, {self.comprador, self.interesado})

    def test_marcar_con_comprador_guarda_estado_comprador_y_fecha(self):
        anuncio = self.crear_anuncio()
        self.escribir(anuncio, self.comprador)

        respuesta = self.client.post(self.url(anuncio), {"comprador": self.comprador.pk}, follow=True)

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.VENDIDO)
        self.assertEqual(anuncio.comprador, self.comprador)
        self.assertIsNotNone(anuncio.vendido_en)
        self.assertIn(anuncio, self.comprador.compras.all())
        self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
        self.assertContains(respuesta, "Anuncio marcado como vendido.")

    def test_comprador_que_no_escribio_da_error_y_no_cambia_nada(self):
        anuncio = self.crear_anuncio()
        self.escribir(anuncio, self.comprador)

        respuesta = self.client.post(self.url(anuncio), {"comprador": self.otro.pk})

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["form"].errors)
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.ACTIVO)
        self.assertIsNone(anuncio.comprador)

    # --- Criterio 2: el vendido sale del catálogo y de la búsqueda ---

    def test_vendido_sale_del_catalogo_la_busqueda_y_el_detalle(self):
        anuncio = self.crear_anuncio()
        self.client.post(self.url(anuncio))

        catalogo = self.client.get(reverse("catalogo:lista"))
        busqueda = self.client.get(reverse("catalogo:lista"), {"q": "Libro"})
        detalle = self.client.get(reverse("catalogo:detalle", args=[anuncio.pk]))

        self.assertNotIn(anuncio, catalogo.context["page_obj"])
        self.assertNotIn(anuncio, busqueda.context["page_obj"])
        self.assertEqual(detalle.status_code, 404)

    # --- Criterio 3: solo el dueño y solo si está activo ---

    def test_otro_usuario_recibe_404_y_no_cambia_nada(self):
        anuncio = self.crear_anuncio()
        self.client.force_login(self.otro)

        self.assertEqual(self.client.get(self.url(anuncio)).status_code, 404)
        self.assertEqual(self.client.post(self.url(anuncio)).status_code, 404)
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.ACTIVO)

    def test_solo_se_marca_un_anuncio_activo(self):
        for estado in (Anuncio.Estado.EN_REVISION, Anuncio.Estado.RECHAZADO, Anuncio.Estado.VENDIDO):
            with self.subTest(estado=estado):
                anuncio = self.crear_anuncio(estado=estado)

                respuesta = self.client.post(self.url(anuncio), follow=True)

                self.assertRedirects(respuesta, reverse("anuncios:mis_anuncios"))
                self.assertContains(respuesta, "Solo puedes marcar como vendido un anuncio activo.")
                anuncio.refresh_from_db()
                self.assertEqual(anuncio.estado, estado)
                self.assertIsNone(anuncio.vendido_en)

    def test_sin_sesion_va_al_inicio_de_sesion(self):
        anuncio = self.crear_anuncio()
        self.client.logout()

        respuesta = self.client.post(self.url(anuncio))

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.ACTIVO)

    # --- Criterio 5: sin conversaciones se puede marcar sin comprador, con aviso ---

    def test_sin_conversaciones_muestra_el_aviso(self):
        anuncio = self.crear_anuncio()
        respuesta = self.client.get(self.url(anuncio))
        self.assertContains(respuesta, "Nadie te escribió por el chat sobre este anuncio.")
        self.assertContains(respuesta, "nadie podrá calificar esta venta")

    def test_sin_conversaciones_se_marca_vendido_sin_comprador(self):
        anuncio = self.crear_anuncio()

        respuesta = self.client.post(self.url(anuncio), follow=True)

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.VENDIDO)
        self.assertIsNone(anuncio.comprador)
        self.assertIsNotNone(anuncio.vendido_en)
        self.assertContains(respuesta, "Nadie podrá calificar esta venta porque no elegiste comprador.")

    def test_con_conversaciones_tambien_se_puede_marcar_sin_comprador(self):
        anuncio = self.crear_anuncio()
        self.escribir(anuncio, self.comprador)

        self.client.post(self.url(anuncio), {"comprador": ""})

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.VENDIDO)
        self.assertIsNone(anuncio.comprador)

    # --- Criterio 6: se usa bien en un celular de 360 px ---

    def test_pagina_usa_controles_adaptables(self):
        anuncio = self.crear_anuncio()
        self.escribir(anuncio, self.comprador)
        respuesta = self.client.get(self.url(anuncio))
        self.assertContains(respuesta, 'class="form-select"')
        self.assertContains(respuesta, 'class="d-grid d-sm-flex gap-2"')


    # --- UP-52: la lista de compradores muestra el nombre, nunca el correo ---

    def crear_compradores_con_nombre(self, anuncio):
        Usuario = get_user_model()
        diego = Usuario.objects.create_user(
            email="diego@example.com", password="clave-segura-123", first_name="Diego", last_name="Rojas"
        )
        sin_nombre = Usuario.objects.create_user(email="sinnombre@example.com", password="clave-segura-123")
        self.escribir(anuncio, diego)
        self.escribir(anuncio, sin_nombre)

    def test_lista_de_compradores_muestra_nombre_y_apellido(self):
        anuncio = self.crear_anuncio()
        self.crear_compradores_con_nombre(anuncio)

        respuesta = self.client.get(self.url(anuncio))

        self.assertContains(respuesta, "Diego Rojas")
        self.assertContains(respuesta, "Usuario UPB")

    def test_ningun_correo_aparece_en_la_pantalla(self):
        self.dueno.first_name = "Ana"
        self.dueno.last_name = "Quiroga"
        self.dueno.save()
        anuncio = self.crear_anuncio()
        self.crear_compradores_con_nombre(anuncio)

        respuesta = self.client.get(self.url(anuncio))

        for correo in ("diego@example.com", "sinnombre@example.com", "dueno@example.com"):
            self.assertNotContains(respuesta, correo)