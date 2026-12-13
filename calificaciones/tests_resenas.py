from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from anuncios.models import Anuncio, Categoria

from .models import Calificacion


class ResenasVendedorTests(TestCase):
    """UP-39 · Ver las reseñas del vendedor."""

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.vendedor = Usuario.objects.create_user(
            email="vendedor@example.com", password="clave-segura-123",
            first_name="Ana", last_name="Quiroga", email_verificado=True,
        )
        cls.otro_vendedor = Usuario.objects.create_user(
            email="otro@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.comprador = Usuario.objects.create_user(
            email="comprador@example.com", password="clave-segura-123", email_verificado=True
        )
        cls.libros = Categoria.objects.get(nombre="Libros")

    def crear_anuncio(self, vendedor=None, **kwargs):
        datos = {
            "vendedor": vendedor or self.vendedor,
            "categoria": self.libros,
            "titulo": "Libro de cálculo",
            "estado_producto": Anuncio.EstadoProducto.USADO,
            "precio": Decimal("50.00"),
            "punto_entrega": Anuncio.PuntoEntrega.BIBLIOTECA,
            "estado": Anuncio.Estado.ACTIVO,
        }
        datos.update(kwargs)
        return Anuncio.objects.create(**datos)

    def calificar(self, estrellas, comentario="", vendedor=None, hace_dias=0):
        vendedor = vendedor or self.vendedor
        anuncio = self.crear_anuncio(vendedor=vendedor, estado=Anuncio.Estado.VENDIDO, comprador=self.comprador)
        calificacion = Calificacion.objects.create(
            anuncio=anuncio, comprador=self.comprador, vendedor=vendedor,
            estrellas=estrellas, comentario=comentario,
        )
        if hace_dias:
            calificacion.creado_en = timezone.now() - timedelta(days=hace_dias)
            calificacion.save(update_fields=["creado_en"])
        return calificacion

    def url_detalle(self, anuncio):
        return reverse("catalogo:detalle", args=[anuncio.pk])

    def url_perfil(self, vendedor=None):
        return reverse("calificaciones:vendedor", args=[(vendedor or self.vendedor).pk])

    # --- Criterio 1: promedio con un decimal y cantidad, en el detalle y en el perfil ---

    def test_detalle_muestra_promedio_con_un_decimal_y_cantidad(self):
        self.calificar(5)
        self.calificar(4)
        respuesta = self.client.get(self.url_detalle(self.crear_anuncio()))
        self.assertContains(respuesta, "★ 4,5")
        self.assertContains(respuesta, "2 reseñas")

    def test_promedio_se_redondea_a_un_decimal(self):
        for estrellas in (5, 4, 4):
            self.calificar(estrellas)
        respuesta = self.client.get(self.url_perfil())
        self.assertContains(respuesta, "★ 4,3")

    def test_una_sola_resena_va_en_singular(self):
        self.calificar(5)
        respuesta = self.client.get(self.url_perfil())
        self.assertContains(respuesta, "★ 5,0")
        self.assertContains(respuesta, "1 reseña")
        self.assertNotContains(respuesta, "1 reseñas")

    def test_perfil_del_vendedor_muestra_promedio_cantidad_y_nombre(self):
        self.calificar(5)
        self.calificar(4)
        respuesta = self.client.get(self.url_perfil())
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "calificaciones/vendedor.html")
        self.assertContains(respuesta, "Ana Quiroga")
        self.assertContains(respuesta, "★ 4,5")
        self.assertContains(respuesta, "2 reseñas")
        self.assertNotContains(respuesta, "vendedor@example.com")

    def test_detalle_enlaza_al_perfil_del_vendedor(self):
        self.calificar(5)
        respuesta = self.client.get(self.url_detalle(self.crear_anuncio()))
        self.assertContains(respuesta, f'href="{self.url_perfil()}"')

    # --- Criterio 2: de la más nueva a la más vieja, con estrellas, comentario y fecha ---

    def test_resenas_de_la_mas_nueva_a_la_mas_vieja(self):
        vieja = self.calificar(3, "Llegó tarde", hace_dias=10)
        nueva = self.calificar(4, "Muy puntual")

        respuesta = self.client.get(self.url_perfil())

        self.assertEqual(list(respuesta.context["resenas"]), [nueva, vieja])
        contenido = respuesta.content.decode()
        self.assertLess(contenido.index("Muy puntual"), contenido.index("Llegó tarde"))
        self.assertContains(respuesta, "★★★★☆")
        self.assertContains(respuesta, "★★★☆☆")
        self.assertContains(respuesta, timezone.localtime(vieja.creado_en).strftime("%d/%m/%Y"))
        self.assertContains(respuesta, timezone.localtime(nueva.creado_en).strftime("%d/%m/%Y"))

    def test_solo_muestra_las_resenas_de_ese_vendedor(self):
        self.calificar(5, "Excelente vendedora")
        self.calificar(1, "Nunca respondió", vendedor=self.otro_vendedor)
        respuesta = self.client.get(self.url_perfil())
        self.assertContains(respuesta, "Excelente vendedora")
        self.assertNotContains(respuesta, "Nunca respondió")

    # --- Criterio 3: sin reseñas se muestra «Todavía no tiene calificaciones» ---

    def test_sin_resenas_detalle_y_perfil_muestran_el_mensaje(self):
        detalle = self.client.get(self.url_detalle(self.crear_anuncio()))
        perfil = self.client.get(self.url_perfil())
        for respuesta in (detalle, perfil):
            self.assertContains(respuesta, "Todavía no tiene calificaciones")
            self.assertNotContains(respuesta, "Ver reseñas")

    # --- Criterio 4: se ve bien en un celular de 360 px ---

    def test_perfil_usa_controles_adaptables(self):
        self.calificar(5, "Bien")
        respuesta = self.client.get(self.url_perfil())
        self.assertContains(respuesta, 'class="col-12 col-md-8 col-lg-6"')
        self.assertContains(respuesta, 'class="d-flex flex-wrap justify-content-between gap-2 mb-1"')
        self.assertContains(respuesta, 'class="mb-0 text-break"')

    # --- Otros ---

    def test_perfil_es_publico(self):
        self.assertEqual(self.client.get(self.url_perfil()).status_code, 200)

    def test_usuario_inexistente_o_inactivo_da_404(self):
        self.assertEqual(self.client.get(reverse("calificaciones:vendedor", args=[9999])).status_code, 404)
        self.otro_vendedor.is_active = False
        self.otro_vendedor.save()
        self.assertEqual(self.client.get(self.url_perfil(self.otro_vendedor)).status_code, 404)


    # --- UP-56: cada reseña muestra qué producto se compró ---

    def test_cada_resena_muestra_el_producto_comprado(self):
        calculadora = self.crear_anuncio(
            titulo="Calculadora Casio fx-991LA CW", estado=Anuncio.Estado.VENDIDO, comprador=self.comprador
        )
        Calificacion.objects.create(
            anuncio=calculadora, comprador=self.comprador, vendedor=self.vendedor, estrellas=4
        )
        self.calificar(5)

        respuesta = self.client.get(self.url_perfil())

        self.assertContains(respuesta, "Compró: Calculadora Casio fx-991LA CW")
        self.assertContains(respuesta, "Compró: Libro de cálculo")

    def test_la_resena_no_muestra_quien_califico(self):
        self.comprador.first_name = "Diego"
        self.comprador.last_name = "Rojas"
        self.comprador.save()
        self.calificar(5, "Muy puntual")

        respuesta = self.client.get(self.url_perfil())

        self.assertContains(respuesta, "Muy puntual")
        self.assertNotContains(respuesta, "Diego")
        self.assertNotContains(respuesta, "comprador@example.com")

    def test_titulo_largo_del_producto_se_adapta_al_celular(self):
        self.calificar(5)
        respuesta = self.client.get(self.url_perfil())
        self.assertContains(respuesta, 'class="small text-body-secondary mb-1 text-break"')