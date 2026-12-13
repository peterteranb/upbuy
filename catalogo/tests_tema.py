"""UP-50 · Fase 2 del rediseño: hero con parallax, chips, tarjetas y panel de filtros del catálogo."""
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from anuncios.models import Anuncio, Categoria


def leer_estatico(ruta):
    return (settings.BASE_DIR / "static" / ruta).read_text(encoding="utf-8")


class HeroCatalogoTests(TestCase):
    def ver(self, **params):
        return self.client.get(reverse("catalogo:lista"), params)

    def test_el_h1_no_cambia_y_va_dentro_del_hero_antes_del_buscador(self):
        html = self.ver().content.decode()
        self.assertIn('<h1 class="h3 mb-3">Anuncios recientes</h1>', html)
        self.assertLess(html.index('class="upb-hero'), html.index("Anuncios recientes</h1>"))
        self.assertLess(html.index("Anuncios recientes</h1>"), html.index('role="search"'))

    def test_bajada_del_hero(self):
        self.assertContains(self.ver(), "Compra y vende dentro de la comunidad UPB.")

    def test_sin_sesion_el_hero_invita_a_crear_cuenta(self):
        respuesta = self.ver()
        self.assertContains(
            respuesta, f'<a href="{reverse("usuarios:registro")}" class="btn btn-primary">Crear cuenta</a>', html=True
        )
        self.assertNotContains(respuesta, reverse("anuncios:publicar"))

    def test_con_sesion_el_hero_invita_a_publicar(self):
        usuario = get_user_model().objects.create_user(email="ana@upb.edu", password="clave-segura-123")
        self.client.force_login(usuario)
        respuesta = self.ver()
        self.assertContains(
            respuesta, f'<a href="{reverse("anuncios:publicar")}" class="btn btn-primary">Publicar</a>', html=True
        )
        self.assertNotContains(respuesta, reverse("usuarios:registro"))

    def test_capas_del_parallax_son_decorativas(self):
        html = self.ver().content.decode()
        self.assertIn('<div class="upb-hero-capas" aria-hidden="true">', html)
        self.assertEqual(html.count("data-upb-parallax="), 3)

    def test_parallax_solo_en_escritorio_y_sin_reducir_movimiento(self):
        js = leer_estatico("js/tema.js")
        self.assertIn('"(min-width: 992px) and (prefers-reduced-motion: no-preference)"', js)
        self.assertIn("translate3d", js)
        self.assertIn("requestAnimationFrame(aplicar)", js)


class ChipsTarjetasYFiltrosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vendedor = get_user_model().objects.create_user(email="vende@upb.edu", password="clave-segura-123")
        cls.libros, _ = Categoria.objects.get_or_create(slug="test-libros", defaults={"nombre": "Test Libros"})
        Anuncio.objects.create(
            vendedor=cls.vendedor, categoria=cls.libros, titulo="Cálculo de Stewart",
            estado_producto=Anuncio.EstadoProducto.USADO, precio=Decimal("50.00"),
            punto_entrega=Anuncio.PuntoEntrega.BIBLIOTECA, estado=Anuncio.Estado.ACTIVO,
        )

    def test_chip_activo_se_marca_con_aria_current(self):
        url = reverse("catalogo:lista")
        todas = self.client.get(url)
        self.assertContains(
            todas, f'<a href="{url}" class="btn btn-sm btn-outline-primary text-nowrap upb-chip" '
                   f'aria-current="page">Todas</a>', html=True,
        )
        libros = self.client.get(url, {"categoria": self.libros.slug})
        self.assertContains(
            libros, f'<a href="{url}?categoria={self.libros.slug}" '
                    f'class="btn btn-sm btn-outline-primary text-nowrap upb-chip" aria-current="page">Test Libros</a>',
            html=True,
        )

    def test_chip_activo_hundido_y_celeste_en_el_tema(self):
        css = leer_estatico("css/tema.css")
        self.assertIn('.btn-outline-primary[aria-current="page"]', css)
        self.assertIn("--upb-sombra-neu-inset", css)
        self.assertIn(".upb-chip", css)

    def test_tarjeta_de_vidrio_con_foto_redondeada_y_precio_en_arena(self):
        respuesta = self.client.get(reverse("catalogo:lista"))
        self.assertContains(respuesta, '<article class="card h-100 shadow-sm upb-tarjeta">', html=False)
        self.assertContains(respuesta, 'class="fw-bold fs-5 mb-1 upb-precio">Bs 50,00</p>', html=False)
        css = leer_estatico("css/tema.css")
        self.assertIn(".upb-tarjeta-foto {", css)
        self.assertIn("border-radius: 12px;", css)
        self.assertIn(".upb-precio {\n  color: var(--upb-arena);", css)

    def test_panel_de_filtros_con_vidrio(self):
        respuesta = self.client.get(reverse("catalogo:lista"))
        self.assertContains(respuesta, 'class="card card-body mt-3 mt-lg-0 upb-filtros"', html=False)
        self.assertIn(".upb-filtros {", leer_estatico("css/tema.css"))
