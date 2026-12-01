from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render

from anuncios.models import Anuncio

from .forms import DenunciaForm
from .models import Denuncia

AVISO_REPETIDA = "Ya denunciaste este anuncio."


# ---- UP-33 · Denunciar un anuncio o a un usuario ----
@login_required
def crear(request, pk):
    # Solo se denuncian anuncios activos, que son los únicos visibles en el detalle.
    anuncio = get_object_or_404(
        Anuncio.objects.select_related("vendedor"), pk=pk, estado=Anuncio.Estado.ACTIVO
    )

    if anuncio.vendedor_id == request.user.pk:
        messages.warning(request, "No puedes denunciar tu propio anuncio.")
        return redirect("catalogo:detalle", pk=anuncio.pk)

    if Denuncia.objects.filter(denunciante=request.user, anuncio=anuncio).exists():
        messages.info(request, AVISO_REPETIDA)
        return redirect("catalogo:detalle", pk=anuncio.pk)

    if request.method == "POST":
        form = DenunciaForm(request.POST)
        if form.is_valid():
            denuncia = form.save(commit=False)
            denuncia.denunciante = request.user
            denuncia.anuncio = anuncio
            denuncia.vendedor = anuncio.vendedor
            denuncia.titulo_anuncio = anuncio.titulo
            try:
                with transaction.atomic():
                    denuncia.save()
            except IntegrityError:
                # Dos envíos casi al mismo tiempo: la base de datos frena el segundo.
                messages.info(request, AVISO_REPETIDA)
                return redirect("catalogo:detalle", pk=anuncio.pk)
            messages.success(request, "Gracias, el administrador revisará tu denuncia.")
            return redirect("catalogo:detalle", pk=anuncio.pk)
    else:
        form = DenunciaForm()

    return render(request, "denuncias/crear.html", {"anuncio": anuncio, "form": form})
