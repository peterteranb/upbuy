from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from anuncios.models import Anuncio, Categoria

from .forms import DenunciaForm
from .models import Denuncia


class DenunciaBaseTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(
            email="vendedor@example.com", password="clave-segura-123"
        )
        cls.comprador = Usuario.objects.create_user(
            email="comprador@example.com", password="clave-segura-123"
        )
        cls.categoria = Categoria.objects.get(nombre="Libros")
        cls.anuncio = Anuncio.objects.create(
            vendedor=cls.vendedor,
            categoria=cls.categoria,
            titulo="Resuelvo tus tareas de cálculo",
            estado_producto=Anuncio.EstadoProducto.NUEVO,
            precio=Decimal("30.00"),
            punto_entrega=Anuncio.PuntoEntrega.CAMPUS,
            estado=Anuncio.Estado.ACTIVO,
        )

    def url(self, anuncio=None):
        return reverse("denuncias:crear", args=[(anuncio or self.anuncio).pk])

    def url_detalle(self, anuncio=None):
        return reverse("catalogo:detalle", args=[(anuncio or self.anuncio).pk])

    def denunciar(self, follow=False, **datos):
        datos = {"tipo": Denuncia.Tipo.ANUNCIO, "motivo": Denuncia.Motivo.PROHIBIDO, **datos}
        return self.client.post(self.url(), datos, follow=follow)


class DenunciarTests(DenunciaBaseTestCase):
    """UP-33 · Denunciar un anuncio o a un usuario desde el detalle."""

    def setUp(self):
        self.client.force_login(self.comprador)

    # --- Criterio 1: formulario con qué denuncio, motivo de una lista y detalle opcional ---

    def test_formulario_muestra_que_denuncio_motivo_y_detalle(self):
        respuesta = self.client.get(self.url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Denunciar anuncio")
        self.assertContains(respuesta, "«Resuelvo tus tareas de cálculo»")
        self.assertContains(respuesta, "Este anuncio")
        self.assertContains(respuesta, "Al vendedor")
        self.assertContains(respuesta, 'name="motivo"')
        self.assertContains(respuesta, 'name="detalle"')
        self.assertContains(respuesta, "Enviar denuncia")
        self.assertContains(respuesta, f'href="{self.url_detalle()}"')  # Cancelar

    def test_puedo_denunciar_al_vendedor(self):
        self.denunciar(tipo=Denuncia.Tipo.VENDEDOR, motivo=Denuncia.Motivo.ESTAFA)
        denuncia = Denuncia.objects.get()
        self.assertEqual(denuncia.tipo, Denuncia.Tipo.VENDEDOR)
        self.assertEqual(denuncia.vendedor, self.vendedor)

    def test_el_detalle_es_opcional(self):
        self.denunciar(detalle="")
        self.assertEqual(Denuncia.objects.get().detalle, "")

    def test_el_detalle_se_guarda_y_no_pasa_de_500_caracteres(self):
        self.denunciar(detalle="Ofrece hacer tareas.")
        self.assertEqual(Denuncia.objects.get().detalle, "Ofrece hacer tareas.")
        form = DenunciaForm(data={"tipo": "anuncio", "motivo": "otro", "detalle": "x" * 501})
        self.assertIn("detalle", form.errors)

    # --- Criterio 2: los motivos ---

    def test_los_motivos_son_los_de_jira_sin_opcion_vacia(self):
        esperados = [
            "Producto o servicio prohibido (tareas, trabajos, tutorías)",
            "Posible estafa",
            "Contenido inapropiado",
            "Precio engañoso",
            "Otro",
        ]
        self.assertEqual([etiqueta for _, etiqueta in DenunciaForm().fields["motivo"].choices], esperados)
        respuesta = self.client.get(self.url())
        for motivo in esperados:
            self.assertContains(respuesta, motivo)
        self.assertNotContains(respuesta, "---------")

    # --- Criterio 3: no mi propio anuncio; una sola vez por anuncio ---

    def test_no_puedo_denunciar_mi_propio_anuncio(self):
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(self.url(), follow=True)
        self.assertRedirects(respuesta, self.url_detalle())
        self.assertContains(respuesta, "No puedes denunciar tu propio anuncio.")
        self.denunciar()
        self.assertFalse(Denuncia.objects.exists())

    def test_solo_puedo_denunciar_una_vez_cada_anuncio(self):
        self.denunciar()
        respuesta = self.denunciar(follow=True, motivo=Denuncia.Motivo.ESTAFA)
        self.assertRedirects(respuesta, self.url_detalle())
        self.assertContains(respuesta, "Ya denunciaste este anuncio.")
        self.assertEqual(Denuncia.objects.count(), 1)

    def test_abrir_el_formulario_de_nuevo_muestra_el_aviso(self):
        self.denunciar()
        respuesta = self.client.get(self.url(), follow=True)
        self.assertRedirects(respuesta, self.url_detalle())
        self.assertContains(respuesta, "Ya denunciaste este anuncio.")

    def test_denunciar_al_vendedor_cuenta_como_la_denuncia_de_ese_anuncio(self):
        self.denunciar(tipo=Denuncia.Tipo.VENDEDOR)
        respuesta = self.denunciar(follow=True, tipo=Denuncia.Tipo.ANUNCIO)
        self.assertContains(respuesta, "Ya denunciaste este anuncio.")
        self.assertEqual(Denuncia.objects.count(), 1)

    def test_la_base_de_datos_impide_una_denuncia_repetida(self):
        self.denunciar()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Denuncia.objects.create(
                denunciante=self.comprador, anuncio=self.anuncio, vendedor=self.vendedor,
                titulo_anuncio=self.anuncio.titulo, tipo=Denuncia.Tipo.VENDEDOR,
                motivo=Denuncia.Motivo.OTRO,
            )

    # --- Criterio 4: al enviar vuelvo al detalle con el mensaje ---

    def test_enviar_guarda_la_denuncia_y_vuelve_al_detalle_con_mensaje(self):
        respuesta = self.denunciar(follow=True, detalle="Ofrece tareas.")

        self.assertRedirects(respuesta, self.url_detalle())
        self.assertContains(respuesta, "Gracias, el administrador revisará tu denuncia.")
        denuncia = Denuncia.objects.get()
        self.assertEqual(denuncia.denunciante, self.comprador)
        self.assertEqual(denuncia.anuncio, self.anuncio)
        self.assertEqual(denuncia.vendedor, self.vendedor)
        self.assertEqual(denuncia.titulo_anuncio, "Resuelvo tus tareas de cálculo")
        self.assertEqual(denuncia.motivo, Denuncia.Motivo.PROHIBIDO)
        self.assertFalse(denuncia.atendida)

    # --- Criterio 6: el enlace solo con sesión y si no soy el vendedor ---

    def test_el_enlace_aparece_con_sesion_si_no_soy_el_vendedor(self):
        respuesta = self.client.get(self.url_detalle())
        self.assertContains(respuesta, f'href="{self.url()}"')
        self.assertContains(respuesta, "Denunciar")

    def test_el_enlace_no_aparece_al_vendedor(self):
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(self.url_detalle())
        self.assertNotContains(respuesta, self.url())

    def test_el_enlace_no_aparece_sin_sesion(self):
        self.client.logout()
        respuesta = self.client.get(self.url_detalle())
        self.assertNotContains(respuesta, self.url())

    def test_sin_sesion_la_direccion_lleva_al_inicio_de_sesion(self):
        self.client.logout()
        for respuesta in (self.client.get(self.url()), self.denunciar()):
            self.assertEqual(respuesta.status_code, 302)
            self.assertIn(reverse("usuarios:login"), respuesta.url)
        self.assertFalse(Denuncia.objects.exists())

    # --- Criterio 7: sin motivo no se envía y el campo se marca ---

    def test_sin_motivo_no_se_envia_y_el_campo_se_marca_con_error(self):
        respuesta = self.client.post(self.url(), {"tipo": Denuncia.Tipo.ANUNCIO, "detalle": "Algo raro"})

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("motivo", respuesta.context["form"].errors)
        self.assertContains(respuesta, "Elige un motivo.")
        self.assertContains(respuesta, 'class="form-check-input is-invalid"')
        self.assertContains(respuesta, "Algo raro")  # no se pierde lo escrito
        self.assertFalse(Denuncia.objects.exists())

    # --- Otros casos ---

    def test_anuncio_que_no_esta_activo_responde_404(self):
        for estado in (Anuncio.Estado.EN_REVISION, Anuncio.Estado.RECHAZADO, Anuncio.Estado.VENDIDO):
            with self.subTest(estado=estado):
                Anuncio.objects.filter(pk=self.anuncio.pk).update(estado=estado)
                self.assertEqual(self.client.get(self.url()).status_code, 404)

    def test_la_denuncia_se_conserva_si_el_vendedor_borra_el_anuncio(self):
        self.denunciar()
        self.anuncio.delete()
        denuncia = Denuncia.objects.get()
        self.assertIsNone(denuncia.anuncio)
        self.assertEqual(denuncia.vendedor, self.vendedor)
        self.assertEqual(denuncia.titulo_anuncio, "Resuelvo tus tareas de cálculo")


class AdminDenunciasTests(DenunciaBaseTestCase):
    """UP-33 · Criterio 5: el administrador ve las denuncias y las marca como atendidas."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.moderador = get_user_model().objects.create_user(
            email="moderador@example.com", password="clave-segura-123", is_staff=True
        )
        cls.moderador.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="denuncias", codename__in=["view_denuncia", "change_denuncia"],
        ))
        cls.denuncia = Denuncia.objects.create(
            denunciante=cls.comprador, anuncio=cls.anuncio, vendedor=cls.vendedor,
            titulo_anuncio=cls.anuncio.titulo, tipo=Denuncia.Tipo.ANUNCIO,
            motivo=Denuncia.Motivo.PROHIBIDO, detalle="Ofrece tareas.",
        )

    def setUp(self):
        self.client.force_login(self.moderador)
        self.lista = reverse("admin:denuncias_denuncia_changelist")

    def test_el_administrador_ve_las_denuncias(self):
        respuesta = self.client.get(self.lista)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Resuelvo tus tareas de cálculo")
        self.assertContains(respuesta, "comprador@example.com")
        self.assertContains(respuesta, "Marcar como atendida")

    def test_la_accion_marca_como_atendida_y_guarda_quien_y_cuando(self):
        self.client.post(self.lista, {
            "action": "marcar_como_atendida",
            "_selected_action": [self.denuncia.pk],
        })
        self.denuncia.refresh_from_db()
        self.assertTrue(self.denuncia.atendida)
        self.assertEqual(self.denuncia.atendida_por, self.moderador)
        self.assertIsNotNone(self.denuncia.atendida_en)

    def test_marcar_desde_el_formulario_guarda_quien_y_cuando(self):
        url = reverse("admin:denuncias_denuncia_change", args=[self.denuncia.pk])
        self.client.post(url, {"atendida": "on"})
        self.denuncia.refresh_from_db()
        self.assertTrue(self.denuncia.atendida)
        self.assertEqual(self.denuncia.atendida_por, self.moderador)

    def test_lo_que_escribio_el_denunciante_no_se_puede_cambiar(self):
        url = reverse("admin:denuncias_denuncia_change", args=[self.denuncia.pk])
        self.client.post(url, {"atendida": "on", "detalle": "Cambiado", "motivo": "otro"})
        self.denuncia.refresh_from_db()
        self.assertEqual(self.denuncia.detalle, "Ofrece tareas.")
        self.assertEqual(self.denuncia.motivo, Denuncia.Motivo.PROHIBIDO)

    def test_no_se_crean_denuncias_desde_el_admin(self):
        respuesta = self.client.get(reverse("admin:denuncias_denuncia_add"))
        self.assertEqual(respuesta.status_code, 403)

    def test_un_staff_sin_permisos_no_ve_las_denuncias(self):
        sin_permisos = get_user_model().objects.create_user(
            email="staff@example.com", password="clave-segura-123", is_staff=True
        )
        self.client.force_login(sin_permisos)
        self.assertEqual(self.client.get(self.lista).status_code, 403)
