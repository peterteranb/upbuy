from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.utils.http import urlencode

from anuncios.models import Anuncio, Categoria

from .busqueda import buscar, limpiar_consulta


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

    page_obj = Paginator(anuncios, 12).get_page(request.GET.get("page"))

    # Parámetros que la paginación debe conservar.
    parametros = {}
    if categoria_actual:
        parametros["categoria"] = categoria_actual.slug
    if q:
        parametros["q"] = q

    return render(request, "catalogo/lista.html", {
        "page_obj": page_obj,
        "categorias": Categoria.objects.all(),
        "categoria_actual": categoria_actual,
        "q": q,
        "parametros": urlencode(parametros),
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
