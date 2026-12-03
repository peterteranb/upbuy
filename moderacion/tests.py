from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from anuncios.models import Anuncio, Categoria


class ModeracionTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.moderador = Usuario.objects.create_user(
            email="moderador@example.com", password="PruebaTest2026!", is_staff=True
        )
        cls.vendedor = Usuario.objects.create_user(
            email="vendedor@example.com", password="PruebaTest2026!"
        )
        cls.categoria = Categoria.objects.get(nombre="Libros")

    def setUp(self):
        self.client.force_login(self.moderador)

    def crear_anuncio(self, titulo="Libro de cálculo", estado=Anuncio.Estado.EN_REVISION):
        return Anuncio.objects.create(
            vendedor=self.vendedor,
            categoria=self.categoria,
            titulo=titulo,
            precio=150,
            estado_producto=Anuncio.EstadoProducto.USADO,
            punto_entrega=Anuncio.PuntoEntrega.CAMPUS,
            estado=estado,
        )

    # --- Acceso ---

    def test_sin_sesion_va_al_inicio_de_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse("moderacion:cola"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta.url)

    def test_usuario_que_no_es_staff_recibe_403(self):
        self.client.force_login(self.vendedor)
        anuncio = self.crear_anuncio()
        self.assertEqual(self.client.get(reverse("moderacion:cola")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("moderacion:revisar", args=[anuncio.pk])).status_code, 403
        )

    # --- Cola ---

    def test_cola_muestra_solo_en_revision_del_mas_antiguo_al_mas_nuevo(self):
        primero = self.crear_anuncio("Primero")
        segundo = self.crear_anuncio("Segundo")
        self.crear_anuncio("Ya activo", estado=Anuncio.Estado.ACTIVO)

        respuesta = self.client.get(reverse("moderacion:cola"))

        self.assertEqual(list(respuesta.context["anuncios"]), [primero, segundo])
        self.assertNotContains(respuesta, "Ya activo")

    def test_cola_muestra_precio_vendedor_y_fecha(self):
        self.vendedor.first_name = "Ana"
        self.vendedor.last_name = "Quiroga"
        self.vendedor.save()
        anuncio = self.crear_anuncio()
        fecha = timezone.localtime(anuncio.creado_en).strftime("%d/%m/%Y %H:%M")

        respuesta = self.client.get(reverse("moderacion:cola"))

        self.assertContains(respuesta, "Libro de cálculo")
        self.assertContains(respuesta, "Bs 150,00")
        self.assertContains(respuesta, "Ana Quiroga")
        self.assertContains(respuesta, fecha)

    def test_cola_vacia_muestra_mensaje(self):
        respuesta = self.client.get(reverse("moderacion:cola"))
        self.assertContains(respuesta, "No hay anuncios pendientes")

    # --- Revisar ---

    def test_aprobar_lo_deja_activo_y_aparece_en_el_catalogo(self):
        anuncio = self.crear_anuncio()

        respuesta = self.client.post(
            reverse("moderacion:revisar", args=[anuncio.pk]), {"accion": "aprobar"}, follow=True
        )

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.ACTIVO)
        self.assertEqual(anuncio.revisado_por, self.moderador)
        self.assertIsNotNone(anuncio.revisado_en)
        self.assertRedirects(respuesta, reverse("moderacion:cola"))
        self.assertContains(respuesta, "Aprobaste")
        catalogo = self.client.get(reverse("catalogo:lista"))
        self.assertIn(anuncio, catalogo.context["page_obj"])

    def test_rechazar_con_motivo_lo_deja_rechazado_y_guarda_el_motivo(self):
        anuncio = self.crear_anuncio()

        self.client.post(
            reverse("moderacion:revisar", args=[anuncio.pk]),
            {"accion": "rechazar", "motivo": "  La foto no muestra el producto.  "},
        )

        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.RECHAZADO)
        self.assertEqual(anuncio.motivo_rechazo, "La foto no muestra el producto.")
        self.assertEqual(anuncio.revisado_por, self.moderador)
        catalogo = self.client.get(reverse("catalogo:lista"))
        self.assertNotIn(anuncio, catalogo.context["page_obj"])

    def test_rechazar_vuelve_a_la_cola_con_mensaje(self):
        anuncio = self.crear_anuncio()

        respuesta = self.client.post(
            reverse("moderacion:revisar", args=[anuncio.pk]),
            {"accion": "rechazar", "motivo": "Foto borrosa."},
            follow=True,
        )

        self.assertRedirects(respuesta, reverse("moderacion:cola"))
        self.assertContains(respuesta, "Rechazaste «Libro de cálculo»")

    def test_rechazar_sin_motivo_muestra_error_y_no_cambia_nada(self):
        anuncio = self.crear_anuncio()

        respuesta = self.client.post(
            reverse("moderacion:revisar", args=[anuncio.pk]), {"accion": "rechazar", "motivo": "   "}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Escribe el motivo del rechazo.")
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.EN_REVISION)
        self.assertIsNone(anuncio.revisado_por)

    def test_anuncio_ya_revisado_responde_404(self):
        anuncio = self.crear_anuncio(estado=Anuncio.Estado.ACTIVO)
        url = reverse("moderacion:revisar", args=[anuncio.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"accion": "aprobar"}).status_code, 404)

    def test_accion_invalida_no_cambia_nada(self):
        anuncio = self.crear_anuncio()
        self.client.post(reverse("moderacion:revisar", args=[anuncio.pk]), {"accion": "borrar"})
        anuncio.refresh_from_db()
        self.assertEqual(anuncio.estado, Anuncio.Estado.EN_REVISION)

    def test_vendedor_ve_el_motivo_en_mis_anuncios(self):
        anuncio = self.crear_anuncio()
        self.client.post(
            reverse("moderacion:revisar", args=[anuncio.pk]),
            {"accion": "rechazar", "motivo": "Precio engañoso."},
        )
        self.client.force_login(self.vendedor)
        self.assertContains(self.client.get(reverse("anuncios:mis_anuncios")), "Precio engañoso.")
