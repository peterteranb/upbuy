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





# ---- UP-37 · HU-24 Fotos y videos en el chat ----
import os
import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

MEDIA_CHAT_PRUEBA = tempfile.mkdtemp()


def foto(nombre="foto.png", formato="PNG"):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "red").save(buffer, format=formato)
    tipo = "image/png" if formato == "PNG" else "image/jpeg"
    return SimpleUploadedFile(nombre, buffer.getvalue(), content_type=tipo)


def video(nombre="video.mp4", relleno=1000):
    # Cabecera mínima de un MP4: tamaño de la caja + "ftyp" + marca.
    contenido = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * relleno
    return SimpleUploadedFile(nombre, contenido, content_type="video/mp4")


@override_settings(MEDIA_ROOT=MEDIA_CHAT_PRUEBA)
class AdjuntosChatTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="v37@upb.edu", password="clave-segura-123", first_name="Vale")
        cls.comprador = Usuario.objects.create_user(email="c37@upb.edu", password="clave-segura-123", first_name="Cris")
        cls.intruso = Usuario.objects.create_user(email="i37@upb.edu", password="clave-segura-123")
        anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor, categoria=Categoria.objects.get(nombre="Libros"), titulo="Atlas de anatomía",
            estado_producto=Anuncio.EstadoProducto.USADO, precio=Decimal("120.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA, estado=Anuncio.Estado.ACTIVO,
        )
        cls.conversacion = Conversacion.objects.create(anuncio=anuncio, comprador=cls.comprador, vendedor=cls.vendedor)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_CHAT_PRUEBA, ignore_errors=True)

    def setUp(self):
        self.url = reverse("chat:conversacion", args=[self.conversacion.pk])
        self.client.force_login(self.comprador)

    def enviar(self, **datos):
        return self.client.post(self.url, {"texto": "", **datos}, headers={"x-requested-with": "fetch"})

    # Criterio 1
    def test_adjuntar_una_foto(self):
        respuesta = self.enviar(texto="Mira la portada", archivo=foto())
        self.assertEqual(respuesta.status_code, 201)
        mensaje = Mensaje.objects.get()
        self.assertTrue(mensaje.archivo.name.startswith("chat/"))
        self.assertEqual(mensaje.texto, "Mira la portada")
        datos = respuesta.json()["mensaje"]
        self.assertEqual(datos["tipo"], "foto")
        self.assertEqual(datos["archivo"], reverse("chat:archivo", args=[mensaje.pk]))

    def test_adjuntar_un_video_sin_texto(self):
        respuesta = self.enviar(archivo=video())
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()["mensaje"]["tipo"], "video")
        self.assertEqual(Mensaje.objects.get().texto, "")

    def test_foto_jpg_tambien_se_acepta(self):
        respuesta = self.enviar(archivo=foto("foto.jpg", "JPEG"))
        self.assertEqual(respuesta.status_code, 201)

    def test_sin_texto_ni_archivo_da_error(self):
        respuesta = self.enviar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], "Escribe un mensaje antes de enviarlo.")

    # Criterio 2
    def test_en_la_conversacion_foto_en_miniatura_y_video_con_reproductor(self):
        self.enviar(archivo=foto())
        self.enviar(archivo=video())
        foto_msj, video_msj = Mensaje.objects.order_by("id")
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, f'src="{reverse("chat:archivo", args=[foto_msj.pk])}" alt="Foto enviada" class="chat-foto"')
        self.assertContains(respuesta, f'<video src="{reverse("chat:archivo", args=[video_msj.pk])}" class="chat-video" controls')

    def test_los_mensajes_nuevos_por_fetch_traen_el_adjunto(self):
        self.enviar(archivo=foto())
        self.client.force_login(self.vendedor)
        datos = self.client.get(reverse("chat:mensajes", args=[self.conversacion.pk])).json()["mensajes"]
        self.assertEqual(datos[0]["tipo"], "foto")
        self.assertFalse(datos[0]["mio"])

    # Criterio 3 y 4
    def test_foto_de_mas_de_5_mb_se_rechaza(self):
        buffer = BytesIO()
        Image.frombytes("RGB", (1500, 1500), os.urandom(1500 * 1500 * 3)).save(buffer, format="PNG")
        pesada = SimpleUploadedFile("pesada.png", buffer.getvalue(), content_type="image/png")
        self.assertGreater(pesada.size, 5 * 1024 * 1024)
        respuesta = self.enviar(archivo=pesada)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], "La foto pesa más de 5 MB. Elige una más liviana.")
        self.assertFalse(Mensaje.objects.exists())

    def test_video_de_mas_de_20_mb_se_rechaza(self):
        respuesta = self.enviar(archivo=video(relleno=20 * 1024 * 1024))
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], "El video pesa más de 20 MB. Elige uno más corto.")
        self.assertFalse(Mensaje.objects.exists())

    def test_otros_formatos_se_rechazan(self):
        casos = [
            SimpleUploadedFile("animacion.gif", b"GIF89a....", content_type="image/gif"),
            SimpleUploadedFile("tarea.pdf", b"%PDF-1.4", content_type="application/pdf"),
            SimpleUploadedFile("clip.mov", b"\x00\x00\x00\x18ftypqt  ", content_type="video/quicktime"),
        ]
        for archivo in casos:
            with self.subTest(archivo=archivo.name):
                respuesta = self.enviar(archivo=archivo)
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(respuesta.json()["error"], "Solo se aceptan fotos JPG o PNG y videos MP4.")
        self.assertFalse(Mensaje.objects.exists())

    def test_archivo_disfrazado_se_rechaza(self):
        for archivo in [
            SimpleUploadedFile("falsa.png", b"esto no es una imagen", content_type="image/png"),
            SimpleUploadedFile("falso.mp4", b"esto no es un video", content_type="video/mp4"),
        ]:
            with self.subTest(archivo=archivo.name):
                respuesta = self.enviar(archivo=archivo)
                self.assertEqual(respuesta.json()["error"], "Solo se aceptan fotos JPG o PNG y videos MP4.")
        self.assertFalse(Mensaje.objects.exists())

    def test_sin_fetch_el_error_se_ve_en_la_pagina(self):
        archivo = SimpleUploadedFile("tarea.pdf", b"%PDF-1.4", content_type="application/pdf")
        respuesta = self.client.post(self.url, {"texto": "", "archivo": archivo})
        self.assertContains(respuesta, "Solo se aceptan fotos JPG o PNG y videos MP4.")

    # Criterio 5
    def test_los_participantes_pueden_ver_el_archivo(self):
        self.enviar(archivo=foto())
        url = reverse("chat:archivo", args=[Mensaje.objects.get().pk])
        for usuario in (self.comprador, self.vendedor):
            with self.subTest(usuario=usuario.email):
                self.client.force_login(usuario)
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(b"".join(respuesta.streaming_content).startswith(b"\x89PNG"))

    def test_otra_persona_no_puede_ver_el_archivo(self):
        self.enviar(archivo=foto())
        url = reverse("chat:archivo", args=[Mensaje.objects.get().pk])
        self.client.force_login(self.intruso)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_anonimo_no_puede_ver_el_archivo(self):
        self.enviar(archivo=foto())
        url = reverse("chat:archivo", args=[Mensaje.objects.get().pk])
        self.client.logout()
        respuesta = self.client.get(url)
        self.assertRedirects(respuesta, f"{reverse('usuarios:login')}?next={url}")

    def test_mensaje_sin_archivo_da_404(self):
        mensaje = Mensaje.objects.create(conversacion=self.conversacion, autor=self.comprador, texto="Hola")
        self.assertEqual(self.client.get(reverse("chat:archivo", args=[mensaje.pk])).status_code, 404)

    def test_mis_conversaciones_muestra_archivo_adjunto(self):
        self.enviar(archivo=foto())
        self.assertContains(self.client.get(reverse("chat:lista")), "Tú: Archivo adjunto")

    def test_video_se_entrega_por_partes_para_safari(self):
        self.enviar(archivo=video(relleno=100))
        url = reverse("chat:archivo", args=[Mensaje.objects.get().pk])
        respuesta = self.client.get(url, headers={"Range": "bytes=0-3"})
        self.assertEqual(respuesta.status_code, 206)
        self.assertEqual(respuesta.content, b"\x00\x00\x00\x18")
        self.assertEqual(respuesta["Content-Range"], "bytes 0-3/112")
        self.assertEqual(respuesta["Content-Type"], "video/mp4")

        completo = self.client.get(url)
        self.assertEqual(completo.status_code, 200)
        self.assertEqual(completo["Accept-Ranges"], "bytes")
        b"".join(completo.streaming_content)


# ---- UP-54 · HU-34 Previsualizar la foto o el video antes de enviarlo ----
@override_settings(MEDIA_ROOT=MEDIA_CHAT_PRUEBA)
class VistaPreviaAdjuntoTests(TestCase):
    """La vista previa vive en el navegador (JavaScript). Aquí se revisa que la página
    traiga todo lo necesario y que el servidor siga validando igual."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="v54@upb.edu", password="clave-segura-123")
        cls.comprador = Usuario.objects.create_user(email="c54@upb.edu", password="clave-segura-123")
        anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor, categoria=Categoria.objects.get(nombre="Libros"), titulo="Guía de química",
            estado_producto=Anuncio.EstadoProducto.USADO, precio=Decimal("60.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA, estado=Anuncio.Estado.ACTIVO,
        )
        cls.conversacion = Conversacion.objects.create(anuncio=anuncio, comprador=cls.comprador, vendedor=cls.vendedor)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_CHAT_PRUEBA, ignore_errors=True)

    def setUp(self):
        self.url = reverse("chat:conversacion", args=[self.conversacion.pk])
        self.client.force_login(self.comprador)
        self.html = self.client.get(self.url).content.decode()

    # Criterio 1
    def test_la_vista_previa_esta_sobre_la_caja_de_texto_y_empieza_oculta(self):
        self.assertIn('id="chat-vista-previa" class="chat-vista-previa d-none', self.html)
        self.assertLess(self.html.index('id="chat-vista-previa"'), self.html.index("<textarea"))
        self.assertIn('id="chat-adjunto-nombre"', self.html)

    def test_arma_miniatura_para_fotos_y_reproductor_para_videos(self):
        self.assertIn('document.createElement("img")', self.html)
        self.assertIn('"chat-previa-foto"', self.html)
        self.assertIn('document.createElement("video")', self.html)
        self.assertIn('"chat-previa-video"', self.html)

    # Criterio 2
    def test_boton_quitar_no_envia_el_formulario(self):
        self.assertIn('<button type="button" id="chat-quitar-adjunto"', self.html)
        self.assertIn(">Quitar</button>", self.html)

    # Criterio 3
    def test_al_enviar_se_limpia_la_vista_previa(self):
        self.assertIn("agregar(datos.mensaje); texto.value = \"\"; limpiarAdjunto();", self.html)
        self.assertIn('vistaPrevia.classList.add("d-none")', self.html)

    # Criterio 4
    def test_la_vista_previa_se_arma_en_el_navegador_sin_subir_nada(self):
        self.assertIn("URL.createObjectURL(archivo)", self.html)
        self.assertIn("URL.revokeObjectURL", self.html)
        # Elegir un archivo no crea ningún mensaje: solo el POST de Enviar lo hace.
        self.assertFalse(Mensaje.objects.exists())

    def test_el_servidor_sigue_validando_el_archivo(self):
        respuesta = self.client.post(
            self.url,
            {"texto": "", "archivo": SimpleUploadedFile("tarea.pdf", b"%PDF-1.4", content_type="application/pdf")},
            headers={"x-requested-with": "fetch"},
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.json()["error"], "Solo se aceptan fotos JPG o PNG y videos MP4.")

        respuesta = self.client.post(self.url, {"texto": "", "archivo": foto()}, headers={"x-requested-with": "fetch"})
        self.assertEqual(respuesta.status_code, 201)

    # Criterio 5
    def test_la_vista_previa_no_se_sale_en_360_px(self):
        self.assertIn(".chat-previa-foto { display: block; max-width: 100%;", self.html)
        self.assertIn(".chat-previa-video { display: block; max-width: 100%;", self.html)
        self.assertIn('class="small text-body-secondary text-truncate flex-grow-1"', self.html)

    def test_la_pagina_conoce_el_ultimo_mensaje_para_no_repetirlos(self):
        # Arreglo de UP-37: con data-ultimo="0" el chat volvía a agregar los mensajes viejos cada 3 segundos.
        Mensaje.objects.create(conversacion=self.conversacion, autor=self.vendedor, texto="Hola")
        ultimo = Mensaje.objects.create(conversacion=self.conversacion, autor=self.vendedor, texto="¿Te interesa?")
        html = self.client.get(self.url).content.decode()
        self.assertIn(f'data-ultimo="{ultimo.id}"', html)

    def test_sin_mensajes_el_ultimo_es_cero(self):
        self.assertIn('data-ultimo="0"', self.html)


class ChatSaltosDeLineaTests(TestCase):
    """UP-51 · Bug: se perdian los saltos de linea y el chat podia repetir mensajes."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="ana51@upb.edu", password="clave-segura-123", first_name="Ana")
        cls.comprador = Usuario.objects.create_user(email="diego51@upb.edu", password="clave-segura-123", first_name="Diego")
        anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor,
            categoria=Categoria.objects.get(nombre="Libros"),
            titulo="Física de Serway",
            estado_producto=Anuncio.EstadoProducto.USADO,
            precio=Decimal("120.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA,
            estado=Anuncio.Estado.ACTIVO,
        )
        cls.conversacion = Conversacion.objects.create(anuncio=anuncio, comprador=cls.comprador, vendedor=cls.vendedor)

    def abrir(self):
        self.client.force_login(self.comprador)
        return self.client.get(reverse("chat:conversacion", args=[self.conversacion.pk]))

    def test_la_consulta_con_el_ultimo_id_no_devuelve_repetidos(self):
        ultimo = Mensaje.objects.create(conversacion=self.conversacion, autor=self.vendedor, texto="Hola")
        self.abrir()
        url = reverse("chat:mensajes", args=[self.conversacion.pk])
        self.assertEqual(self.client.get(url, {"despues": ultimo.id}).json()["mensajes"], [])

    def test_los_saltos_de_linea_se_conservan(self):
        Mensaje.objects.create(conversacion=self.conversacion, autor=self.vendedor, texto="Primera línea\nSegunda línea")
        respuesta = self.abrir()
        self.assertContains(respuesta, "Primera línea\nSegunda línea")
        self.assertContains(respuesta, "white-space: pre-wrap")


class AvisoNoLeidosTests(TestCase):
    """UP-57 · HU-37: linea «N mensajes no leidos» sobre el primero que no lei."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(email="ana57@upb.edu", password="clave-segura-123", first_name="Ana")
        cls.comprador = Usuario.objects.create_user(email="diego57@upb.edu", password="clave-segura-123", first_name="Diego")
        anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor,
            categoria=Categoria.objects.get(nombre="Libros"),
            titulo="Cálculo de Stewart",
            estado_producto=Anuncio.EstadoProducto.USADO,
            precio=Decimal("150.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA,
            estado=Anuncio.Estado.ACTIVO,
        )
        cls.conversacion = Conversacion.objects.create(anuncio=anuncio, comprador=cls.comprador, vendedor=cls.vendedor)

    def mensaje(self, autor, texto, leido=False):
        return Mensaje.objects.create(conversacion=self.conversacion, autor=autor, texto=texto, leido=leido)

    def abrir(self, usuario=None):
        self.client.force_login(usuario or self.comprador)
        return self.client.get(reverse("chat:conversacion", args=[self.conversacion.pk]))

    def test_la_linea_va_sobre_el_primer_no_leido_con_su_cantidad(self):
        self.mensaje(self.comprador, "¿Sigue disponible?", leido=True)
        self.mensaje(self.vendedor, "Hola", leido=True)
        primero = self.mensaje(self.vendedor, "Sí, sigue")
        self.mensaje(self.vendedor, "Te lo dejo en 140")
        html = self.abrir().content.decode()
        self.assertIn("2 mensajes no leídos", html)
        self.assertLess(html.index('id="chat-no-leidos"'), html.index(f'data-id="{primero.id}"'))
        self.assertGreater(html.index('id="chat-no-leidos"'), html.index("Hola</div>"))

    def test_un_solo_mensaje_en_singular(self):
        self.mensaje(self.vendedor, "Hola")
        self.assertContains(self.abrir(), "1 mensaje no leído<")

    def test_el_chat_se_abre_en_la_linea_y_si_no_hay_al_final(self):
        self.mensaje(self.vendedor, "Hola")
        respuesta = self.abrir()
        self.assertContains(respuesta, "lineaNoLeidos.getBoundingClientRect().top")
        self.assertContains(respuesta, "else { bajar(); }")

    def test_sin_no_leidos_no_hay_linea(self):
        self.mensaje(self.vendedor, "Hola", leido=True)
        self.assertNotContains(self.abrir(), 'id="chat-no-leidos"')

    def test_mis_propios_mensajes_no_cuentan(self):
        self.mensaje(self.comprador, "¿Sigue disponible?")
        self.assertNotContains(self.abrir(), 'id="chat-no-leidos"')

    def test_al_volver_a_entrar_la_linea_ya_no_aparece(self):
        self.mensaje(self.vendedor, "Hola")
        self.assertContains(self.abrir(), 'id="chat-no-leidos"')
        self.assertNotContains(self.abrir(), 'id="chat-no-leidos"')

    def test_los_mensajes_nuevos_no_mueven_la_linea(self):
        self.mensaje(self.vendedor, "Hola")
        respuesta = self.abrir()
        # La linea solo se arma en el servidor; el JS que agrega mensajes nuevos no la toca.
        script = respuesta.content.decode().split("function agregar", 1)[1].split("async function consultar", 1)[0]
        self.assertNotIn("chat-no-leidos", script)

    def test_la_linea_no_se_sale_en_360_px(self):
        self.mensaje(self.vendedor, "Hola")
        respuesta = self.abrir()
        self.assertContains(respuesta, ".chat-no-leidos span { white-space: nowrap; }")
        self.assertContains(respuesta, "flex: 1;")
