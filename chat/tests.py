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


class ChatTests(TestCase):
    """UP-35 · HU-22 Chat con el vendedor: una prueba o más por criterio de aceptación."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="ana@upb.edu", password="clave-segura-123", first_name="Ana")
        cls.comprador = Usuario.objects.create_user(email="diego@upb.edu", password="clave-segura-123", first_name="Diego")
        cls.intruso = Usuario.objects.create_user(email="otro@upb.edu", password="clave-segura-123")
        cls.anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor,
            categoria=Categoria.objects.get(nombre="Libros"),
            titulo="Cálculo de Stewart",
            estado_producto=Anuncio.EstadoProducto.USADO,
            precio=Decimal("150.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA,
            estado=Anuncio.Estado.ACTIVO,
        )

    def iniciar(self, usuario=None, anuncio=None):
        self.client.force_login(usuario or self.comprador)
        return self.client.post(reverse("chat:iniciar", args=[(anuncio or self.anuncio).pk]))

    def conversacion(self):
        self.iniciar()
        return Conversacion.objects.get(anuncio=self.anuncio, comprador=self.comprador)

    # Criterio 1: «Contactar al vendedor» abre la conversación, o la que ya existía.
    def test_contactar_crea_la_conversacion_y_la_abre(self):
        respuesta = self.iniciar()
        conversacion = Conversacion.objects.get()
        self.assertRedirects(respuesta, reverse("chat:conversacion", args=[conversacion.pk]))
        self.assertEqual(conversacion.vendedor, self.vendedor)

    def test_contactar_otra_vez_no_duplica(self):
        self.iniciar()
        self.iniciar()
        self.assertEqual(Conversacion.objects.count(), 1)

    def test_contactar_solo_por_post(self):
        self.client.force_login(self.comprador)
        self.assertEqual(self.client.get(reverse("chat:iniciar", args=[self.anuncio.pk])).status_code, 405)

    def test_no_se_contacta_un_anuncio_que_no_esta_activo(self):
        self.anuncio.estado = Anuncio.Estado.EN_REVISION
        self.anuncio.save()
        self.assertEqual(self.iniciar().status_code, 404)

    # Criterio 2: el chat muestra el anuncio fijado arriba.
    def test_chat_muestra_el_anuncio_y_la_otra_persona(self):
        respuesta = self.client.get(reverse("chat:conversacion", args=[self.conversacion().pk]))
        self.assertContains(respuesta, "Cálculo de Stewart")
        self.assertContains(respuesta, "Bs 150,00")
        self.assertContains(respuesta, "con Ana")

    # Criterio 3: los mensajes nuevos llegan sin recargar (consulta JSON cada 3 s).
    def test_enviar_y_recibir_mensajes_por_json(self):
        conversacion = self.conversacion()
        url = reverse("chat:conversacion", args=[conversacion.pk])
        respuesta = self.client.post(url, {"texto": "¿Sigue disponible?"}, headers={"x-requested-with": "fetch"})
        self.assertEqual(respuesta.status_code, 201)
        primero = respuesta.json()["mensaje"]
        self.assertTrue(primero["mio"])

        self.client.force_login(self.vendedor)
        url_mensajes = reverse("chat:mensajes", args=[conversacion.pk])
        datos = self.client.get(url_mensajes).json()["mensajes"]
        self.assertEqual([m["texto"] for m in datos], ["¿Sigue disponible?"])
        self.assertFalse(datos[0]["mio"])

        self.client.post(url, {"texto": "Sí, mañana en la biblioteca"})
        nuevos = self.client.get(url_mensajes, {"despues": primero["id"]}).json()["mensajes"]
        self.assertEqual([m["texto"] for m in nuevos], ["Sí, mañana en la biblioteca"])

    def test_envio_sin_javascript_redirige_al_chat(self):
        conversacion = self.conversacion()
        url = reverse("chat:conversacion", args=[conversacion.pk])
        self.assertRedirects(self.client.post(url, {"texto": "Hola"}), url)
        self.assertContains(self.client.get(url), "Hola")

    def test_la_pagina_consulta_cada_3_segundos(self):
        respuesta = self.client.get(reverse("chat:conversacion", args=[self.conversacion().pk]))
        self.assertContains(respuesta, "setInterval(consultar, 3000)")

    def test_al_abrir_el_chat_se_marcan_leidos_los_mensajes_del_otro(self):
        conversacion = self.conversacion()
        Mensaje.objects.create(conversacion=conversacion, autor=self.vendedor, texto="Hola Diego")
        self.client.get(reverse("chat:conversacion", args=[conversacion.pk]))
        self.assertFalse(conversacion.mensajes.filter(leido=False).exists())

    # Criterio 4: solo el comprador y el vendedor ven la conversación.
    def test_otro_usuario_recibe_404(self):
        conversacion = self.conversacion()
        self.client.force_login(self.intruso)
        self.assertEqual(self.client.get(reverse("chat:conversacion", args=[conversacion.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("chat:mensajes", args=[conversacion.pk])).status_code, 404)
        respuesta = self.client.post(reverse("chat:conversacion", args=[conversacion.pk]), {"texto": "hola"})
        self.assertEqual(respuesta.status_code, 404)
        self.assertFalse(Mensaje.objects.exists())

    def test_el_vendedor_tambien_ve_la_conversacion(self):
        conversacion = self.conversacion()
        self.client.force_login(self.vendedor)
        self.assertContains(self.client.get(reverse("chat:conversacion", args=[conversacion.pk])), "con Diego")

    # Criterio 5: no puedo abrir un chat con mi propio anuncio.
    def test_no_se_chatea_con_el_propio_anuncio(self):
        respuesta = self.iniciar(usuario=self.vendedor)
        self.assertRedirects(respuesta, reverse("catalogo:detalle", args=[self.anuncio.pk]))
        self.assertFalse(Conversacion.objects.exists())

    def test_usuario_desactivado_no_puede_entrar_al_chat(self):
        conversacion = self.conversacion()
        self.comprador.is_active = False
        self.comprador.save()
        respuesta = self.client.get(reverse("chat:conversacion", args=[conversacion.pk]))
        self.assertEqual(respuesta.status_code, 302)

    # Criterio 6: no se envían mensajes vacíos.
    def test_mensaje_vacio_no_se_envia(self):
        conversacion = self.conversacion()
        url = reverse("chat:conversacion", args=[conversacion.pk])
        respuesta = self.client.post(url, {"texto": "   "}, headers={"x-requested-with": "fetch"})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], "Escribe un mensaje antes de enviarlo.")
        self.assertContains(self.client.post(url, {"texto": ""}), "Escribe un mensaje antes de enviarlo.")
        self.assertFalse(Mensaje.objects.exists())

    # Seguridad: el texto nunca se interpreta como HTML.
    def test_html_del_mensaje_se_escapa(self):
        conversacion = self.conversacion()
        url = reverse("chat:conversacion", args=[conversacion.pk])
        self.client.post(url, {"texto": "<script>alert(1)</script>"})
        respuesta = self.client.get(url)
        self.assertNotContains(respuesta, "<script>alert(1)</script>")
        self.assertContains(respuesta, "&lt;script&gt;")

    # Para UP-36: cada mensaje nuevo sube la conversación en «Mis conversaciones».
    def test_chat_ordena_la_conversacion_al_recibir_mensaje(self):
        conversacion = self.conversacion()
        antes = conversacion.actualizado_en
        self.client.post(reverse("chat:conversacion", args=[conversacion.pk]), {"texto": "Hola"})
        conversacion.refresh_from_db()
        self.assertGreater(conversacion.actualizado_en, antes)



# ---- UP-36 · HU-23 Mis conversaciones ----
from datetime import timedelta

from django.utils import timezone


class MisConversacionesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(
            email="vende@upb.edu", password="clave-segura-123", first_name="Vera", last_name="Soto"
        )
        cls.comprador = Usuario.objects.create_user(
            email="compra@upb.edu", password="clave-segura-123", first_name="Carlos", last_name="Mena"
        )
        cls.otra = Usuario.objects.create_user(
            email="otra@upb.edu", password="clave-segura-123", first_name="Olga", last_name="Ruiz"
        )
        libros = Categoria.objects.get(nombre="Libros")

        def anuncio(titulo, vendedor):
            return Anuncio.objects.create(
                vendedor=vendedor, categoria=libros, titulo=titulo,
                estado_producto=Anuncio.EstadoProducto.USADO, precio=Decimal("80.00"),
                punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA, estado=Anuncio.Estado.ACTIVO,
            )

        cls.libro = anuncio("Libro de física", cls.vendedor)
        cls.calculadora = anuncio("Calculadora científica", cls.vendedor)
        cls.ajeno = anuncio("Mochila azul", cls.otra)

        cls.chat_libro = Conversacion.objects.create(anuncio=cls.libro, comprador=cls.comprador, vendedor=cls.vendedor)
        cls.chat_calc = Conversacion.objects.create(anuncio=cls.calculadora, comprador=cls.comprador, vendedor=cls.vendedor)
        cls.chat_ajeno = Conversacion.objects.create(anuncio=cls.ajeno, comprador=cls.vendedor, vendedor=cls.otra)

    def setUp(self):
        self.url = reverse("chat:lista")

    def mensaje(self, conversacion, autor, texto, hace_minutos=0):
        m = Mensaje.objects.create(conversacion=conversacion, autor=autor, texto=texto)
        Mensaje.objects.filter(pk=m.pk).update(enviado_en=timezone.now() - timedelta(minutes=hace_minutos))
        return m

    def test_anonimo_va_al_login(self):
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, f"{reverse('usuarios:login')}?next={self.url}")

    # Criterio 1
    def test_ordenada_por_el_ultimo_mensaje(self):
        self.mensaje(self.chat_libro, self.comprador, "Hola, ¿sigue disponible?", hace_minutos=30)
        self.mensaje(self.chat_calc, self.comprador, "¿La calculadora funciona?", hace_minutos=5)
        self.client.force_login(self.vendedor)
        conversaciones = self.client.get(self.url).context["conversaciones"]
        self.assertEqual([c.pk for c in conversaciones][:2], [self.chat_calc.pk, self.chat_libro.pk])

        self.mensaje(self.chat_libro, self.comprador, "¿Me lo dejas en 70?", hace_minutos=0)
        conversaciones = self.client.get(self.url).context["conversaciones"]
        self.assertEqual(conversaciones[0].pk, self.chat_libro.pk)

    def test_muestra_anuncio_otra_persona_y_vista_previa(self):
        self.mensaje(self.chat_libro, self.comprador, "Hola, ¿sigue disponible?")
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Libro de física")
        self.assertContains(respuesta, "Carlos Mena")
        self.assertContains(respuesta, "Hola, ¿sigue disponible?")
        self.assertContains(respuesta, reverse("chat:conversacion", args=[self.chat_libro.pk]))

    def test_vista_previa_de_mi_ultimo_mensaje_dice_tu(self):
        self.mensaje(self.chat_libro, self.vendedor, "Sí, está disponible")
        self.client.force_login(self.vendedor)
        self.assertContains(self.client.get(self.url), "Tú: Sí, está disponible")

    # Criterio 2
    def test_cuenta_los_no_leidos_de_la_otra_persona(self):
        self.mensaje(self.chat_libro, self.comprador, "Hola", hace_minutos=3)
        self.mensaje(self.chat_libro, self.comprador, "¿Sigue disponible?", hace_minutos=2)
        self.mensaje(self.chat_libro, self.vendedor, "Sí", hace_minutos=1)  # los míos no cuentan
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(self.url)
        chat = next(c for c in respuesta.context["conversaciones"] if c.pk == self.chat_libro.pk)
        self.assertEqual(chat.no_leidos, 2)
        self.assertContains(respuesta, "2 sin leer")

    def test_al_abrir_la_conversacion_se_marcan_leidos(self):
        self.mensaje(self.chat_libro, self.comprador, "Hola")
        self.client.force_login(self.vendedor)
        self.client.get(reverse("chat:conversacion", args=[self.chat_libro.pk]))
        respuesta = self.client.get(self.url)
        chat = next(c for c in respuesta.context["conversaciones"] if c.pk == self.chat_libro.pk)
        self.assertEqual(chat.no_leidos, 0)
        self.assertNotContains(respuesta, "sin leer")

    # Criterio 3
    def test_solo_veo_las_conversaciones_en_las_que_participo(self):
        self.client.force_login(self.comprador)
        conversaciones = self.client.get(self.url).context["conversaciones"]
        self.assertEqual({c.pk for c in conversaciones}, {self.chat_libro.pk, self.chat_calc.pk})

        self.client.force_login(self.otra)
        respuesta = self.client.get(self.url)
        self.assertEqual([c.pk for c in respuesta.context["conversaciones"]], [self.chat_ajeno.pk])
        self.assertNotContains(respuesta, "Libro de física")

    def test_como_comprador_veo_al_vendedor(self):
        self.client.force_login(self.comprador)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Vendedor:")
        self.assertContains(respuesta, "Vera Soto")

    # Criterio 4
    def test_sin_conversaciones_muestra_mensaje(self):
        Usuario = get_user_model()
        nuevo = Usuario.objects.create_user(email="nuevo@upb.edu", password="clave-segura-123")
        self.client.force_login(nuevo)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "Todavía no tienes conversaciones")

    # Criterio 5
    def test_textos_largos_se_recortan_para_360_px(self):
        self.mensaje(self.chat_libro, self.comprador, "a" * 300)
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, "text-truncate")
        self.assertNotContains(respuesta, "a" * 100)



