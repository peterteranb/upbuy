from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from anuncios.models import Anuncio, Categoria

from .busqueda import buscar, limpiar_consulta
from .filtros import FiltrosForm, aplicar, estado_de_filtros


# ---- lista: Raúl (UP-24) ----
def lista(request):
    """Catálogo: anuncios activos, los más recientes primero (orden del Meta)."""
    anuncios = (
        Anuncio.objects.filter(estado=Anuncio.Estado.ACTIVO)
        .select_related("categoria", "vendedor")
        .prefetch_related("fotos")
    )

    categoria_actual = None
    slug = request.GET.get("categoria")
    if slug:
        categoria_actual = get_object_or_404(Categoria, slug=slug)
        anuncios = anuncios.filter(categoria=categoria_actual)

    # UP-26: búsqueda por palabra clave sobre los activos (y la categoría, si hay).
    q = limpiar_consulta(request.GET.get("q"))
    if q:
        anuncios = buscar(anuncios, q)

    # UP-27: filtros de precio, estado del producto y punto de entrega.
    filtros_form = FiltrosForm(request.GET)
    aplicados = filtros_form.aplicados()
    anuncios = aplicar(anuncios, aplicados)

    page_obj = Paginator(anuncios, 12).get_page(request.GET.get("page"))

    return render(request, "catalogo/lista.html", {
        "page_obj": page_obj,
        "categorias": Categoria.objects.all(),
        "categoria_actual": categoria_actual,
        "q": q,
        "filtros_form": filtros_form,
        # parametros, etiquetas, filtros_panel, parametros_sin_categoria, ocultos_busqueda, url_sin_busqueda
        **estado_de_filtros(categoria_actual, q, aplicados),
    })


# ---- detalle: Uriel (UP-25). Raúl no edita debajo de esta línea ----
def detalle(request, pk):
    """Detalle de un anuncio activo; cualquier otro estado responde 404."""
    anuncio = get_object_or_404(
        Anuncio.objects.select_related("categoria", "vendedor").prefetch_related("fotos"),
        pk=pk,
        estado=Anuncio.Estado.ACTIVO,
    )
    return render(request, "catalogo/detalle.html", {"anuncio": anuncio})
