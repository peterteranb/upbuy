from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from anuncios.models import Anuncio, Categoria


class BusquedaTests(TestCase):
    """UP-26 · Buscar por palabra clave en el catálogo."""

    @classmethod
    def setUpTestData(cls):
        cls.vendedor = get_user_model().objects.create_user(
            email="vende@upb.edu", password="clave-segura-123"
        )
        cls.libros, _ = Categoria.objects.get_or_create(
            slug="test-libros", defaults={"nombre": "Test Libros"}
        )
        cls.tecno, _ = Categoria.objects.get_or_create(
            slug="test-tecno", defaults={"nombre": "Test Tecno"}
        )

    def crear_anuncio(self, titulo, descripcion="", categoria=None,
                      estado=Anuncio.Estado.ACTIVO, hace_dias=0):
        anuncio = Anuncio.objects.create(
            vendedor=self.vendedor,
            categoria=categoria or self.libros,
            titulo=titulo,
            descripcion=descripcion,
            estado_producto=Anuncio.EstadoProducto.USADO,
            precio=Decimal("50.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA,
            estado=estado,
        )
        Anuncio.objects.filter(pk=anuncio.pk).update(
            creado_en=timezone.now() - timedelta(days=hace_dias)
        )
        return anuncio

    def buscar(self, **parametros):
        return self.client.get(reverse("catalogo:lista"), parametros)

    def resultados(self, respuesta):
        return list(respuesta.context["page_obj"])

    # --- Criterio 1: barra arriba del catálogo; busca en título y descripción ---

    def test_la_barra_de_busqueda_aparece_en_el_catalogo(self):
        respuesta = self.client.get(reverse("catalogo:lista"))
        self.assertContains(respuesta, 'role="search"')
        self.assertContains(respuesta, 'name="q"')
        self.assertContains(respuesta, 'placeholder="Buscar anuncios…"')
        self.assertContains(respuesta, ">Buscar</button>")

    def test_busca_en_el_titulo(self):
        libro = self.crear_anuncio("Libro de Stewart")
        self.crear_anuncio("Calculadora Casio")
        self.assertEqual(self.resultados(self.buscar(q="stewart")), [libro])

    def test_busca_en_la_descripcion(self):
        calculadora = self.crear_anuncio("Calculadora", descripcion="Modelo Casio fx-991")
        self.crear_anuncio("Libro")
        self.assertEqual(self.resultados(self.buscar(q="casio")), [calculadora])

    def test_la_barra_conserva_el_texto_buscado(self):
        respuesta = self.buscar(q="calculadora")
        self.assertContains(respuesta, 'value="calculadora"')

    def test_varias_palabras_deben_estar_todas_en_cualquier_orden(self):
        stewart = self.crear_anuncio("Cálculo I", descripcion="Libro de Stewart, 8.ª edición")
        self.crear_anuncio("Libro de física")
        self.assertEqual(self.resultados(self.buscar(q="libro cálculo")), [stewart])

    def test_busqueda_vacia_o_con_espacios_muestra_todo(self):
        uno = self.crear_anuncio("Uno", hace_dias=1)
        dos = self.crear_anuncio("Dos")
        respuesta = self.buscar(q="   ")
        self.assertEqual(self.resultados(respuesta), [dos, uno])
        self.assertNotContains(respuesta, "No encontramos anuncios")

    # --- Criterio 2: no distingue mayúsculas de minúsculas ---

    def test_no_distingue_mayusculas(self):
        libro = self.crear_anuncio("Libro de Stewart")
        self.assertEqual(self.resultados(self.buscar(q="LIBRO")), [libro])
        self.assertEqual(self.resultados(self.buscar(q="lIbRo")), [libro])

    def test_no_distingue_mayusculas_con_tildes_y_enie(self):
        calculo = self.crear_anuncio("Libro de cálculo")
        nandu = self.crear_anuncio("Peluche de ÑANDÚ")
        self.assertEqual(self.resultados(self.buscar(q="CÁLCULO")), [calculo])
        self.assertEqual(self.resultados(self.buscar(q="ñandú")), [nandu])

    # --- Criterio 3: se combina con la categoría; la paginación conserva la búsqueda ---

    def test_se_combina_con_la_categoria(self):
        libro = self.crear_anuncio("Guía Casio", categoria=self.libros)
        self.crear_anuncio("Calculadora Casio", categoria=self.tecno)
        respuesta = self.buscar(q="casio", categoria=self.libros.slug)
        self.assertEqual(self.resultados(respuesta), [libro])

    def test_el_formulario_conserva_la_categoria(self):
        respuesta = self.buscar(categoria=self.libros.slug)
        self.assertContains(respuesta, '<input type="hidden" name="categoria" value="test-libros">')

    def test_los_botones_de_categoria_conservan_la_busqueda(self):
        respuesta = self.buscar(q="casio")
        self.assertContains(respuesta, '?categoria=test-tecno&amp;q=casio"')
        self.assertContains(respuesta, f'href="{reverse("catalogo:lista")}?q=casio"')

    def test_la_paginacion_conserva_busqueda_y_categoria(self):
        for i in range(13):
            self.crear_anuncio(f"Libro {i}", hace_dias=i)
        self.crear_anuncio("Laptop")

        primera = self.buscar(q="libro", categoria=self.libros.slug)
        self.assertEqual(len(primera.context["page_obj"]), 12)
        self.assertContains(primera, "?categoria=test-libros&amp;q=libro&amp;page=2")

        segunda = self.buscar(q="libro", categoria=self.libros.slug, page=2)
        self.assertEqual([a.titulo for a in segunda.context["page_obj"]], ["Libro 12"])

    # --- Criterio 4: solo busca entre los activos ---

    def test_solo_busca_entre_los_activos(self):
        activo = self.crear_anuncio("Casio activa")
        for estado in (Anuncio.Estado.EN_REVISION, Anuncio.Estado.RECHAZADO, Anuncio.Estado.VENDIDO):
            self.crear_anuncio(f"Casio {estado}", estado=estado)
        respuesta = self.buscar(q="casio")
        self.assertEqual(self.resultados(respuesta), [activo])
        self.assertNotContains(respuesta, "Casio vendido")

    # --- Criterio 5: sin resultados, mensaje y enlace para limpiar ---

    def test_sin_resultados_muestra_mensaje_y_enlace_para_limpiar(self):
        self.crear_anuncio("Libro")
        respuesta = self.buscar(q="bicicleta")
        self.assertContains(respuesta, "No encontramos anuncios para «bicicleta»")
        self.assertContains(
            respuesta,
            f'<a href="{reverse("catalogo:lista")}" class="btn btn-outline-primary">Limpiar búsqueda</a>',
            html=True,
        )
        self.assertNotContains(respuesta, "Todavía no hay anuncios")

    def test_limpiar_busqueda_conserva_la_categoria(self):
        respuesta = self.buscar(q="bicicleta", categoria=self.libros.slug)
        self.assertContains(
            respuesta,
            f'<a href="{reverse("catalogo:lista")}?categoria=test-libros" '
            f'class="btn btn-outline-primary">Limpiar búsqueda</a>',
            html=True,
        )

    # --- Casos de borde ---

    def test_el_texto_buscado_se_muestra_escapado(self):
        respuesta = self.buscar(q="<script>alert(1)</script>")
        self.assertContains(respuesta, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(respuesta, "<script>alert(1)</script>")

    def test_los_comodines_se_buscan_literalmente(self):
        descuento = self.crear_anuncio("Descuento 100%")
        self.crear_anuncio("Libro")
        self.assertEqual(self.resultados(self.buscar(q="%")), [descuento])

    def test_texto_muy_largo_se_recorta_a_100_caracteres(self):
        respuesta = self.buscar(q="a" * 150)
        self.assertEqual(len(respuesta.context["q"]), 100)
