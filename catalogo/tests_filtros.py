from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode

from anuncios.models import Anuncio, Categoria

USADO = Anuncio.EstadoProducto.USADO
NUEVO = Anuncio.EstadoProducto.NUEVO
BIBLIOTECA = Anuncio.PuntoEntrega.BIBLIOTECA
CAMPUS = Anuncio.PuntoEntrega.CAMPUS


class FiltrosTests(TestCase):
    """UP-27 · Filtros del catálogo: precio, estado del producto y punto de entrega."""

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

    def crear_anuncio(self, titulo, precio="50.00", estado_producto=USADO, punto=BIBLIOTECA,
                      categoria=None, estado=Anuncio.Estado.ACTIVO, hace_dias=0):
        anuncio = Anuncio.objects.create(
            vendedor=self.vendedor,
            categoria=categoria or self.libros,
            titulo=titulo,
            precio=Decimal(precio),
            estado_producto=estado_producto,
            punto_entrega=punto,
            estado=estado,
        )
        Anuncio.objects.filter(pk=anuncio.pk).update(
            creado_en=timezone.now() - timedelta(days=hace_dias)
        )
        return anuncio

    def ver(self, **parametros):
        return self.client.get(reverse("catalogo:lista"), parametros)

    def titulos(self, respuesta):
        return {anuncio.titulo for anuncio in respuesta.context["page_obj"]}

    def textos_etiquetas(self, respuesta):
        return [etiqueta["texto"] for etiqueta in respuesta.context["etiquetas"]]

    # --- Criterio 1: filtros opcionales ---

    def test_el_panel_muestra_los_filtros(self):
        respuesta = self.ver()
        for texto in ("Precio mínimo", "Precio máximo", "Estado del producto", "Punto de entrega",
                      "Cualquiera", "Aplicar filtros"):
            self.assertContains(respuesta, texto)
        for nombre in ("precio_min", "precio_max", "estado", "punto"):
            self.assertContains(respuesta, f'name="{nombre}"')

    def test_sin_filtros_muestra_todo_y_no_hay_etiquetas(self):
        self.crear_anuncio("Uno")
        self.crear_anuncio("Dos", categoria=self.tecno)
        respuesta = self.ver()
        self.assertEqual(self.titulos(respuesta), {"Uno", "Dos"})
        self.assertEqual(respuesta.context["etiquetas"], [])
        self.assertNotContains(respuesta, "Limpiar todo")

    def test_precio_minimo_incluye_el_extremo(self):
        for precio in ("40.00", "50.00", "60.00"):
            self.crear_anuncio(f"Bs {precio}", precio=precio)
        self.assertEqual(self.titulos(self.ver(precio_min="50")), {"Bs 50.00", "Bs 60.00"})

    def test_precio_maximo_incluye_el_extremo(self):
        for precio in ("40.00", "50.00", "60.00"):
            self.crear_anuncio(f"Bs {precio}", precio=precio)
        self.assertEqual(self.titulos(self.ver(precio_max="50")), {"Bs 40.00", "Bs 50.00"})

    def test_filtra_por_estado_del_producto(self):
        self.crear_anuncio("Nuevo", estado_producto=NUEVO)
        self.crear_anuncio("Usado", estado_producto=USADO)
        self.assertEqual(self.titulos(self.ver(estado="nuevo")), {"Nuevo"})

    def test_filtra_por_punto_de_entrega(self):
        self.crear_anuncio("En campus", punto=CAMPUS)
        self.crear_anuncio("En biblioteca", punto=BIBLIOTECA)
        self.assertEqual(self.titulos(self.ver(punto="campus")), {"En campus"})

    def test_solo_filtra_entre_los_activos(self):
        self.crear_anuncio("Activo", estado_producto=NUEVO)
        for estado in (Anuncio.Estado.EN_REVISION, Anuncio.Estado.RECHAZADO, Anuncio.Estado.VENDIDO):
            self.crear_anuncio(f"No {estado}", estado_producto=NUEVO, estado=estado)
        self.assertEqual(self.titulos(self.ver(estado="nuevo")), {"Activo"})

    # --- Criterio 2: se combinan entre sí y con la búsqueda ---

    def test_los_filtros_se_combinan_entre_si_con_la_categoria_y_la_busqueda(self):
        base = {"precio": "80.00", "estado_producto": NUEVO, "punto": CAMPUS, "categoria": self.tecno}
        self.crear_anuncio("Calculadora Casio", **base)
        self.crear_anuncio("Reloj Casio", **{**base, "precio": "150.00"})
        self.crear_anuncio("Teclado Casio", **{**base, "estado_producto": USADO})
        self.crear_anuncio("Piano Casio", **{**base, "punto": BIBLIOTECA})
        self.crear_anuncio("Guía Casio", **{**base, "categoria": self.libros})
        self.crear_anuncio("Calculadora HP", **base)

        respuesta = self.ver(categoria="test-tecno", q="casio", precio_min="50", precio_max="100",
                             estado="nuevo", punto="campus")

        self.assertEqual(self.titulos(respuesta), {"Calculadora Casio"})

    # --- Criterio 3: etiquetas con «×» y «Limpiar todo» ---

    def test_los_filtros_activos_se_ven_como_etiquetas(self):
        respuesta = self.ver(categoria="test-tecno", q="casio", precio_min="50", precio_max="100",
                             estado="nuevo", punto="campus")
        self.assertEqual(self.textos_etiquetas(respuesta), [
            "Test Tecno", '"casio"', "Desde Bs 50", "Hasta Bs 100", "Nuevo", "Campus universitario",
        ])
        self.assertContains(respuesta, 'Desde Bs 50 <span aria-hidden="true">×</span>')
        self.assertContains(respuesta, '&quot;casio&quot; <span aria-hidden="true">×</span>')

    def test_la_etiqueta_muestra_los_decimales_del_precio(self):
        respuesta = self.ver(precio_min="10.5")
        self.assertEqual(self.textos_etiquetas(respuesta), ["Desde Bs 10,50"])

    def test_la_x_quita_solo_ese_filtro(self):
        todos = {"categoria": "test-tecno", "q": "casio", "precio_min": "50", "estado": "nuevo"}
        respuesta = self.ver(**todos)
        sin_precio = {k: v for k, v in todos.items() if k != "precio_min"}
        esperado = f"?{urlencode(sin_precio)}"

        quitar = {e["texto"]: e["quitar"] for e in respuesta.context["etiquetas"]}
        self.assertEqual(quitar["Desde Bs 50"], esperado)
        self.assertContains(respuesta, f'href="{reverse("catalogo:lista")}{esperado.replace("&", "&amp;")}"')

        despues = self.client.get(reverse("catalogo:lista") + esperado)
        self.assertEqual(self.textos_etiquetas(despues), ["Test Tecno", '"casio"', "Nuevo"])

    def test_limpiar_todo_vuelve_al_catalogo_completo(self):
        respuesta = self.ver(q="casio", precio_min="50")
        self.assertContains(
            respuesta,
            f'<a href="{reverse("catalogo:lista")}" class="btn btn-link btn-sm">Limpiar todo</a>',
            html=True,
        )

    # --- Criterio 4: la paginación conserva todos los filtros ---

    def test_la_paginacion_conserva_todos_los_filtros(self):
        for i in range(13):
            self.crear_anuncio(f"Libro {i}", hace_dias=i)
        self.crear_anuncio("Libro caro", precio="500.00")
        filtros = {"categoria": "test-libros", "q": "libro", "precio_min": "10", "precio_max": "100",
                   "estado": "usado", "punto": "biblioteca"}

        primera = self.ver(**filtros)
        self.assertEqual(len(primera.context["page_obj"]), 12)
        self.assertContains(
            primera,
            "?categoria=test-libros&amp;q=libro&amp;precio_min=10&amp;precio_max=100"
            "&amp;estado=usado&amp;punto=biblioteca&amp;page=2",
        )

        segunda = self.ver(**filtros, page=2)
        self.assertEqual(self.titulos(segunda), {"Libro 12"})

    def test_categorias_y_buscador_conservan_los_filtros(self):
        respuesta = self.ver(q="casio", precio_min="10")
        # Botón de categoría
        self.assertContains(respuesta, '?categoria=test-tecno&amp;q=casio&amp;precio_min=10"')
        # Buscador: el filtro va oculto
        self.assertContains(respuesta, '<input type="hidden" name="precio_min" value="10">')
        # Panel de filtros: la búsqueda va oculta
        self.assertContains(respuesta, '<input type="hidden" name="q" value="casio">')

    # --- Criterio 5: mínimo mayor que máximo ---

    def test_minimo_mayor_que_maximo_muestra_error_y_no_aplica_el_rango(self):
        self.crear_anuncio("Barato nuevo", precio="40.00", estado_producto=NUEVO)
        self.crear_anuncio("Caro nuevo", precio="200.00", estado_producto=NUEVO)
        self.crear_anuncio("Usado", precio="60.00", estado_producto=USADO)

        respuesta = self.ver(precio_min="100", precio_max="50", estado="nuevo")

        self.assertContains(respuesta, "El precio mínimo no puede ser mayor que el máximo.")
        self.assertEqual(self.titulos(respuesta), {"Barato nuevo", "Caro nuevo"})  # el estado sí se aplica
        self.assertEqual(self.textos_etiquetas(respuesta), ["Nuevo"])
        self.assertContains(respuesta, 'name="precio_min" value="100"')  # no se pierde lo escrito
        self.assertContains(respuesta, "is-invalid", count=2)

    def test_minimo_igual_al_maximo_vale(self):
        self.crear_anuncio("Justo", precio="50.00")
        self.crear_anuncio("Otro", precio="60.00")
        respuesta = self.ver(precio_min="50", precio_max="50")
        self.assertEqual(self.titulos(respuesta), {"Justo"})
        self.assertNotContains(respuesta, "El precio mínimo no puede ser mayor")

    def test_precio_invalido_o_negativo_da_error_y_no_se_aplica(self):
        self.crear_anuncio("Barato", precio="40.00")
        self.crear_anuncio("Caro", precio="200.00")
        for valor in ("-5", "abc", "10.555"):
            with self.subTest(valor=valor):
                respuesta = self.ver(precio_min=valor, precio_max="100")
                self.assertContains(respuesta, "Escribe un precio válido.")
                self.assertEqual(self.titulos(respuesta), {"Barato"})  # el máximo sí se aplica
                self.assertEqual(self.textos_etiquetas(respuesta), ["Hasta Bs 100"])

    # --- Criterio 6: en el celular, panel desplegable; en escritorio, a la vista ---

    def test_en_celular_los_filtros_van_en_un_panel_desplegable(self):
        respuesta = self.ver()
        self.assertContains(respuesta, 'class="collapse d-lg-block" id="panel-filtros"')
        self.assertContains(respuesta, 'data-bs-toggle="collapse" data-bs-target="#panel-filtros"')
        self.assertContains(respuesta, 'class="btn btn-outline-primary w-100 d-lg-none"')

    def test_el_boton_muestra_cuantos_filtros_del_panel_hay(self):
        respuesta = self.ver(categoria="test-libros", q="x", precio_min="10", estado="usado")
        self.assertContains(respuesta, "Filtros (2)")  # la categoría y la búsqueda se ven aparte

    def test_con_un_error_de_precio_el_panel_empieza_abierto(self):
        self.assertNotContains(self.ver(precio_min="10"), "d-lg-block show")
        self.assertContains(self.ver(precio_min="100", precio_max="5"), 'class="collapse d-lg-block show"')

    # --- Otros casos ---

    def test_un_valor_inventado_se_ignora_en_silencio(self):
        self.crear_anuncio("Uno")
        respuesta = self.ver(estado="xyz", punto="luna")
        self.assertEqual(self.titulos(respuesta), {"Uno"})
        self.assertEqual(respuesta.context["filtros_form"].errors, {})
        self.assertEqual(respuesta.context["etiquetas"], [])

    def test_sin_resultados_con_filtros_muestra_mensaje_y_limpiar_todo(self):
        self.crear_anuncio("Barato", precio="10.00")
        respuesta = self.ver(precio_min="1000")
        self.assertContains(respuesta, "No encontramos anuncios con esos filtros.")
        self.assertContains(
            respuesta,
            f'<a href="{reverse("catalogo:lista")}" class="btn btn-outline-primary">Limpiar todo</a>',
            html=True,
        )
        self.assertNotContains(respuesta, "Todavía no hay anuncios")

    def test_limpiar_busqueda_conserva_los_filtros(self):
        respuesta = self.ver(q="bicicleta", precio_min="10")
        self.assertContains(
            respuesta,
            f'<a href="{reverse("catalogo:lista")}?precio_min=10" class="btn btn-outline-primary">'
            "Limpiar búsqueda</a>",
            html=True,
        )
