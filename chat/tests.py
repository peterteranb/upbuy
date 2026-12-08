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
