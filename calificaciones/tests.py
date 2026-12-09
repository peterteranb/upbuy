from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from anuncios.models import Anuncio, Categoria

from .models import Calificacion


class FundacionCalificacionesTests(TestCase):
    """UP-49 · Modelo y ruta base de las calificaciones, y campos de venta del anuncio."""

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
            estado=Anuncio.Estado.VENDIDO,
            comprador=cls.comprador,
        )

    def calificar(self, **extra):
        datos = {"anuncio": self.anuncio, "comprador": self.comprador, "vendedor": self.vendedor, "estrellas": 5}
        datos.update(extra)
        return Calificacion.objects.create(**datos)

    def test_anuncio_guarda_comprador(self):
        self.assertIn(self.anuncio, self.comprador.compras.all())

    def test_una_sola_calificacion_por_venta(self):
        self.calificar()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.calificar(estrellas=1)

    def test_estrellas_entre_1_y_5(self):
        for estrellas in (0, 6):
            with self.subTest(estrellas=estrellas), self.assertRaises(IntegrityError), transaction.atomic():
                self.calificar(estrellas=estrellas)

    def test_nadie_se_califica_a_si_mismo(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.calificar(comprador=self.vendedor)

    def test_calificaciones_recibidas_del_vendedor(self):
        self.calificar(estrellas=4)
        self.assertEqual(self.vendedor.calificaciones_recibidas.count(), 1)

    def test_rutas_provisionales(self):
        url = reverse("calificaciones:calificar", args=[self.anuncio.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.comprador)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_marcar_vendido_responde_y_boton_solo_en_activos(self):
        url = reverse("anuncios:marcar_vendido", args=[self.anuncio.pk])
        self.client.force_login(self.vendedor)
        self.assertRedirects(self.client.get(url), reverse("anuncios:mis_anuncios"))
        self.assertNotContains(self.client.get(reverse("anuncios:mis_anuncios")), url)
        self.anuncio.estado = Anuncio.Estado.ACTIVO
        self.anuncio.save()
        self.assertContains(self.client.get(reverse("anuncios:mis_anuncios")), url)
