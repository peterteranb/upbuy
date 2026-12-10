from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Avg
from django.test import TestCase
from django.urls import reverse

from anuncios.models import Anuncio, Categoria
from chat.models import Conversacion

from .models import Calificacion


class CalificarTests(TestCase):
    """UP-38 · Calificar al vendedor."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(
            email="vendedor@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.comprador = Usuario.objects.create_user(
            email="comprador@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.otro = Usuario.objects.create_user(
            email="otro@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.libros = Categoria.objects.get(nombre="Libros")

    def setUp(self):
        self.anuncio = self.crear_anuncio()
        self.client.force_login(self.comprador)

    def crear_anuncio(self, **kwargs):
        datos = {
            "vendedor": self.vendedor,
            "categoria": self.libros,
            "titulo": "Libro de cálculo",
            "estado_producto": Anuncio.EstadoProducto.USADO,
            "precio": Decimal("50.00"),
            "punto_entrega": Anuncio.PuntoEntrega.BIBLIOTECA,
            "estado": Anuncio.Estado.VENDIDO,
            "comprador": self.comprador,
        }
        datos.update(kwargs)
        return Anuncio.objects.create(**datos)

    def url(self, anuncio=None):
        return reverse("calificaciones:calificar", args=[(anuncio or self.anuncio).pk])

    # --- Criterio 1: el comprador indicado califica con 1 a 5 estrellas y comentario opcional ---

    def test_comprador_ve_el_formulario(self):
        respuesta = self.client.get(self.url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "calificaciones/calificar.html")
        self.assertContains(respuesta, "Calificar al vendedor")
        self.assertContains(respuesta, 'type="radio"', count=5)

    def test_calificar_guarda_estrellas_comentario_y_muestra_gracias(self):
        respuesta = self.client.post(
            self.url(), {"estrellas": "4", "comentario": "Todo bien, puntual."}, follow=True
        )

        calificacion = Calificacion.objects.get(anuncio=self.anuncio)
        self.assertEqual(calificacion.estrellas, 4)
        self.assertEqual(calificacion.comentario, "Todo bien, puntual.")
        self.assertEqual(calificacion.comprador, self.comprador)
        self.assertEqual(calificacion.vendedor, self.vendedor)
        self.assertRedirects(respuesta, self.url())
        self.assertContains(respuesta, "¡Gracias! Tu calificación fue enviada.")
        self.assertContains(respuesta, "Ya calificaste esta compra")
        self.assertContains(respuesta, "Todo bien, puntual.")
        self.assertNotContains(respuesta, 'type="radio"')

    def test_comentario_es_opcional(self):
        self.client.post(self.url(), {"estrellas": "5"})
        self.assertEqual(Calificacion.objects.get(anuncio=self.anuncio).comentario, "")

    def test_chat_muestra_el_boton_solo_al_comprador_que_no_califico(self):
        conversacion = Conversacion.objects.create(
            anuncio=self.anuncio, comprador=self.comprador, vendedor=self.vendedor
        )
        url_chat = reverse("chat:conversacion", args=[conversacion.pk])

        self.assertContains(self.client.get(url_chat), self.url())

        self.client.force_login(self.vendedor)
        self.assertNotContains(self.client.get(url_chat), self.url())

        self.client.force_login(self.comprador)
        Calificacion.objects.create(
            anuncio=self.anuncio, comprador=self.comprador, vendedor=self.vendedor, estrellas=5
        )
        self.assertNotContains(self.client.get(url_chat), self.url())

    # --- Criterio 2: solo el comprador indicado y una sola vez por venta ---

    def test_otro_usuario_recibe_404(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(self.client.post(self.url(), {"estrellas": "5"}).status_code, 404)
        self.assertFalse(Calificacion.objects.exists())

    def test_anuncio_no_vendido_da_404(self):
        activo = self.crear_anuncio(estado=Anuncio.Estado.ACTIVO)
        self.assertEqual(self.client.get(self.url(activo)).status_code, 404)
        self.assertEqual(self.client.post(self.url(activo), {"estrellas": "5"}).status_code, 404)
        self.assertFalse(Calificacion.objects.exists())

    def test_solo_se_califica_una_vez(self):
        Calificacion.objects.create(
            anuncio=self.anuncio, comprador=self.comprador, vendedor=self.vendedor, estrellas=5
        )

        respuesta = self.client.post(self.url(), {"estrellas": "1"})

        self.assertContains(respuesta, "Ya calificaste esta compra")
        self.assertEqual(Calificacion.objects.count(), 1)
        self.assertEqual(Calificacion.objects.get().estrellas, 5)

    # --- Criterio 3: nadie se califica a sí mismo ---

    def test_vendedor_no_puede_calificarse(self):
        self.client.force_login(self.vendedor)
        self.assertEqual(self.client.get(self.url()).status_code, 404)

        propio = self.crear_anuncio(comprador=self.vendedor)
        self.assertEqual(self.client.post(self.url(propio), {"estrellas": "5"}).status_code, 404)
        self.assertFalse(Calificacion.objects.exists())

    # --- Criterio 4: sin estrellas hay error; el comentario tiene hasta 500 caracteres ---

    def test_sin_estrellas_da_error(self):
        respuesta = self.client.post(self.url(), {"comentario": "Sin estrellas"})
        self.assertContains(respuesta, "Elige de 1 a 5 estrellas.")
        self.assertFalse(Calificacion.objects.exists())

    def test_estrellas_fuera_de_rango_dan_error(self):
        for valor in ("0", "6"):
            with self.subTest(estrellas=valor):
                respuesta = self.client.post(self.url(), {"estrellas": valor})
                self.assertContains(respuesta, "Elige de 1 a 5 estrellas.")
                self.assertFalse(Calificacion.objects.exists())

    def test_comentario_de_mas_de_500_da_error(self):
        respuesta = self.client.post(self.url(), {"estrellas": "5", "comentario": "a" * 501})
        self.assertContains(respuesta, "El comentario puede tener hasta 500 caracteres.")
        self.assertFalse(Calificacion.objects.exists())

        self.client.post(self.url(), {"estrellas": "5", "comentario": "a" * 500})
        self.assertEqual(Calificacion.objects.get().comentario, "a" * 500)

    # --- Criterio 5: la calificación actualiza el promedio del vendedor (HU-26) ---

    def test_actualiza_el_promedio_del_vendedor(self):
        otra_venta = self.crear_anuncio(titulo="Calculadora")
        Calificacion.objects.create(
            anuncio=otra_venta, comprador=self.comprador, vendedor=self.vendedor, estrellas=5
        )

        self.client.post(self.url(), {"estrellas": "4"})

        promedio = self.vendedor.calificaciones_recibidas.aggregate(Avg("estrellas"))["estrellas__avg"]
        self.assertEqual(promedio, 4.5)

    # --- Otros: sesión y celular de 360 px ---

    def test_sin_sesion_va_al_inicio_de_sesion(self):
        self.client.logout()
        respuesta = self.client.post(self.url(), {"estrellas": "5"})
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)
        self.assertFalse(Calificacion.objects.exists())

    def test_pagina_usa_controles_adaptables(self):
        respuesta = self.client.get(self.url())
        self.assertContains(respuesta, 'class="btn-check"')
        self.assertContains(respuesta, 'class="d-flex flex-wrap gap-2"')
        self.assertContains(respuesta, 'class="d-grid d-sm-flex gap-2"')