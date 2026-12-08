from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from anuncios.models import Anuncio, Categoria

from .models import Conversacion, Mensaje


class FundacionChatTests(TestCase):
    """UP-49 · Modelos y rutas base del chat."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="vendedor@upb.edu", password="clave-segura-123")
        cls.comprador = Usuario.objects.create_user(email="comprador@upb.edu", password="clave-segura-123")
        cls.anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor,
            categoria=Categoria.objects.get(nombre="Libros"),
            titulo="Cálculo de Stewart",
            estado_producto=Anuncio.EstadoProducto.USADO,
            precio=Decimal("150.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA,
            estado=Anuncio.Estado.ACTIVO,
        )

    def crear_conversacion(self, **extra):
        datos = {"anuncio": self.anuncio, "comprador": self.comprador, "vendedor": self.vendedor}
        datos.update(extra)
        return Conversacion.objects.create(**datos)

    def test_una_sola_conversacion_por_anuncio_y_comprador(self):
        self.crear_conversacion()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.crear_conversacion()

    def test_no_se_puede_chatear_consigo_mismo(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.crear_conversacion(comprador=self.vendedor)

    def test_participantes(self):
        conversacion = self.crear_conversacion()
        self.assertTrue(conversacion.participa(self.comprador))
        self.assertEqual(conversacion.otro_participante(self.comprador), self.vendedor)
        self.assertEqual(conversacion.otro_participante(self.vendedor), self.comprador)

    def test_mensaje_vacio_no_se_guarda(self):
        conversacion = self.crear_conversacion()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Mensaje.objects.create(conversacion=conversacion, autor=self.comprador, texto="")

    def test_mensaje_con_texto_queda_sin_leer(self):
        conversacion = self.crear_conversacion()
        mensaje = Mensaje.objects.create(conversacion=conversacion, autor=self.comprador, texto="¿Sigue disponible?")
        self.assertFalse(mensaje.leido)

    def test_rutas_piden_sesion(self):
        for url in [reverse("chat:lista"), reverse("chat:conversacion", args=[1]),
                    reverse("chat:mensajes", args=[1]), reverse("chat:iniciar", args=[self.anuncio.pk])]:
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 302, url)
            self.assertIn(reverse("usuarios:login"), respuesta.url)

    def test_rutas_provisionales_responden(self):
        self.client.force_login(self.comprador)
        self.assertEqual(self.client.get(reverse("chat:lista")).status_code, 200)
        self.assertEqual(self.client.get(reverse("chat:mensajes", args=[1])).json(), {"mensajes": []})

    def test_menu_tiene_mis_conversaciones(self):
        self.client.force_login(self.comprador)
        respuesta = self.client.get(reverse("catalogo:lista"))
        self.assertContains(respuesta, reverse("chat:lista"))

    def test_detalle_muestra_contactar_solo_a_otros(self):
        url = reverse("catalogo:detalle", args=[self.anuncio.pk])
        self.client.force_login(self.comprador)
        self.assertContains(self.client.get(url), "Contactar al vendedor")
        self.client.force_login(self.vendedor)
        self.assertNotContains(self.client.get(url), "Contactar al vendedor")
